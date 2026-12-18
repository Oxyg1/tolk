"""Train RuPhrase v3: 6-layer SwiGLU + RoPE Word-Level Russian Transformer
with expanded 42,000-word vocab (native 'ё', d=256, d_ff=640, ~15.3M params)
on RTX 4060 CUDA (VRAM-safe grad accumulation, strict held-out split)."""
import json
import math
import re
import struct
import time
from collections import Counter
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

BASE = Path(__file__).resolve().parent.parent
CORPUS_V3 = Path(__file__).resolve().parent / 'data' / 'ru_corpus_v3_yo.txt'
OUT_PHRASE = BASE / 'engine' / 'ru_phrase_v3.bin'

TOK_RE = re.compile(r'[а-яё]+|[0-9]+|[.,!?;:\-]')
BOS_ID, EOS_ID, UNK_ID, NUM_ID = 0, 1, 2, 3
SPECIAL = ['<BOS>', '<EOS>', '<UNK>', '<NUM>']

FORCE_WORDS = [
    'всё', 'все', 'ещё', 'одеть', 'надеть', 'одену', 'надену', 'одел', 'надел', 'одела', 'надела',
    'компания', 'кампания', 'компании', 'кампании', 'компанию', 'кампанию',
    'помощник', 'клавиатура', 'сообщение', 'провериться', 'проверится', 'узнаём', 'узнаем',
    'придём', 'придем', 'пойдём', 'пойдем', 'вернёмся', 'вернемся', 'завтра', 'утром', 'вечером',
    'спасибо', 'пожалуйста', 'рождения', 'привет', 'дела', 'хорошо', 'конечно', 'сейчас',
]

CFG = {
    'arch': 'swiglu_rope_word_v3_yo',
    'vocab_size': 42000,
    'n_layers': 6,
    'd_model': 256,
    'n_heads': 4,
    'd_ff': 640,
    'max_seq': 32,
}


def build_rope_cache(max_seq: int, head_dim: int, device):
    theta = 1.0 / (10000.0 ** (torch.arange(0, head_dim, 2, device=device).float() / head_dim))
    pos = torch.arange(max_seq, device=device).float()
    freqs = torch.outer(pos, theta)
    return torch.cos(freqs), torch.sin(freqs)


def apply_rope(x, cos, sin):
    t = x.size(2)
    c, s = cos[:t].unsqueeze(0).unsqueeze(0), sin[:t].unsqueeze(0).unsqueeze(0)
    x1, x2 = x[..., 0::2], x[..., 1::2]
    return torch.stack([x1 * c - x2 * s, x1 * s + x2 * c], dim=-1).flatten(-2)


class RMSNorm(nn.Module):
    def __init__(self, d: int, eps: float = 1e-5):
        super().__init__()
        self.weight = nn.Parameter(torch.ones(d))
        self.eps = eps

    def forward(self, x):
        return x * torch.rsqrt(x.pow(2).mean(-1, keepdim=True) + self.eps) * self.weight


class SwiGLUBlock(nn.Module):
    def __init__(self, d: int, heads: int, d_ff: int):
        super().__init__()
        self.heads = heads
        self.hd = d // heads
        self.n1 = RMSNorm(d)
        self.qkv = nn.Linear(d, 3 * d, bias=False)
        self.proj = nn.Linear(d, d, bias=False)
        self.n2 = RMSNorm(d)
        self.w_gate = nn.Linear(d, d_ff, bias=False)
        self.w_up = nn.Linear(d, d_ff, bias=False)
        self.w_down = nn.Linear(d_ff, d, bias=False)

    def forward(self, x, cos, sin):
        B, T, C = x.shape
        q, k, v = self.qkv(self.n1(x)).chunk(3, dim=-1)
        q = apply_rope(q.view(B, T, self.heads, self.hd).transpose(1, 2), cos, sin)
        k = apply_rope(k.view(B, T, self.heads, self.hd).transpose(1, 2), cos, sin)
        v = v.view(B, T, self.heads, self.hd).transpose(1, 2)
        y = F.scaled_dot_product_attention(q, k, v, is_causal=True)
        x = x + self.proj(y.transpose(1, 2).contiguous().view(B, T, C))
        h2 = self.n2(x)
        return x + self.w_down(F.silu(self.w_gate(h2)) * self.w_up(h2))


class RuPhraseV3(nn.Module):
    def __init__(self, cfg=CFG):
        super().__init__()
        self.cfg = cfg
        self.tok = nn.Embedding(cfg['vocab_size'], cfg['d_model'])
        self.blocks = nn.ModuleList([SwiGLUBlock(cfg['d_model'], cfg['n_heads'], cfg['d_ff']) for _ in range(cfg['n_layers'])])
        self.norm_f = RMSNorm(cfg['d_model'])
        self.apply(self._init_weights)

    def _init_weights(self, m):
        if isinstance(m, (nn.Linear, nn.Embedding)):
            nn.init.normal_(m.weight, mean=0.0, std=0.02)

    def forward(self, idx, cos, sin):
        x = self.tok(idx)
        for blk in self.blocks:
            x = blk(x, cos, sin)
        return F.linear(self.norm_f(x), self.tok.weight)


def build_vocab_and_encode(tr_lines: list[str], va_lines: list[str], vocab_size: int):
    t0 = time.perf_counter()
    counts: Counter[str] = Counter()
    tr_parsed = []
    for line in tr_lines:
        toks = TOK_RE.findall(line)
        if len(toks) < 2:
            continue
        tr_parsed.append(toks)
        for tk in toks:
            if not tk[0].isdigit():
                counts[tk] += 1

    vocab = list(SPECIAL)
    seen = set(vocab)
    for w in FORCE_WORDS:
        if w not in seen:
            vocab.append(w); seen.add(w)
    for w, _ in counts.most_common(vocab_size):
        if len(vocab) >= vocab_size:
            break
        if w not in seen:
            vocab.append(w); seen.add(w)
    w2i = {w: i for i, w in enumerate(vocab)}

    def enc(parsed_list):
        ids, starts = [], []
        for toks in parsed_list:
            starts.append(len(ids))
            ids.append(BOS_ID)
            for tk in toks:
                ids.append(NUM_ID if tk[0].isdigit() else w2i.get(tk, UNK_ID))
            ids.append(EOS_ID)
        return np.array(ids, dtype=np.uint16), np.array(starts, dtype=np.int64)

    va_parsed = [TOK_RE.findall(l) for l in va_lines]
    va_parsed = [t for t in va_parsed if len(t) >= 2]
    tr_arr, tr_st = enc(tr_parsed)
    va_arr, _ = enc(va_parsed)
    print(f'Encoded train={len(tr_arr)/1e6:.2f}M, val={len(va_arr)/1e6:.2f}M word toks, vocab={len(vocab)} in {time.perf_counter()-t0:.1f}s', flush=True)
    return vocab, tr_arr, tr_st, va_arr


def export_int8(model: RuPhraseV3, vocab: list[str], out_path: Path, val_ppl: float) -> None:
    model.eval().cpu()
    tensors, blob = [], bytearray()

    def pack_mat(name: str, w: torch.Tensor):
        arr = w.detach().float().numpy()
        scales = np.maximum(np.max(np.abs(arr), axis=-1, keepdims=True) / 127.0, 1e-8).astype(np.float32)
        q = np.clip(np.round(arr / scales), -127, 127).astype(np.int8)
        tensors.append({'name': name, 'dtype': 'i8', 'shape': list(arr.shape), 'q_off': len(blob), 'q_len': q.nbytes, 's_off': len(blob) + q.nbytes, 's_len': scales.nbytes})
        blob.extend(q.tobytes()); blob.extend(scales.reshape(-1).tobytes())

    def pack_vec(name: str, v: torch.Tensor):
        arr = v.detach().float().numpy().astype(np.float32)
        tensors.append({'name': name, 'dtype': 'f32', 'shape': list(arr.shape), 'off': len(blob), 'len': arr.nbytes})
        blob.extend(arr.tobytes())

    pack_mat('tok', model.tok.weight)
    for i, b in enumerate(model.blocks):
        pack_vec(f'b{i}.n1', b.n1.weight); pack_mat(f'b{i}.qkv', b.qkv.weight); pack_mat(f'b{i}.proj', b.proj.weight)
        pack_vec(f'b{i}.n2', b.n2.weight); pack_mat(f'b{i}.w_gate', b.w_gate.weight); pack_mat(f'b{i}.w_up', b.w_up.weight); pack_mat(f'b{i}.w_down', b.w_down.weight)
    pack_vec('norm_f', model.norm_f.weight)

    meta = dict(model.cfg, vocab=vocab, params=sum(p.numel() for p in model.parameters()), val_ppl=round(val_ppl, 2), tensors=tensors)
    meta_bytes = json.dumps(meta, ensure_ascii=False).encode('utf-8')
    with out_path.open('wb') as f:
        f.write(b'MSRP'); f.write(struct.pack('<I', len(meta_bytes))); f.write(meta_bytes); f.write(blob)
    print(f'Exported RuPhrase v3 INT8: {out_path} ({out_path.stat().st_size / (1024*1024):.2f} MB, {meta["params"]:,} params, val_ppl={val_ppl:.2f})', flush=True)


def main() -> None:
    torch.backends.cuda.matmul.allow_tf32 = True
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    print('Device:', device, torch.cuda.get_device_name(0) if device.type == 'cuda' else 'CPU', flush=True)

    all_lines = CORPUS_V3.read_text(encoding='utf-8').splitlines()
    tr_lines = all_lines[:-35000]
    va_lines = all_lines[-28000:]
    vocab, tr_tok, tr_starts, va_tok = build_vocab_and_encode(tr_lines, va_lines, CFG['vocab_size'])
    cfg = dict(CFG, vocab_size=len(vocab))
    tr_starts = tr_starts[tr_starts < len(tr_tok) - cfg['max_seq'] - 2]

    model = RuPhraseV3(cfg).to(device)
    print(f'RuPhrase v3 params: {sum(p.numel() for p in model.parameters()):,}', flush=True)
    cos, sin = build_rope_cache(cfg['max_seq'], cfg['d_model'] // cfg['n_heads'], device)

    MICRO_B, ACCUM, T = 64, 4, cfg['max_seq']
    STEPS, WARMUP = 7500, 350
    MAX_LR, MIN_LR = 2.5e-3, 1.5e-4
    opt = torch.optim.AdamW(model.parameters(), lr=MAX_LR, weight_decay=0.015, betas=(0.9, 0.95))
    t0 = time.perf_counter()
    ar = np.arange(T + 1, dtype=np.int64)[None, :]

    def sample_batch(src_tok, src_starts=None, bsz=MICRO_B):
        half = (bsz * 3) // 4 if src_starts is not None and len(src_starts) > bsz else 0
        offs = []
        if half:
            offs.append(src_starts[np.random.randint(0, len(src_starts), size=half)])
        offs.append(np.random.randint(0, len(src_tok) - T - 2, size=bsz - half))
        pos = np.concatenate(offs)[:, None]
        chunk = src_tok[pos + ar].astype(np.int64)
        return (
            torch.from_numpy(chunk[:, :-1]).to(device, non_blocking=True),
            torch.from_numpy(chunk[:, 1:]).to(device, non_blocking=True),
        )

    @torch.no_grad()
    def eval_ppl():
        model.eval()
        losses = []
        for _ in range(32):
            x, y = sample_batch(va_tok, None, MICRO_B)
            with torch.amp.autocast('cuda', dtype=torch.bfloat16, enabled=(device.type == 'cuda')):
                logits = model(x, cos, sin)
                losses.append(F.cross_entropy(logits.view(-1, cfg['vocab_size']), y.view(-1), ignore_index=UNK_ID).item())
        model.train()
        return math.exp(min(20.0, sum(losses) / len(losses)))

    best_ppl = 1e9
    for step in range(1, STEPS + 1):
        lr = MAX_LR * (step / WARMUP) if step <= WARMUP else MIN_LR + 0.5 * (MAX_LR - MIN_LR) * (1 + math.cos(math.pi * (step - WARMUP) / (STEPS - WARMUP)))
        for g in opt.param_groups:
            g['lr'] = lr
        opt.zero_grad(set_to_none=True)
        loss_acc = 0.0
        for _ in range(ACCUM):
            x, y = sample_batch(tr_tok, tr_starts, MICRO_B)
            with torch.amp.autocast('cuda', dtype=torch.bfloat16, enabled=(device.type == 'cuda')):
                logits = model(x, cos, sin)
                loss = F.cross_entropy(logits.view(-1, cfg['vocab_size']), y.view(-1), ignore_index=UNK_ID) / ACCUM
            loss.backward()
            loss_acc += loss.item()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step()

        if step % 500 == 0 or step == 1:
            ppl = eval_ppl()
            tag = ''
            if ppl < best_ppl:
                best_ppl = ppl
                export_int8(model, vocab, OUT_PHRASE, ppl)
                model.to(device).train()
                tag = ' *BEST*'
            print(f'step {step:5d}/{STEPS} | loss={loss_acc:.4f} | val_ppl={ppl:.2f} | lr={lr:.5f} | {time.perf_counter()-t0:.1f}s{tag}', flush=True)

    print(f'Finished! Best val_ppl={best_ppl:.2f} saved to {OUT_PHRASE}', flush=True)


if __name__ == '__main__':
    main()
