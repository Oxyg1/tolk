import json
import math
import struct
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

BASE = Path(__file__).resolve().parent.parent
CORPUS_PATH = Path(__file__).resolve().parent / 'data' / 'ru_corpus.txt'
OUT_MODEL = BASE / 'engine' / 'ru_model.bin'

VOCAB_CHARS = list('абвгдежзийклмнопрстуфхцчшщъыьэюя 0123456789.,!?;:-()"\'')
VOCAB = ['<BOS>'] + VOCAB_CHARS
CHAR2ID = {c: i for i, c in enumerate(VOCAB)}
BOS_ID = 0
VOCAB_SIZE = len(VOCAB)

CFG = {
    'vocab': ''.join(VOCAB_CHARS),
    'vocab_size': VOCAB_SIZE,
    'n_layers': 5,
    'd_model': 80,
    'n_heads': 4,
    'd_ff': 224,
    'max_seq': 96,
}


def build_rope_cache(max_seq: int, head_dim: int, device):
    theta = 1.0 / (10000.0 ** (torch.arange(0, head_dim, 2, device=device).float() / head_dim))
    pos = torch.arange(max_seq, device=device).float()
    freqs = torch.outer(pos, theta)
    return torch.cos(freqs), torch.sin(freqs)


def apply_rope(x, cos, sin):
    # x: (B, H, T, D)
    t = x.size(2)
    c = cos[:t].unsqueeze(0).unsqueeze(0)
    s = sin[:t].unsqueeze(0).unsqueeze(0)
    x1, x2 = x[..., 0::2], x[..., 1::2]
    out = torch.stack([x1 * c - x2 * s, x1 * s + x2 * c], dim=-1)
    return out.flatten(-2)


class RMSNorm(nn.Module):
    def __init__(self, d: int, eps: float = 1e-5):
        super().__init__()
        self.weight = nn.Parameter(torch.ones(d))
        self.eps = eps

    def forward(self, x):
        return x * torch.rsqrt(x.pow(2).mean(-1, keepdim=True) + self.eps) * self.weight


class Block(nn.Module):
    def __init__(self, d: int, heads: int, d_ff: int):
        super().__init__()
        self.heads = heads
        self.hd = d // heads
        self.n1 = RMSNorm(d)
        self.qkv = nn.Linear(d, 3 * d, bias=False)
        self.proj = nn.Linear(d, d, bias=False)
        self.n2 = RMSNorm(d)
        self.w1 = nn.Linear(d, d_ff, bias=False)
        self.w2 = nn.Linear(d_ff, d, bias=False)

    def forward(self, x, cos, sin):
        B, T, C = x.shape
        h = self.n1(x)
        q, k, v = self.qkv(h).chunk(3, dim=-1)
        q = apply_rope(q.view(B, T, self.heads, self.hd).transpose(1, 2), cos, sin)
        k = apply_rope(k.view(B, T, self.heads, self.hd).transpose(1, 2), cos, sin)
        v = v.view(B, T, self.heads, self.hd).transpose(1, 2)
        y = F.scaled_dot_product_attention(q, k, v, is_causal=True)
        x = x + self.proj(y.transpose(1, 2).contiguous().view(B, T, C))
        x = x + self.w2(F.gelu(self.w1(self.n2(x)), approximate='tanh'))
        return x


class RuMiniTransformer(nn.Module):
    def __init__(self, cfg=CFG):
        super().__init__()
        self.cfg = cfg
        self.tok = nn.Embedding(cfg['vocab_size'], cfg['d_model'])
        self.blocks = nn.ModuleList([Block(cfg['d_model'], cfg['n_heads'], cfg['d_ff']) for _ in range(cfg['n_layers'])])
        self.norm_f = RMSNorm(cfg['d_model'])
        self.apply(self._init_weights)

    def _init_weights(self, m):
        if isinstance(m, (nn.Linear, nn.Embedding)):
            nn.init.normal_(m.weight, mean=0.0, std=0.02)

    def forward(self, idx, cos, sin):
        x = self.tok(idx)
        for blk in self.blocks:
            x = blk(x, cos, sin)
        x = self.norm_f(x)
        return F.linear(x, self.tok.weight)


def encode_corpus(path: Path) -> tuple[np.ndarray, np.ndarray]:
    lines = path.read_text(encoding='utf-8').splitlines()
    buf = bytearray()
    starts = []
    for line in lines:
        starts.append(len(buf))
        buf.append(BOS_ID)
        for ch in line:
            tid = CHAR2ID.get(ch)
            if tid is not None:
                buf.append(tid)
    return np.frombuffer(buf, dtype=np.uint8).copy(), np.array(starts, dtype=np.int64)


def export_int8(model: RuMiniTransformer, out_path: Path, val_bpc: float) -> None:
    model.eval().cpu()
    tensors = []
    blob = bytearray()

    def pack_mat(name: str, w: torch.Tensor):
        arr = w.detach().float().numpy()
        scales = np.maximum(np.max(np.abs(arr), axis=-1, keepdims=True) / 127.0, 1e-8).astype(np.float32)
        q = np.clip(np.round(arr / scales), -127, 127).astype(np.int8)
        tensors.append({'name': name, 'dtype': 'i8', 'shape': list(arr.shape), 'q_off': len(blob), 'q_len': q.nbytes, 's_off': len(blob) + q.nbytes, 's_len': scales.nbytes})
        blob.extend(q.tobytes())
        blob.extend(scales.reshape(-1).tobytes())

    def pack_vec(name: str, v: torch.Tensor):
        arr = v.detach().float().numpy().astype(np.float32)
        tensors.append({'name': name, 'dtype': 'f32', 'shape': list(arr.shape), 'off': len(blob), 'len': arr.nbytes})
        blob.extend(arr.tobytes())

    pack_mat('tok', model.tok.weight)
    for i, b in enumerate(model.blocks):
        pack_vec(f'b{i}.n1', b.n1.weight)
        pack_mat(f'b{i}.qkv', b.qkv.weight)
        pack_mat(f'b{i}.proj', b.proj.weight)
        pack_vec(f'b{i}.n2', b.n2.weight)
        pack_mat(f'b{i}.w1', b.w1.weight)
        pack_mat(f'b{i}.w2', b.w2.weight)
    pack_vec('norm_f', model.norm_f.weight)

    meta = dict(model.cfg)
    meta['params'] = sum(p.numel() for p in model.parameters())
    meta['val_bpc'] = round(val_bpc, 4)
    meta['tensors'] = tensors
    meta_bytes = json.dumps(meta, ensure_ascii=False).encode('utf-8')
    with out_path.open('wb') as f:
        f.write(b'MSRU')
        f.write(struct.pack('<I', len(meta_bytes)))
        f.write(meta_bytes)
        f.write(blob)
    print(f'Exported INT8 model: {out_path} ({out_path.stat().st_size / 1024:.1f} KB, {meta["params"]:,} params)')


def main() -> None:
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    if device.type == 'cpu':
        torch.set_num_threads(12)
    print('Device:', device, torch.cuda.get_device_name(0) if device.type == 'cuda' else 'CPU 12 threads')
    tokens, starts = encode_corpus(CORPUS_PATH)
    split_idx = int(len(tokens) * 0.96)
    tr_tok = torch.from_numpy(tokens[:split_idx].astype(np.int64))
    va_tok = torch.from_numpy(tokens[split_idx:].astype(np.int64))
    tr_starts = starts[starts < split_idx - CFG['max_seq'] - 2]
    print(f'Corpus tokens: train={len(tr_tok)/1e6:.2f}M, val={len(va_tok)/1e6:.2f}M, lines={len(tr_starts):,}')

    model = RuMiniTransformer(CFG).to(device)
    print(f'Model params: {sum(p.numel() for p in model.parameters()):,}')
    cos, sin = build_rope_cache(CFG['max_seq'], CFG['d_model'] // CFG['n_heads'], device)

    B = 256 if device.type == 'cuda' else 64
    T = CFG['max_seq']
    STEPS = 4500 if device.type == 'cuda' else 2500
    MAX_LR = 4e-3
    MIN_LR = 3e-4
    opt = torch.optim.AdamW(model.parameters(), lr=MAX_LR, weight_decay=0.01, betas=(0.9, 0.95))
    t0 = time.perf_counter()

    def sample_batch(src_tok, src_starts=None):
        half = B // 2 if src_starts is not None and len(src_starts) > B else 0
        offs = []
        if half:
            idx = np.random.randint(0, len(src_starts), size=half)
            offs.append(src_starts[idx])
        offs.append(np.random.randint(0, len(src_tok) - T - 1, size=B - half))
        pos = np.concatenate(offs)
        x = torch.stack([src_tok[p:p + T] for p in pos]).to(device, non_blocking=True)
        y = torch.stack([src_tok[p + 1:p + T + 1] for p in pos]).to(device, non_blocking=True)
        return x, y

    @torch.no_grad()
    def eval_bpc():
        model.eval()
        losses = []
        for _ in range(16):
            x, y = sample_batch(va_tok)
            with torch.amp.autocast('cuda', dtype=torch.bfloat16, enabled=(device.type == 'cuda')):
                logits = model(x, cos, sin)
                losses.append(F.cross_entropy(logits.view(-1, VOCAB_SIZE), y.view(-1)).item())
        model.train()
        return (sum(losses) / len(losses)) / math.log(2)

    for step in range(1, STEPS + 1):
        lr = MAX_LR * (step / 120) if step <= 120 else MIN_LR + 0.5 * (MAX_LR - MIN_LR) * (1 + math.cos(math.pi * (step - 120) / (STEPS - 120)))
        for g in opt.param_groups:
            g['lr'] = lr
        x, y = sample_batch(tr_tok, tr_starts)
        opt.zero_grad(set_to_none=True)
        with torch.amp.autocast('cuda', dtype=torch.bfloat16, enabled=(device.type == 'cuda')):
            logits = model(x, cos, sin)
            loss = F.cross_entropy(logits.view(-1, VOCAB_SIZE), y.view(-1))
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step()
        if step % 250 == 0 or step == 1:
            bpc = eval_bpc()
            print(f'step {step:4d}/{STEPS} | train_loss={loss.item():.4f} | val_bpc={bpc:.4f} | lr={lr:.5f} | {time.perf_counter()-t0:.1f}s', flush=True)

    final_bpc = eval_bpc()
    export_int8(model, OUT_MODEL, final_bpc)


if __name__ == '__main__':
    main()
