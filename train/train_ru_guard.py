import json
import struct
from pathlib import Path

import numpy as np

BASE = Path(__file__).resolve().parent.parent
DATA_DIR = Path(__file__).resolve().parent / 'data'
TRAIN_PATH = DATA_DIR / 'ru_guard_train.jsonl'
TEST_PATH = DATA_DIR / 'ru_guard_test.jsonl'
OUT_GUARD = BASE / 'engine' / 'ru_guard.bin'

DIM = 4096


def _fnv1a(s: str) -> int:
    h = 2166136261
    for b in s.encode('utf-8'):
        h ^= b
        h = (h * 16777619) & 0xFFFFFFFF
    return h % DIM


def extract_features(text: str) -> np.ndarray:
    t = ' ' + text.strip().lower().replace('ё', 'е') + ' '
    idxs = set()
    n = len(t)
    for i in range(n - 2):
        idxs.add(_fnv1a('3:' + t[i:i + 3]))
    for i in range(n - 3):
        idxs.add(_fnv1a('4:' + t[i:i + 4]))
    for w in t.split():
        if len(w) >= 3:
            idxs.add(_fnv1a('w:' + w))
    return np.fromiter(idxs, dtype=np.int32)


def load_jsonl(path: Path) -> tuple[list[np.ndarray], np.ndarray]:
    xs, ys = [], []
    with path.open('r', encoding='utf-8') as f:
        for line in f:
            row = json.loads(line)
            txt = row.get('text', '')
            if len(txt) < 4:
                continue
            xs.append(extract_features(txt))
            ys.append(int(row.get('label', 0)))
    return xs, np.array(ys, dtype=np.float32)


def main() -> None:
    print('Loading Russian toxicity dataset...')
    tr_x, tr_y = load_jsonl(TRAIN_PATH)
    te_x, te_y = load_jsonl(TEST_PATH)
    print(f'Train: {len(tr_x)} (pos={int(tr_y.sum())}) | Test: {len(te_x)} (pos={int(te_y.sum())})')

    w = np.zeros(DIM, dtype=np.float32)
    b = np.float32(-1.5)
    lr = 0.08
    l2 = 1e-4
    rng = np.random.default_rng(42)

    for epoch in range(1, 7):
        order = rng.permutation(len(tr_x))
        lr_e = lr / (1.0 + 0.35 * (epoch - 1))
        for i in order:
            idx = tr_x[i]
            if len(idx) == 0:
                continue
            y = tr_y[i]
            z = float(w[idx].sum() + b)
            p = 1.0 / (1.0 + np.exp(-np.clip(z, -20.0, 20.0)))
            err = p - y
            w[idx] -= lr_e * (err / np.sqrt(len(idx)) + l2 * w[idx])
            b -= lr_e * err * 0.5

    # Quantize weights to INT8 (exact makes-sense guard.bin style!)
    scale = float(max(np.max(np.abs(w)) / 127.0, 1e-6))
    wq = np.clip(np.round(w / scale), -127, 127).astype(np.int8)
    wd = wq.astype(np.float32) * scale

    scores = np.array([float(wd[idx].sum() + b) for idx in te_x], dtype=np.float32)
    probs = 1.0 / (1.0 + np.exp(-np.clip(scores, -20.0, 20.0)))

    # Pick high-precision threshold (target FPR <= 0.8% on clean messages!)
    best_thr = 0.90
    for thr in np.linspace(0.65, 0.98, 67):
        pred = probs >= thr
        fp = int(((pred == 1) & (te_y == 0)).sum())
        tn = int(((pred == 0) & (te_y == 0)).sum())
        fpr = fp / max(fp + tn, 1)
        if fpr <= 0.008:
            best_thr = float(thr)
            break

    pred = probs >= best_thr
    tp = int(((pred == 1) & (te_y == 1)).sum())
    fp = int(((pred == 1) & (te_y == 0)).sum())
    fn = int(((pred == 0) & (te_y == 1)).sum())
    tn = int(((pred == 0) & (te_y == 0)).sum())
    prec = tp / max(tp + fp, 1)
    rec = tp / max(tp + fn, 1)
    fpr = fp / max(fp + tn, 1)
    print(f'INT8 Guard Eval @ thr={best_thr:.3f}: precision={prec:.3f}, recall={rec:.3f}, FPR={fpr:.4f}')

    with OUT_GUARD.open('wb') as f:
        f.write(b'MSRG')
        f.write(struct.pack('<Ifff', DIM, scale, float(b), best_thr))
        f.write(wq.tobytes())
    print(f'Saved {OUT_GUARD} ({OUT_GUARD.stat().st_size / 1024:.2f} KB)')


if __name__ == '__main__':
    main()
