"""Compare two Tolk Pro builds on identical inputs without a personal dictionary."""
import argparse
from collections import Counter
from itertools import islice
from pathlib import Path
import random
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from train.bench_quality import DATA, GENS, NativeRussianEngine, samples
from train.bench_double import samples as doubles


def fresh(ru, start=1422000, seed=183710, count=3000):
    # A separate random stream and a disjoint slice of the validation tail.
    with (DATA / 'ru_corpus_v3_yo.txt').open(encoding='utf8') as f:
        lines = list(islice(f, start, start + 7000))
    rng = random.Random(seed)
    rng.shuffle(lines)
    seen = set()
    for line in lines:
        words = line.replace('ё','е').split()
        for i, word in enumerate(words):
            if not re.fullmatch('[а-я]{5,}', word) or word not in ru.valid:
                continue
            typo = rng.choice(GENS)(word, rng)
            if not typo or len(typo) < 4 or typo in ru.valid or typo in seen:
                continue
            seen.add(typo)
            yield (' '.join(words[:i]) + ' ' if i else '', typo, word)
            if len(seen) == count:
                return
    raise ValueError('Not enough examples')


def load(folder):
    ru = NativeRussianEngine(folder.resolve())
    ru.set_options(eyo=False, grammar=True, multi_word=True)
    assert ru.set_pro_mode(True)
    return ru


def predict(ru, ctx, typo):
    ru.reset()
    ru.line = (ctx + typo)[-128:]
    return (ru.on_char(' ')['fix'] or {}).get('newWord')


def compare(old, new, rows):
    counts = Counter()
    for ctx, typo, target in rows:
        a = predict(old, ctx, typo)
        b = predict(new, ctx, typo)
        counts['n'] += 1
        counts['original_ok'] += a == target
        counts['original_skips'] += a is None
        counts['new_ok'] += b == target
        counts['new_skips'] += b is None
        counts['recovered'] += a is None and b == target
        counts['new_wrong'] += a is None and b is not None and b != target
        counts['prior_edits_changed'] += a is not None and a != b
    print(dict(counts), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('old', type=Path)
    parser.add_argument('new', type=Path)
    parser.add_argument('--suite', choices=['standard','fresh','holdout','blind','double'], default='standard')
    args = parser.parse_args()
    old, new = load(args.old), load(args.new)
    if args.suite == 'blind':
        compare(old, new, fresh(old, start=1436000, seed=916270, count=6000))
    elif args.suite == 'holdout':
        compare(old, new, fresh(old, start=1429000, seed=610292))
    elif args.suite == 'fresh':
        compare(old, new, fresh(old))
    else:
        groups = samples(old) if args.suite == 'standard' else doubles(old, confirm=True)
        compare(old, new, (r for k, rows in groups.items() if k not in ('clean','merged') for r in rows))
