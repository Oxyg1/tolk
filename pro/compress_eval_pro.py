"""Evaluate lossless & near-lossless compression strategies on Tolk Pro v5 (ckpt_pro_v5.pt).
Compares exact validation PPL (val_pro & val_v3) + raw/zlib/zstd byte sizes for:
  - FP32 reference
  - INT8 per-row (NRP2, current 23.23 MB)
  - Q6 per-row (-31..+31, 6-bit packed -> 17.5 MB, zero runtime overhead!)
  - Q6 per-group-64
  - Q5 per-row (-15..+15, 5-bit packed -> 14.6 MB)
  - Q5 per-group-32
  - Q4 per-group-32 (-7..+7 -> 13.4 MB)
  - Mixed (tok=INT8, blocks=Q6 per-row -> 19.8 MB)
"""
import copy
import json
import math
import zlib
from pathlib import Path
import numpy as np
import torch
import torch.nn.functional as F

from train_ru_phrase_pro import (
    CFG, PRO_DIR, TOK_JSON, VA_BIN, VA_V3_BIN, RuPhrasePro, build_rope_cache,
)

CKPT_V5 = PRO_DIR / "ckpt_pro_v5.pt"


def quant_row(w: torch.Tensor, qmax: int) -> tuple[torch.Tensor, np.ndarray, np.ndarray]:
    scales = (w.abs().amax(dim=-1, keepdim=True) / float(qmax)).clamp(min=1e-8)
    qi = torch.clamp(torch.round(w / scales), -qmax, qmax)
    return qi * scales, qi.to(torch.int8).cpu().numpy(), scales.squeeze(-1).cpu().numpy().astype(np.float32)


def quant_group(w: torch.Tensor, qmax: int, g: int) -> tuple[torch.Tensor, int]:
    r, c = w.shape
    wg = w.view(r, c // g, g)
    scales = (wg.abs().amax(dim=-1, keepdim=True) / float(qmax)).clamp(min=1e-8)
    qi = torch.clamp(torch.round(wg / scales), -qmax, qmax)
    dq = (qi * scales).view(r, c)
    bits = int(math.ceil(math.log2(2 * qmax + 1)))
    raw_bytes = (r * c * bits + 7) // 8 + (r * (c // g) * 2)  # fp16 group scales
    return dq, raw_bytes


@torch.no_grad()
def eval_ppl(model: RuPhrasePro, va_tok, cos, sin, device, n_batches: int = 80, batch: int = 32) -> float:
    model.eval()
    T = cos.size(0)
    rng = np.random.default_rng(777)
    max_i = len(va_tok) - T - 2
    losses = []
    for _ in range(n_batches):
        ix = rng.integers(0, max_i, size=batch)
        seq = np.stack([va_tok[i:i + T + 1] for i in ix]).astype(np.int64)
        x = torch.from_numpy(seq[:, :-1]).to(device)
        y = torch.from_numpy(seq[:, 1:]).to(device)
        with torch.amp.autocast("cuda", dtype=torch.bfloat16):
            logits = model(x, cos, sin)
            loss = F.cross_entropy(logits.reshape(-1, logits.size(-1)), y.reshape(-1))
        losses.append(loss.item())
    return math.exp(float(np.mean(losses)))


def apply_scheme(base_sd: dict, scheme: str) -> tuple[dict, int, bytes]:
    sd = {}
    total_raw = 0
    packed_chunks = []
    for k, v in base_sd.items():
        if v.ndim != 2:
            sd[k] = v.clone()
            total_raw += v.numel() * 4
            continue
        is_tok = (k == "tok.weight")
        if scheme == "fp32":
            sd[k] = v.clone()
            total_raw += v.numel() * 4
        elif scheme == "int8_row":
            dq, qi, sc = quant_row(v, 127)
            sd[k] = dq
            total_raw += qi.size + sc.size * 4
            packed_chunks.append(qi.tobytes())
        elif scheme == "q6_row":
            dq, qi, sc = quant_row(v, 31)
            sd[k] = dq
            total_raw += (qi.size * 6 + 7) // 8 + sc.size * 4
            packed_chunks.append(qi.tobytes())
        elif scheme == "mixed_tok8_blk6":
            qm = 127 if is_tok else 31
            dq, qi, sc = quant_row(v, qm)
            sd[k] = dq
            bits = 8 if is_tok else 6
            total_raw += (qi.size * bits + 7) // 8 + sc.size * 4
            packed_chunks.append(qi.tobytes())
        elif scheme == "q5_row":
            dq, qi, sc = quant_row(v, 15)
            sd[k] = dq
            total_raw += (qi.size * 5 + 7) // 8 + sc.size * 4
            packed_chunks.append(qi.tobytes())
        elif scheme == "q6_g64":
            dq, nb = quant_group(v, 31, 64)
            sd[k] = dq
            total_raw += nb
        elif scheme == "q5_g32":
            dq, nb = quant_group(v, 15, 32)
            sd[k] = dq
            total_raw += nb
        elif scheme == "q4_g32":
            dq, nb = quant_group(v, 7, 32)
            sd[k] = dq
            total_raw += nb
    return sd, total_raw, b"".join(packed_chunks)


def main():
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    tok_obj = json.loads(TOK_JSON.read_text(encoding="utf-8"))
    cfg = dict(CFG, vocab_size=len(tok_obj["vocab"]))
    va_pro = np.memmap(VA_BIN, dtype=np.uint16, mode="r")
    va_v3 = np.memmap(VA_V3_BIN, dtype=np.uint16, mode="r")
    ck = torch.load(CKPT_V5, map_location=device, weights_only=False)
    base_sd = ck.get("ema_model", ck["model"])
    model = RuPhrasePro(cfg).to(device)
    cos, sin = build_rope_cache(cfg["max_seq"], cfg["d_model"] // cfg["n_heads"], device)

    try:
        import zstandard as zstd
        cctx = zstd.ZstdCompressor(level=12)
    except Exception:
        cctx = None

    print(f"Evaluating Tolk Pro v5 checkpoint (step={ck.get('step')})...")
    print(f"{'Scheme':<18} {'Raw MB':>8} {'Zlib MB':>8} {'Zstd MB':>8} {'val_pro':>9} {'val_v3':>9}")
    for scheme in ("fp32", "int8_row", "mixed_tok8_blk6", "q6_row", "q6_g64", "q5_row", "q5_g32", "q4_g32"):
        sd, raw_b, qbytes = apply_scheme(base_sd, scheme)
        model.load_state_dict(sd)
        p_pro = eval_ppl(model, va_pro, cos, sin, device)
        p_v3 = eval_ppl(model, va_v3, cos, sin, device)
        z_mb = (len(zlib.compress(qbytes, level=6)) / 1048576.0) if qbytes else 0.0
        zs_mb = (len(cctx.compress(qbytes)) / 1048576.0) if (cctx and qbytes) else 0.0
        print(f"{scheme:<18} {raw_b/1048576:>8.2f} {z_mb:>8.2f} {zs_mb:>8.2f} {p_pro:>9.3f} {p_v3:>9.3f}", flush=True)


if __name__ == "__main__":
    main()
