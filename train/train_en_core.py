"""Train our 100% original EnCore v1: 5-layer SwiGLU + RoPE English character Transformer
(~540 KB INT8) on RTX 4060 CUDA and export directly to engine/en_core_nat.bin (NRC2 format)."""
import math
import struct
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

from train_ru_core_v2 import RuCoreV2, build_rope_cache

BASE = Path(__file__).resolve().parent.parent
CORPUS = Path(__file__).resolve().parent / 'data' / 'en_corpus.txt'
OUT_NAT = BASE / 'engine' / 'en_core_nat.bin'

VOCAB_CHARS = list("abcdefghijklmnopqrstuvwxyz 0123456789.,!?;:-()\"'")
VOCAB = ['<BOS>'] + VOCAB_CHARS
CHAR2ID = {c: i for i, c in enumerate(VOCAB)}
BOS_ID = 0

CFG = {
    'arch': 'swiglu_rope_v2',
    'vocab': ''.join(VOCAB_CHARS),
    'vocab_size': len(VOCAB),
    'n_layers': 5,
    'd_model': 96,
    'n_heads': 4,
    'd_ff': 240,
    'max_seq': 128,
}


def encode_corpus(path: Path) -> tuple[np.ndarray, np.ndarray]:
    t0 = time.perf_counter()
    lines = path.read_text(encoding='utf-8').splitlines()
    buf = bytearray()
    starts = np.empty(len(lines), dtype=np.int64)
    c2i = CHAR2ID
    pos = 0
    for idx, line in enumerate(lines):
        starts[idx] = pos
        buf.append(BOS_ID)
        pos += 1
        row = [c2i[c] for c in line if c in c2i]
        buf.extend(row)
        pos += len(row)
    print(f'Encoded {len(lines):,} lines ({pos/1e6:.2f}M chars) in {time.perf_counter()-t0:.1f}s', flush=True)
    return np.frombuffer(buf, dtype=np.uint8).copy(), starts


def export_nat(model: RuCoreV2, dst: Path) -> None:
    vocab_bytes = CFG['vocab'].encode('utf-8')

    def write_mat(f, w: torch.Tensor):
        arr = w.detach().float().cpu().numpy()
        scales = np.maximum(np.max(np.abs(arr), axis=-1, keepdims=True) / 127.0, 1e-8).astype(np.float32)
        q = np.clip(np.round(arr / scales), -127, 127).astype(np.int8)
        f.write(q.tobytes())
        f.write(scales.reshape(-1).tobytes())

    def write_vec(f, v: torch.Tensor):
        f.write(v.detach().float().cpu().numpy().astype(np.float32).tobytes())

    with dst.open('wb') as f:
        f.write(b'NRC2')
        f.write(struct.pack(
            '<IIIIIII',
            CFG['n_layers'], CFG['d_model'], CFG['n_heads'],
            CFG['d_ff'], CFG['max_seq'], CFG['vocab_size'], len(vocab_bytes),
        ))
        f.write(vocab_bytes)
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
    print(f'Exported {dst.name}: {dst.stat().st_size/1024:.1f} KB (params={sum(p.numel() for p in model.parameters()):,})', flush=True)


def main() -> None:
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    torch.manual_seed(42)
    tokens, starts = encode_corpus(CORPUS)
    n_lines = len(starts)
    split = int(n_lines * 0.97)
    tr_end = int(starts[split])
    tr_tok = tokens[:tr_end]
    va_tok = tokens[tr_end:]

    seq = CFG['max_seq']
    batch = 128
    steps = 4500
    lr_max = 3.5e-3

    model = RuCoreV2(CFG).to(device)
    print(f'EnCore v1 on {device} | params={sum(p.numel() for p in model.parameters()):,}', flush=True)
    cos, sin = build_rope_cache(seq, CFG['d_model'] // CFG['n_heads'], device)
    opt = torch.optim.AdamW(model.parameters(), lr=lr_max, betas=(0.9, 0.95), weight_decay=0.02)
    scaler = torch.amp.GradScaler('cuda', enabled=(device.type == 'cuda'))

    rng = np.random.default_rng(2026)
    offsets = np.arange(seq + 1, dtype=np.int64)

    def get_batch(arr: np.ndarray, bsz: int):
        ix = rng.integers(0, len(arr) - seq - 2, size=bsz)
        chunk = arr[ix[:, None] + offsets[None, :]]
        t = torch.from_numpy(chunk.astype(np.int64)).to(device, non_blocking=True)
        return t[:, :-1], t[:, 1:]

    @torch.no_grad()
    def eval_bpc() -> float:
        model.eval()
        losses = []
        for _ in range(30):
            x, y = get_batch(va_tok, 128)
            with torch.amp.autocast('cuda', dtype=torch.bfloat16, enabled=(device.type == 'cuda')):
                logits = model(x, cos, sin)
                loss = F.cross_entropy(logits.reshape(-1, CFG['vocab_size']), y.reshape(-1))
            losses.append(float(loss.item()))
        model.train()
        return (sum(losses) / len(losses)) / math.log(2.0)

    t0 = time.perf_counter()
    best_bpc = 99.0
    for step in range(1, steps + 1):
        if step <= 150:
            lr = lr_max * step / 150.0
        else:
            prog = (step - 150) / max(steps - 150, 1)
            lr = 2e-4 + 0.5 * (lr_max - 2e-4) * (1.0 + math.cos(math.pi * prog))
        for g in opt.param_groups:
            g['lr'] = lr
        x, y = get_batch(tr_tok, batch)
        opt.zero_grad(set_to_none=True)
        with torch.amp.autocast('cuda', dtype=torch.bfloat16, enabled=(device.type == 'cuda')):
            logits = model(x, cos, sin)
            loss = F.cross_entropy(logits.reshape(-1, CFG['vocab_size']), y.reshape(-1))
        scaler.scale(loss).backward()
        scaler.unscale_(opt)
        nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        scaler.step(opt)
        scaler.update()

        if step % 500 == 0 or step == steps:
            bpc = eval_bpc()
            elapsed = time.perf_counter() - t0
            print(f'step {step:4d}/{steps} | train_bpc={loss.item()/math.log(2):.4f} | val_bpc={bpc:.4f} | {elapsed:.1f}s', flush=True)
            if bpc < best_bpc:
                best_bpc = bpc
                export_nat(model, OUT_NAT)

    print(f'DONE EnCore v1 | best val_bpc={best_bpc:.4f}', flush=True)


if __name__ == '__main__':
    main()
