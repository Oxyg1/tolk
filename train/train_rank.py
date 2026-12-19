"""Fit a conditional logit over sets of competing candidates from the Rust engine."""
import json
import os
from pathlib import Path
import random
import re
import subprocess
import sys
import tempfile

import numpy as np
from scipy.optimize import minimize

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))
from train.bench_quality import DATA, GENS, NativeRussianEngine

RUST = BASE / 'native' / 'rust_core'


def examples(count=24000):
    rng = random.Random(93811)
    engine = NativeRussianEngine(BASE / 'engine')
    valid = re.compile('[а-я]+').fullmatch
    with (DATA / 'ru_corpus_v3_yo.txt').open(encoding='utf-8') as f:
        for index, line in enumerate(f):
            if index >= 800000:
                raise RuntimeError('Insufficient training examples')
            if rng.randrange(5):
                continue
            words = line.replace('ё', 'е').split()
            for i, w in enumerate(words):
                if not valid(w) or w not in engine.valid:
                    continue
                op = rng.randrange(6)
                if len(w) >= 8 and rng.random() < 0.08:
                    # Non-adjacent double omissions on long words so ranker calibrates
                    # omit+omit vs shorter 1-edit decoys honestly.
                    a, b = sorted(rng.sample(range(len(w)), 2))
                    typed = (w[:a] + w[a+1:b] + w[b+1:]) if b - a >= 2 else None
                elif len(w) >= 7 and rng.random() < 0.30:
                    # Independent key errors, including omissions, swaps and
                    # adjacent substitutions in either order, possibly overlapping.
                    first = rng.choice(GENS[:3])(w, rng)
                    typed = rng.choice(GENS[:3])(first, rng) if first else None
                elif op == 5:
                    if i+1 == len(words) or not valid(words[i+1]):
                        continue
                    w += ' ' + words[i+1]
                    typed = w.replace(' ', '')
                elif len(w) >= 4:
                    typed = GENS[op](w, rng)
                    # Include off-key mistakes, omissions, and rare stray extra letters.
                    r_extra = rng.random()
                    if r_extra < 0.10:
                        j = rng.randrange(len(w))
                        typed = w[:j] + rng.choice(['', chr(rng.randrange(1072,1104))]) + w[j+1:]
                    elif r_extra < 0.13 and len(w) >= 6:
                        j = rng.randrange(len(w) + 1)
                        typed = w[:j] + chr(rng.randrange(1072, 1104)) + w[j:]
                else:
                    continue
                if typed and 4 <= len(typed) <= 16 and typed not in engine.valid:
                    ctx = ' '.join(words[:i]) + ' ' if i else ''
                    yield f'{ctx[-100:]}\t{typed}\t{w}\n'
                    count -= 1
                    if not count:
                        return
                    break


def collect(folder):
    data = folder / 'examples.tsv'
    data.write_text(''.join(examples()), encoding='utf8')
    cmd = ['cargo', 'test', '--release', '--lib', 'rank::rank_data', '--', '--ignored', '--nocapture']
    with (folder / 'scores').open('wb') as out:
        subprocess.run(cmd, cwd=RUST, env=dict(os.environ, TOLK_RANK_DATA=str(data)), stdout=out, check=True)
    target = ''
    rows = {}
    with (folder / 'scores').open(encoding='utf8') as f:
        for line in f:
            if '\t' not in line:
                continue
            key, value = line.rstrip().split('\t')
            if key == '@target':
                if target in rows and len(rows) > 1:
                    yield [rows.pop(target), *rows.values()]
                target, rows = value, {}
            else:
                rows[key] = json.loads(value)
    if target in rows and len(rows) > 1:
        yield [rows.pop(target), *rows.values()]


def fit(groups):
    starts = np.cumsum([0] + [len(g) for g in groups[:-1]])
    x = np.vstack(groups)
    index = np.repeat(np.arange(len(groups)), [len(g) for g in groups])

    def loss(w):
        logits = x @ w
        logits -= np.maximum.reduceat(logits, starts)[index]
        exp = np.exp(logits)
        sums = np.add.reduceat(exp, starts)
        grad = exp / sums[index]
        grad[starts] -= 1
        return (np.log(sums).sum() - logits[starts].sum() + 4 * (w @ w), x.T @ grad + 8*w)

    result = minimize(loss, np.zeros(x.shape[1]), method='L-BFGS-B', jac=True)
    if not result.success:
        raise RuntimeError(result.message)
    return result.x.round(6).tolist()


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as tmp:
        groups = list(collect(Path(tmp)))
    weights = fit(groups)
    print('Ambiguous sets:', len(groups), weights)
    (RUST / 'src' / 'rank_weights.in').write_text(json.dumps(weights) + '\n', encoding='utf8')

