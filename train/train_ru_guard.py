import json
import struct
from pathlib import Path

import numpy as np

BASE = Path(__file__).resolve().parent.parent
DATA_DIR = Path(__file__).resolve().parent / 'data'
TRAIN_PATH = DATA_DIR / 'ru_guard_train.jsonl'

OUT_GUARD = BASE / 'engine' / 'ru_guard.bin'

DIM = 524288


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



def main() -> None:
    """Train on the same last 128 characters seen by Tolk. Never read test labels."""
    import argparse
    from array import array
    from scipy.sparse import csr_matrix
    from sklearn.linear_model import SGDClassifier
    from sklearn.model_selection import train_test_split

    parser = argparse.ArgumentParser()
    parser.add_argument('--out', type=Path, default=OUT_GUARD)
    args = parser.parse_args()
    indices, offsets, labels = array('i'), [0], []
    seen = set()
    with TRAIN_PATH.open(encoding='utf-8') as f:
        for line in f:
            row = json.loads(line)
            text = row['text'][-128:].strip().lower().replace('ё', 'е')
            if len(text) < 5 or text in seen:
                continue
            seen.add(text)
            indices.frombytes(extract_features(text).tobytes())
            offsets.append(len(indices))
            labels.append(int(row['label']))
    del seen
    x = csr_matrix((np.ones(len(indices), dtype=np.float32), np.frombuffer(indices, dtype=np.int32),
                    np.asarray(offsets, dtype=np.int32)), shape=(len(labels), DIM))
    y = np.asarray(labels)
    train, dev = train_test_split(np.arange(len(y)), test_size=0.15, stratify=y, random_state=74)
    xt, xv = x[train], x[dev]
    print('Train', len(train), 'validation', len(dev))
    best = -1
    for alpha in (5e-4, 2e-4, 1e-4, 6e-5):
        model = SGDClassifier(loss='log_loss', alpha=alpha, average=True, max_iter=25,
                              tol=None, random_state=42).fit(xt, y[train])
        w = model.coef_[0]
        scale = np.float32(max(abs(w).max() / 127, 1e-6))
        bias = np.float32(model.intercept_[0])
        q = np.clip(np.rint(w / scale), -127, 127).astype(np.int8)
        units = xv @ q.astype(np.float32)
        logits = units * scale + bias
        prob = 1 / (1 + np.exp(-np.clip(logits, -20, 20)))
        # Calibrate the actual INT8 model at a conservative validation budget.
        # Place the boundary between two attainable integer scores. Tiny
        # floating point differences must not flip a decision at the threshold.
        cutoff = np.quantile(units[y[dev] == 0], 0.994, method='higher')
        limit = 1 / (1 + np.exp(-((float(cutoff) - 0.5) * scale + bias)))
        pred = prob >= limit
        recall = pred[y[dev] == 1].mean()
        print(f'alpha={alpha:g} threshold={limit:.5f} recall={recall:.4f} FPR={pred[y[dev]==0].mean():.4f}')
        if limit < 0.999 and pred[y[dev] == 0].mean() < 0.0065 and recall > best:
            best = recall
            payload = struct.pack('<4sIfff', b'MSRG', DIM, scale, bias, limit) + q.tobytes()
    if best < 0:
        raise ValueError('No non-saturated threshold within validation budget')
    args.out.write_bytes(payload)


if __name__ == '__main__':
    main()
