"""Positive-unlabelled model for всё vs все. Use only the first 800k dialogues."""
from collections import Counter
from itertools import islice
from pathlib import Path
import re

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit
from sklearn.feature_extraction import DictVectorizer

BASE = Path(__file__).resolve().parents[1]
PAIR = re.compile(r'\b(вс[её]) +([а-яё]+)')


def examples():
    with (BASE / 'train/data/ru_corpus_v3_yo.txt').open(encoding='utf8') as corpus:
        for line in islice(corpus, 800000):
            if 'все ' not in line and 'всё ' not in line:
                continue
            for match in PAIR.finditer(line):
                left = line[:match.start()].split()
                prev = left[-1].replace('ё', 'е') if left else ''
                if not re.fullmatch('[а-я]+', prev):
                    prev = ''
                w = match[2].replace('ё', 'е')
                feat = ['bias', 'l'+prev, 'r'+w]
                if len(prev) >= 3:
                    feat.append('p'+prev[-2:])
                feat.extend('s'+w[-k:] for k in range(1, min(5, len(w))))
                yield feat, int(match[1] == 'всё')


def main():
    rows, labels = zip(*examples())
    counts = Counter(k for row in rows for k in row)
    vec = DictVectorizer()
    x = vec.fit_transform({f: 1 for f in row if counts[f] >= 6} for row in rows)
    y = np.array(labels)
    # Many writers omit dots even for singular всё. Estimate annotation
    # propensity from idioms which require the singular reading.
    anchors = np.array([bool({'rравно', 'rвремя', 'rостальное', 'rеще'}.intersection(r)) for r in rows])
    propensity = y[anchors].mean()

    def loss(w):
        p = expit(x @ w)
        q = propensity * p
        nll = -np.sum(y * np.log(q) + (1-y) * np.log1p(-q))
        grad = x.T @ ((q - y) * (1-p) / (1-q))
        return nll + 0.35*(w @ w), grad + 0.7*w

    res = minimize(loss, np.zeros(x.shape[1]), method='L-BFGS-B', jac=True, options={'maxiter': 500})
    if not res.success:
        raise RuntimeError(res.message)
    weights = zip(vec.get_feature_names_out(), res.x)
    lines = [f'{f}\t{w:.4f}\n' for f, w in weights if abs(w) >= 0.01]
    print('pairs', len(y), 'propensity', propensity, 'weights', len(lines))
    (BASE / 'native/rust_core/src/vsyo.tsv').write_bytes(''.join(lines).encode())


if __name__ == '__main__':
    main()

