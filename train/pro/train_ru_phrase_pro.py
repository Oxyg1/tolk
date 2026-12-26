"""Train Tolk Pro (RuPhrase v4 BPE): 8-layer SwiGLU + RoPE 24K-BPE Transformer
(d=384, n_heads=6, d_ff=1024, max_seq=96, ~23.4M params, 0% <UNK>, native 'ё')
on RTX 4060 CUDA (bf16 AMP + TF32 + fused AdamW), exporting directly to engine/ru_phrase_pro.bin (NRP2)."""
import argparse
import json
import math
import struct
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

PRO_DIR = Path(__file__).resolve().parent
ROOT = PRO_DIR.parent
DATA_DIR = PRO_DIR / 'data'

TOK_JSON = PRO_DIR / 'bpe_24k.json'
TR_BIN = DATA_DIR / 'train_ids.u16'
TR_STARTS = DATA_DIR / 'train_starts.i64'
VA_BIN = DATA_DIR / 'val_ids.u16'
VA_V3_BIN = DATA_DIR / 'val_v3_ids.u16'

OUT_PRO = ROOT / 'engine' / 'ru_phrase_pro.bin'
CKPT_PATH = PRO_DIR / 'ckpt_pro.pt'

CFG = {
    'arch': 'swiglu_rope_bpe_pro_v4',
    'vocab_size': 24000,
    'n_layers': 8,
    'd_model': 384,
    'n_heads': 6,
    'd_ff': 1024,
    'max_seq': 96,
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


class RuPhrasePro(nn.Module):
    def __init__(self, cfg=CFG):
        super().__init__()
        self.cfg = cfg
        self.tok = nn.Embedding(cfg['vocab_size'], cfg['d_model'])
        self.blocks = nn.ModuleList([
            SwiGLUBlock(cfg['d_model'], cfg['n_heads'], cfg['d_ff'])
            for _ in range(cfg['n_layers'])
        ])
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


def export_nrp2(model: RuPhrasePro, vocab_list: list[str], merges: list[list[str]], out_path: Path) -> None:
    cfg = model.cfg
    vocab_blob = (
        '\n'.join(vocab_list)
        + '\n---MERGES---\n'
        + '\n'.join(f'{a} {b}' for a, b in merges)
    ).encode('utf-8')

    def write_mat(f, w: torch.Tensor):
        arr = w.detach().float().cpu().numpy()
        scales = np.maximum(np.max(np.abs(arr), axis=-1, keepdims=True) / 127.0, 1e-8).astype(np.float32)
        q = np.clip(np.round(arr / scales), -127, 127).astype(np.int8)
        f.write(q.tobytes())
        f.write(scales.reshape(-1).tobytes())

    def write_vec(f, v: torch.Tensor):
        f.write(v.detach().float().cpu().numpy().astype(np.float32).tobytes())

    tmp_path = out_path.with_suffix('.bin.tmp')
    with tmp_path.open('wb') as f:
        f.write(b'NRP2')
        f.write(struct.pack(
            '<IIIIIII',
            cfg['n_layers'], cfg['d_model'], cfg['n_heads'],
            cfg['d_ff'], cfg['max_seq'], cfg['vocab_size'], len(vocab_blob),
        ))
        f.write(vocab_blob)
        write_mat(f, model.tok.weight)
        for b in model.blocks:
            write_vec(f, b.n1.weight)
            write_mat(f, b.qkv.weight)
            write_mat(f, b.proj.weight)
            write_vec(f, b.n2.weight)
            write_mat(f, b.w_gate.weight)
            write_mat(f, b.w_up.weight)
            write_mat(f, b.w_down.weight)
        write_vec(f, model.norm_f.weight)
    tmp_path.replace(out_path)
    mb = out_path.stat().st_size / (1024 * 1024)
    print(f'  Exported NRP2 INT8 -> {out_path.name} ({mb:.2f} MB)', flush=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--steps', type=int, default=8000)
    parser.add_argument('--micro-batch', type=int, default=32)
    parser.add_argument('--accum', type=int, default=8)
    parser.add_argument('--resume', action='store_true')
    args = parser.parse_args()

    torch.backends.cuda.matmul.allow_tf32 = True
    torch.backends.cudnn.allow_tf32 = True
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    print('Device:', device, torch.cuda.get_device_name(0) if device.type == 'cuda' else 'CPU', flush=True)

    tok_obj = json.loads(TOK_JSON.read_text(encoding='utf-8'))
    vocab_list = tok_obj['vocab']
    merges = tok_obj['merges']
    cfg = dict(CFG, vocab_size=len(vocab_list))

    tr_tok = np.memmap(TR_BIN, dtype=np.uint16, mode='r')
    tr_starts = np.memmap(TR_STARTS, dtype=np.int64, mode='r')
    va_tok = np.memmap(VA_BIN, dtype=np.uint16, mode='r')
    va_v3_tok = np.memmap(VA_V3_BIN, dtype=np.uint16, mode='r')

    T = cfg['max_seq']
    valid_starts = tr_starts[tr_starts < len(tr_tok) - T - 2]
    print(f'Tokens: train={len(tr_tok)/1e6:.2f}M, val_pro={len(va_tok)/1e6:.2f}M, val_v3={len(va_v3_tok)/1e6:.2f}M | starts={len(valid_starts):,}', flush=True)

    model = RuPhrasePro(cfg).to(device)
    n_params = sum(p.numel() for p in model.parameters())
    print(f'RuPhrase Pro params: {n_params:,} ({n_params/1e6:.2f}M)', flush=True)
    cos, sin = build_rope_cache(T, cfg['d_model'] // cfg['n_heads'], device)

    MICRO_B, ACCUM = args.micro_batch, args.accum
    STEPS, WARMUP = args.steps, 400
    MAX_LR, MIN_LR = 1.8e-3, 1.2e-4
    opt = torch.optim.AdamW(
        model.parameters(), lr=MAX_LR, weight_decay=0.02, betas=(0.9, 0.95),
        fused=(device.type == 'cuda'),
    )

    start_step = 0
    best_ppl = 1e9
    if args.resume and CKPT_PATH.exists():
        ck = torch.load(CKPT_PATH, map_location=device, weights_only=False)
        model.load_state_dict(ck['model'])
        opt.load_state_dict(ck['opt'])
        start_step = ck['step']
        best_ppl = ck['best_ppl']
        print(f'Resumed from step {start_step} (best_ppl={best_ppl:.2f})', flush=True)

    ar = np.arange(T + 1, dtype=np.int64)[None, :]
    rng = np.random.default_rng(202620 + start_step)

    def sample_batch(src_tok, starts_arr=None, bsz=MICRO_B):
        half = (bsz * 3) // 4 if starts_arr is not None and len(starts_arr) > bsz else 0
        offs = []
        if half:
            offs.append(starts_arr[rng.integers(0, len(starts_arr), size=half)])
        offs.append(rng.integers(0, len(src_tok) - T - 2, size=bsz - half))
        pos = np.concatenate(offs)[:, None]
        chunk = np.asarray(src_tok[pos + ar], dtype=np.int64)
        return (
            torch.from_numpy(chunk[:, :-1]).to(device, non_blocking=True),
            torch.from_numpy(chunk[:, 1:]).to(device, non_blocking=True),
        )

    @torch.no_grad()
    def eval_ppl(src_tok, n_batches=36):
        model.eval()
        losses = []
        ev_rng = np.random.default_rng(777)
        for _ in range(n_batches):
            pos = ev_rng.integers(0, len(src_tok) - T - 2, size=MICRO_B)[:, None]
            chunk = np.asarray(src_tok[pos + ar], dtype=np.int64)
            x = torch.from_numpy(chunk[:, :-1]).to(device, non_blocking=True)
            y = torch.from_numpy(chunk[:, 1:]).to(device, non_blocking=True)
            with torch.amp.autocast('cuda', dtype=torch.bfloat16, enabled=(device.type == 'cuda')):
                logits = model(x, cos, sin)
                losses.append(F.cross_entropy(logits.view(-1, cfg['vocab_size']), y.view(-1)).item())
        model.train()
        return math.exp(min(20.0, sum(losses) / len(losses)))

    t0 = time.perf_counter()
    toks_per_step = MICRO_B * ACCUM * T
    for step in range(start_step + 1, STEPS + 1):
        lr = MAX_LR * (step / WARMUP) if step <= WARMUP else MIN_LR + 0.5 * (MAX_LR - MIN_LR) * (1.0 + math.cos(math.pi * (step - WARMUP) / max(1, STEPS - WARMUP)))
        for g in opt.param_groups:
            g['lr'] = lr
        opt.zero_grad(set_to_none=True)
        loss_acc = 0.0
        for _ in range(ACCUM):
            x, y = sample_batch(tr_tok, valid_starts, MICRO_B)
            with torch.amp.autocast('cuda', dtype=torch.bfloat16, enabled=(device.type == 'cuda')):
                logits = model(x, cos, sin)
                loss = F.cross_entropy(logits.view(-1, cfg['vocab_size']), y.view(-1)) / ACCUM
            loss.backward()
            loss_acc += loss.item()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step()

        if step == start_step + 1 or step % 250 == 0 or step == STEPS:
            dt = time.perf_counter() - t0
            tps = ((step - start_step) * toks_per_step) / max(dt, 1e-3)
            eta_m = ((STEPS - step) * toks_per_step) / max(tps, 1.0) / 60.0
            ppl_pro = eval_ppl(va_tok)
            ppl_v3 = eval_ppl(va_v3_tok)
            tag = ''
            if ppl_pro < best_ppl:
                best_ppl = ppl_pro
                export_nrp2(model, vocab_list, merges, OUT_PRO)
                tag = ' *BEST*'
            if step % 1000 == 0 or step == STEPS:
                torch.save({'step': step, 'model': model.state_dict(), 'opt': opt.state_dict(), 'best_ppl': best_ppl, 'cfg': cfg}, CKPT_PATH)
            print(
                f'step {step:5d}/{STEPS} | loss={loss_acc:.4f} | val_pro={ppl_pro:.2f} | val_v3={ppl_v3:.2f} | '
                f'{tps/1000:.1f}k tok/s | eta={eta_m:.1f}m | lr={lr:.5f}{tag}',
                flush=True,
            )

    print(f'DONE! Best val_pro_ppl={best_ppl:.2f} | model={OUT_PRO}', flush=True)


if __name__ == '__main__':
    main()
