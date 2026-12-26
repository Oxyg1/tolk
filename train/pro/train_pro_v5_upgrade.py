"""Upgrade Tolk Pro v4 -> v5 on RTX 4060:
- Warm-restart cosine continuation (+12,000 steps -> step 19,000, ~295M more tokens)
- Exponential Moving Average (EMA decay=0.9985) for sharper generalization
- Final 1,200 steps of INT8 per-row Fake-Quantization-Aware Training (QAT STE)
  matching NRP2 Rust export bit-for-bit, minimizing quantization loss to ~0.
Saves backup of v4 first; exports upgraded INT8 NRP2 to engine/ru_phrase_pro.bin
and EMA checkpoint to pro/ckpt_pro_v5.pt.
"""
import argparse
import copy
import json
import math
import shutil
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F

from train_ru_phrase_pro import (
    CFG,
    CKPT_PATH,
    OUT_PRO,
    PRO_DIR,
    TOK_JSON,
    TR_BIN,
    TR_STARTS,
    VA_BIN,
    VA_V3_BIN,
    RuPhrasePro,
    build_rope_cache,
    export_nrp2,
)

CKPT_V5 = PRO_DIR / 'ckpt_pro_v5.pt'
V4_BACKUP = PRO_DIR / 'ru_phrase_pro_v4_backup.bin'


def fake_quant_int8_rowwise(w: torch.Tensor) -> torch.Tensor:
    """Bit-identical STE simulator for NRP2 per-row symmetric INT8 quantization."""
    with torch.no_grad():
        scales = (w.detach().abs().amax(dim=-1, keepdim=True) / 127.0).clamp(min=1e-8)
        q = torch.clamp(torch.round(w.detach() / scales), -127.0, 127.0) * scales
    return w + (q - w).detach()


def forward_qat(model: RuPhrasePro, idx: torch.Tensor, cos: torch.Tensor, sin: torch.Tensor) -> torch.Tensor:
    tok_w = fake_quant_int8_rowwise(model.tok.weight)
    x = F.embedding(idx, tok_w)
    for b in model.blocks:
        B, T, C = x.shape
        qkv = F.linear(b.n1(x), fake_quant_int8_rowwise(b.qkv.weight))
        q, k, v = qkv.chunk(3, dim=-1)
        t = T
        c_r, s_r = cos[:t].unsqueeze(0).unsqueeze(0), sin[:t].unsqueeze(0).unsqueeze(0)
        q = q.view(B, T, b.heads, b.hd).transpose(1, 2)
        k = k.view(B, T, b.heads, b.hd).transpose(1, 2)
        v = v.view(B, T, b.heads, b.hd).transpose(1, 2)
        q = torch.stack([q[..., 0::2] * c_r - q[..., 1::2] * s_r, q[..., 0::2] * s_r + q[..., 1::2] * c_r], dim=-1).flatten(-2)
        k = torch.stack([k[..., 0::2] * c_r - k[..., 1::2] * s_r, k[..., 0::2] * s_r + k[..., 1::2] * c_r], dim=-1).flatten(-2)
        y = F.scaled_dot_product_attention(q, k, v, is_causal=True)
        x = x + F.linear(y.transpose(1, 2).contiguous().view(B, T, C), fake_quant_int8_rowwise(b.proj.weight))
        h2 = b.n2(x)
        g = F.silu(F.linear(h2, fake_quant_int8_rowwise(b.w_gate.weight)))
        u = F.linear(h2, fake_quant_int8_rowwise(b.w_up.weight))
        x = x + F.linear(g * u, fake_quant_int8_rowwise(b.w_down.weight))
    return F.linear(model.norm_f(x), tok_w)


@torch.no_grad()
def update_ema(ema_model: RuPhrasePro, model: RuPhrasePro, decay: float) -> None:
    for pe, p in zip(ema_model.parameters(), model.parameters()):
        pe.mul_(decay).add_(p, alpha=1.0 - decay)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument('--extra-steps', type=int, default=12000)
    ap.add_argument('--qat-steps', type=int, default=1200)
    ap.add_argument('--micro-batch', type=int, default=32)
    ap.add_argument('--accum', type=int, default=8)
    ap.add_argument('--peak-lr', type=float, default=8.5e-4)
    ap.add_argument('--min-lr', type=float, default=3.5e-5)
    args = ap.parse_args()

    if OUT_PRO.exists() and not V4_BACKUP.exists():
        shutil.copy2(OUT_PRO, V4_BACKUP)
        print(f'Backed up v4 -> {V4_BACKUP.name}', flush=True)

    torch.backends.cuda.matmul.allow_tf32 = True
    torch.backends.cudnn.allow_tf32 = True
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    print('Device:', device, torch.cuda.get_device_name(0) if device.type == 'cuda' else 'CPU', flush=True)

    tok_obj = json.loads(TOK_JSON.read_text(encoding='utf-8'))
    vocab_list, merges = tok_obj['vocab'], tok_obj['merges']
    cfg = dict(CFG, vocab_size=len(vocab_list))

    tr_tok = np.memmap(TR_BIN, dtype=np.uint16, mode='r')
    tr_starts = np.memmap(TR_STARTS, dtype=np.int64, mode='r')
    va_tok = np.memmap(VA_BIN, dtype=np.uint16, mode='r')
    va_v3_tok = np.memmap(VA_V3_BIN, dtype=np.uint16, mode='r')

    T = cfg['max_seq']
    valid_starts = tr_starts[tr_starts < len(tr_tok) - T - 2]

    model = RuPhrasePro(cfg).to(device)
    src_ckpt = CKPT_V5 if CKPT_V5.exists() else CKPT_PATH
    ck = torch.load(src_ckpt, map_location=device, weights_only=False)
    model.load_state_dict(ck['model'])
    base_step = int(ck.get('step', 7000))
    best_ppl = float(ck.get('best_ppl', 72.28))
    print(f'Loaded {src_ckpt.name} at step {base_step} (best_ppl={best_ppl:.2f})', flush=True)

    ema_model = copy.deepcopy(model).eval()
    cos, sin = build_rope_cache(T, cfg['d_model'] // cfg['n_heads'], device)

    opt = torch.optim.AdamW(
        model.parameters(), lr=args.peak_lr, weight_decay=0.025, betas=(0.9, 0.95),
        fused=(device.type == 'cuda'),
    )
    ar = np.arange(T + 1, dtype=np.int64)[None, :]
    rng = np.random.default_rng(202655 + base_step)

    def sample_batch(src_tok, starts_arr=None, bsz=args.micro_batch):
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
    def eval_ppl(m, src_tok, n_batches=40, use_qat=False):
        m.eval()
        losses = []
        ev_rng = np.random.default_rng(777)
        for _ in range(n_batches):
            pos = ev_rng.integers(0, len(src_tok) - T - 2, size=args.micro_batch)[:, None]
            chunk = np.asarray(src_tok[pos + ar], dtype=np.int64)
            x = torch.from_numpy(chunk[:, :-1]).to(device, non_blocking=True)
            y = torch.from_numpy(chunk[:, 1:]).to(device, non_blocking=True)
            with torch.amp.autocast('cuda', dtype=torch.bfloat16, enabled=(device.type == 'cuda')):
                logits = forward_qat(m, x, cos, sin) if use_qat else m(x, cos, sin)
                losses.append(F.cross_entropy(logits.view(-1, cfg['vocab_size']), y.view(-1)).item())
        return math.exp(min(20.0, sum(losses) / len(losses)))

    base_pro = eval_ppl(model, va_tok, use_qat=True)
    base_v3 = eval_ppl(model, va_v3_tok, use_qat=True)
    print(f'Baseline INT8 PPL -> val_pro={base_pro:.2f} | val_v3={base_v3:.2f}', flush=True)
    best_q_ppl = base_pro

    warmup = 300
    total_extra = args.extra_steps
    qat_start = max(1, total_extra - args.qat_steps)
    toks_per_step = args.micro_batch * args.accum * T
    t0 = time.perf_counter()

    model.train()
    for i in range(1, total_extra + 1):
        step = base_step + i
        in_qat = i >= qat_start
        if i <= warmup:
            lr = 1.0e-4 + (args.peak_lr - 1.0e-4) * (i / warmup)
        else:
            prog = (i - warmup) / max(1, total_extra - warmup)
            lr = args.min_lr + 0.5 * (args.peak_lr - args.min_lr) * (1.0 + math.cos(math.pi * prog))
        for g in opt.param_groups:
            g['lr'] = lr

        opt.zero_grad(set_to_none=True)
        loss_acc = 0.0
        for _ in range(args.accum):
            x, y = sample_batch(tr_tok, valid_starts, args.micro_batch)
            with torch.amp.autocast('cuda', dtype=torch.bfloat16, enabled=(device.type == 'cuda')):
                logits = forward_qat(model, x, cos, sin) if in_qat else model(x, cos, sin)
                loss = F.cross_entropy(logits.view(-1, cfg['vocab_size']), y.view(-1)) / args.accum
            loss.backward()
            loss_acc += loss.item()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step()
        ema_decay = 0.996 if i < 600 else (0.9985 if not in_qat else 0.995)
        update_ema(ema_model, model, ema_decay)

        if i == 1 or i % 500 == 0 or i == qat_start or i == total_extra:
            dt = time.perf_counter() - t0
            tps = (i * toks_per_step) / max(dt, 1e-3)
            eta_m = ((total_extra - i) * toks_per_step) / max(tps, 1.0) / 60.0
            ppl_raw = eval_ppl(model, va_tok, use_qat=True)
            ppl_ema = eval_ppl(ema_model, va_tok, use_qat=True)
            pick = ema_model if ppl_ema <= ppl_raw else model
            ppl_q = min(ppl_raw, ppl_ema)
            ppl_v3 = eval_ppl(pick, va_v3_tok, use_qat=True)
            tag = 'QAT' if in_qat else 'FP'
            star = ''
            if ppl_q < best_q_ppl:
                best_q_ppl = ppl_q
                star = ' *BEST*'
                torch.save({
                    'step': step,
                    'model': pick.state_dict(),
                    'best_ppl': best_q_ppl,
                    'val_v3_ppl': ppl_v3,
                    'cfg': cfg,
                }, CKPT_V5)
                export_nrp2(pick, vocab_list, merges, OUT_PRO)
            src_tag = 'EMA' if ppl_ema <= ppl_raw else 'RAW'
            print(
                f'step {step:5d} [{tag}/{src_tag}] lr={lr:.2e} loss={loss_acc:.4f} '
                f'val_pro_q8={ppl_q:.2f} val_v3_q8={ppl_v3:.2f} '
                f'{tps/1000:.1f}k tok/s ETA={eta_m:.1f}m{star}',
                flush=True,
            )
            model.train()

    print(f'DONE Tolk Pro v5! Best INT8 val_pro={best_q_ppl:.2f} (from v4 {base_pro:.2f})', flush=True)


if __name__ == '__main__':
    main()
