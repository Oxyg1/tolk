"""Lossless-quality QAT compression for Tolk Pro v5 -> NRP3 packed binary.
Supports per-matrix bit-widths:
  - q6_all:        6-bit (-31..+31) on all matrices -> ~17.5 MB (-25% vs INT8!)
  - mixed_tok8_6:  8-bit on tok embeddings + 6-bit on 8 transformer blocks -> ~19.8 MB (-15%)
  - q5_blocks:     8-bit on tok + 5-bit on blocks -> ~18.0 MB
Runs short STE QAT fine-tuning on RTX 4060 so quantized PPL matches or beats INT8!
"""
import argparse
import copy
import json
import math
import struct
import time
from pathlib import Path
import numpy as np
import torch
import torch.nn.functional as F

from train_ru_phrase_pro import (
    CFG, PRO_DIR, TOK_JSON, TR_BIN, TR_STARTS, VA_BIN, VA_V3_BIN,
    RuPhrasePro, build_rope_cache,
)

CKPT_V5 = PRO_DIR / "ckpt_pro_v5.pt"


def fake_quant_row(w: torch.Tensor, bpw: int) -> torch.Tensor:
    qmax = float((1 << (bpw - 1)) - 1)  # 127, 31, 15
    with torch.no_grad():
        scales = (w.detach().abs().amax(dim=-1, keepdim=True) / qmax).clamp(min=1e-8)
        q = torch.clamp(torch.round(w.detach() / scales), -qmax, qmax) * scales
    return w + (q - w).detach()


def forward_qat_bits(model: RuPhrasePro, idx: torch.Tensor, cos: torch.Tensor, sin: torch.Tensor, tok_b: int, blk_b: int):
    tok_w = fake_quant_row(model.tok.weight, tok_b)
    x = F.embedding(idx, tok_w)
    for b in model.blocks:
        B, T, C = x.shape
        qkv = F.linear(b.n1(x), fake_quant_row(b.qkv.weight, blk_b))
        q, k, v = qkv.chunk(3, dim=-1)
        c_r, s_r = cos[:T].unsqueeze(0).unsqueeze(0), sin[:T].unsqueeze(0).unsqueeze(0)
        q = q.view(B, T, b.heads, b.hd).transpose(1, 2)
        k = k.view(B, T, b.heads, b.hd).transpose(1, 2)
        v = v.view(B, T, b.heads, b.hd).transpose(1, 2)
        q = torch.stack([q[..., 0::2] * c_r - q[..., 1::2] * s_r, q[..., 0::2] * s_r + q[..., 1::2] * c_r], dim=-1).flatten(-2)
        k = torch.stack([k[..., 0::2] * c_r - k[..., 1::2] * s_r, k[..., 0::2] * s_r + k[..., 1::2] * c_r], dim=-1).flatten(-2)
        y = F.scaled_dot_product_attention(q, k, v, is_causal=True)
        x = x + F.linear(y.transpose(1, 2).contiguous().view(B, T, C), fake_quant_row(b.proj.weight, blk_b))
        h2 = b.n2(x)
        g = F.silu(F.linear(h2, fake_quant_row(b.w_gate.weight, blk_b)))
        u = F.linear(h2, fake_quant_row(b.w_up.weight, blk_b))
        x = x + F.linear(g * u, fake_quant_row(b.w_down.weight, blk_b))
    return F.linear(model.norm_f(x), tok_w)


def pack_bits_lsb(qi: np.ndarray, bpw: int) -> bytes:
    """Fast vectorized LSB-first bit-packing matching Rust NRP3 Cursor::read_qmat."""
    flat = qi.reshape(-1)
    if bpw == 8:
        return flat.astype(np.int8).tobytes()
    off = (1 << (bpw - 1)) - 1  # 31 for 6-bit, 15 for 5-bit
    u = (flat.astype(np.int32) + off).astype(np.uint64)
    if bpw == 6:
        pad = (-len(u)) % 4
        if pad:
            u = np.pad(u, (0, pad))
        g = u.reshape(-1, 4)
        v = g[:, 0] | (g[:, 1] << 6) | (g[:, 2] << 12) | (g[:, 3] << 18)
        out = np.empty((len(g), 3), dtype=np.uint8)
        out[:, 0] = (v & 0xFF).astype(np.uint8)
        out[:, 1] = ((v >> 8) & 0xFF).astype(np.uint8)
        out[:, 2] = ((v >> 16) & 0xFF).astype(np.uint8)
        nbytes = (flat.size * 6 + 7) // 8
        return out.tobytes()[:nbytes]
    if bpw == 5:
        pad = (-len(u)) % 8
        if pad:
            u = np.pad(u, (0, pad))
        g = u.reshape(-1, 8)
        v = (
            g[:, 0] | (g[:, 1] << 5) | (g[:, 2] << 10) | (g[:, 3] << 15)
            | (g[:, 4] << 20) | (g[:, 5] << 25) | (g[:, 6] << 30) | (g[:, 7] << 35)
        )
        out = np.empty((len(g), 5), dtype=np.uint8)
        for k in range(5):
            out[:, k] = ((v >> (8 * k)) & 0xFF).astype(np.uint8)
        nbytes = (flat.size * 5 + 7) // 8
        return out.tobytes()[:nbytes]
    raise ValueError(f"Unsupported bpw={bpw}")


def export_nrp3(model: RuPhrasePro, vocab_list: list[str], merges: list[list[str]], out_path: Path, tok_b: int, blk_b: int):
    cfg = model.cfg
    m_lines = [f"{a} {b}" if isinstance(m, (list, tuple)) else str(m) for m in merges for a, b in ([m] if isinstance(m, (list, tuple)) else [(m, "")])]
    m_blob = "\n".join(f"{m[0]} {m[1]}" if isinstance(m, (list, tuple)) else str(m) for m in merges)
    vblob = ("\n".join(vocab_list) + "\n---MERGES---\n" + m_blob).encode("utf-8")
    parts = [
        b"NRP3",
        struct.pack(
            "<7I",
            cfg["n_layers"], cfg["d_model"], cfg["n_heads"],
            cfg["d_ff"], cfg["max_seq"], len(vocab_list), len(vblob),
        ),
        vblob,
    ]

    def write_qmat(t: torch.Tensor, bpw: int):
        w = t.detach().float().cpu().numpy()
        qmax = float((1 << (bpw - 1)) - 1)
        scales = np.maximum(np.max(np.abs(w), axis=1), 1e-8) / qmax
        qi = np.clip(np.round(w / scales[:, None]), -qmax, qmax).astype(np.int8)
        parts.append(bytes([bpw]))
        parts.append(pack_bits_lsb(qi, bpw))
        parts.append(scales.astype("<f4").tobytes())

    def write_f32(t: torch.Tensor):
        parts.append(t.detach().float().cpu().numpy().astype("<f4").tobytes())

    write_qmat(model.tok.weight, tok_b)
    for b in model.blocks:
        write_f32(b.n1.weight)
        write_qmat(b.qkv.weight, blk_b)
        write_qmat(b.proj.weight, blk_b)
        write_f32(b.n2.weight)
        write_qmat(b.w_gate.weight, blk_b)
        write_qmat(b.w_up.weight, blk_b)
        write_qmat(b.w_down.weight, blk_b)
    write_f32(model.norm_f.weight)

    blob = b"".join(parts)
    out_path.write_bytes(blob)
    print(f"Exported NRP3 (tok={tok_b}b, blk={blk_b}b) -> {out_path.name} ({len(blob)/1048576:.2f} MB)", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tok-bits", type=int, default=6)
    ap.add_argument("--blk-bits", type=int, default=6)
    ap.add_argument("--qat-steps", type=int, default=800)
    ap.add_argument("--lr", type=float, default=1.2e-4)
    ap.add_argument("--out", type=Path, default=PRO_DIR / "ru_phrase_pro_v5_nrp3.bin")
    args = ap.parse_args()

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    tok_obj = json.loads(TOK_JSON.read_text(encoding="utf-8"))
    vocab_list, merges = tok_obj["vocab"], tok_obj["merges"]
    cfg = dict(CFG, vocab_size=len(vocab_list))

    tr_tok = np.memmap(TR_BIN, dtype=np.uint16, mode="r")
    tr_starts = np.memmap(TR_STARTS, dtype=np.int64, mode="r")
    va_tok = np.memmap(VA_BIN, dtype=np.uint16, mode="r")
    va_v3_tok = np.memmap(VA_V3_BIN, dtype=np.uint16, mode="r")
    T = cfg["max_seq"]
    valid_starts = tr_starts[tr_starts < len(tr_tok) - T - 2]

    model = RuPhrasePro(cfg).to(device)
    ck = torch.load(CKPT_V5, map_location=device, weights_only=False)
    model.load_state_dict(ck["model"])
    ema = copy.deepcopy(model).eval()
    cos, sin = build_rope_cache(T, cfg["d_model"] // cfg["n_heads"], device)
    ar = np.arange(T + 1, dtype=np.int64)[None, :]
    rng = np.random.default_rng(202699)

    @torch.no_grad()
    def eval_q(m, src, tb, bb, n_batches=60):
        m.eval()
        losses = []
        er = np.random.default_rng(777)
        for _ in range(n_batches):
            pos = er.integers(0, len(src) - T - 2, size=32)[:, None]
            ch = np.asarray(src[pos + ar], dtype=np.int64)
            x, y = torch.from_numpy(ch[:, :-1]).to(device), torch.from_numpy(ch[:, 1:]).to(device)
            with torch.amp.autocast("cuda", dtype=torch.bfloat16):
                logits = forward_qat_bits(m, x, cos, sin, tb, bb)
                losses.append(F.cross_entropy(logits.view(-1, cfg["vocab_size"]), y.view(-1)).item())
        return math.exp(min(20.0, sum(losses) / len(losses)))

    p8_pro = eval_q(model, va_tok, 8, 8)
    p8_v3 = eval_q(model, va_v3_tok, 8, 8)
    pq_pro = eval_q(model, va_tok, args.tok_bits, args.blk_bits)
    pq_v3 = eval_q(model, va_v3_tok, args.tok_bits, args.blk_bits)
    print(f"INT8 ref: val_pro={p8_pro:.3f} val_v3={p8_v3:.3f}", flush=True)
    print(f"PTQ ({args.tok_bits}b/{args.blk_bits}b): val_pro={pq_pro:.3f} val_v3={pq_v3:.3f}", flush=True)

    best_ppl = pq_pro
    best_sd = copy.deepcopy(model.state_dict())
    if args.qat_steps > 0:
        opt = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=0.01, betas=(0.9, 0.95), fused=True)
        t0 = time.perf_counter()
        model.train()
        for step in range(1, args.qat_steps + 1):
            lr = 2e-5 + 0.5 * (args.lr - 2e-5) * (1.0 + math.cos(math.pi * step / args.qat_steps))
            for g in opt.param_groups:
                g["lr"] = lr
            opt.zero_grad(set_to_none=True)
            for _ in range(8):
                offs = np.concatenate([
                    valid_starts[rng.integers(0, len(valid_starts), size=24)],
                    rng.integers(0, len(tr_tok) - T - 2, size=8),
                ])[:, None]
                ch = np.asarray(tr_tok[offs + ar], dtype=np.int64)
                x, y = torch.from_numpy(ch[:, :-1]).to(device, non_blocking=True), torch.from_numpy(ch[:, 1:]).to(device, non_blocking=True)
                with torch.amp.autocast("cuda", dtype=torch.bfloat16):
                    logits = forward_qat_bits(model, x, cos, sin, args.tok_bits, args.blk_bits)
                    loss = F.cross_entropy(logits.view(-1, cfg["vocab_size"]), y.view(-1)) / 8.0
                loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            with torch.no_grad():
                for pe, p in zip(ema.parameters(), model.parameters()):
                    pe.mul_(0.992).add_(p, alpha=0.008)
            if step % 200 == 0 or step == args.qat_steps:
                pr = eval_q(model, va_tok, args.tok_bits, args.blk_bits)
                pe_v = eval_q(ema, va_tok, args.tok_bits, args.blk_bits)
                pick = ema if pe_v <= pr else model
                pv = min(pr, pe_v)
                pv3 = eval_q(pick, va_v3_tok, args.tok_bits, args.blk_bits)
                mark = ""
                if pv < best_ppl:
                    best_ppl = pv
                    best_sd = copy.deepcopy(pick.state_dict())
                    mark = " *BEST*"
                print(f"QAT step {step:4d}/{args.qat_steps} lr={lr:.2e} val_pro={pv:.3f} val_v3={pv3:.3f} ({time.perf_counter()-t0:.0f}s){mark}", flush=True)
                model.train()

    model.load_state_dict(best_sd)
    export_nrp3(model, vocab_list, merges, args.out, args.tok_bits, args.blk_bits)
    print(f"FINAL NRP3 ({args.tok_bits}b/{args.blk_bits}b) best val_pro={best_ppl:.3f} vs INT8 ref={p8_pro:.3f}", flush=True)


if __name__ == "__main__":
    main()
