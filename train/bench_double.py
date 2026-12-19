"""Stress cases omitted by the original two-edit generator. No user dictionary."""
import argparse
import hashlib
from itertools import islice
import json
from pathlib import Path
import random
import re
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from train.bench_quality import BASE, DATA, NativeRussianEngine, report
from ru_engine import ADJ_KEYS


def samples(engine, confirm=False):
    rng = random.Random(349801 if confirm else 88331)
    groups = {k: [] for k in ('omit+omit', 'sub+omit', 'sub+sub', 'swap+sub')}
    with (DATA / 'ru_corpus_v3_yo.txt').open(encoding='utf-8') as f:
        if confirm:
            # Alternate seed and a different slice, away from the head
            # used for mega_bench_v5 typo cases.
            lines = list(islice(f, 1422000, 1450000))
            random.Random(202605).shuffle(lines)
            lines = lines[-7000:]
        else:
            lines = list(islice(f, 1415000, 1422000))
    rng.shuffle(lines)
    seen = set()
    for line in lines:
        words = line.replace('ё', 'е').split()
        for i, word in enumerate(words):
            if word in seen or not re.fullmatch('[а-я]{8,}', word) or word not in engine.valid:
                continue
            active = [g for g in groups if len(groups[g]) < 400]
            if not active:
                return groups
            group = rng.choice(active)
            a, b = sorted(rng.sample(range(len(word)), 2))
            if b - a < 2:
                continue
            chars = list(word)
            for op, pos in reversed(list(zip(group.split('+'), (a,b)))):
                if op == 'sub':
                    chars[pos] = rng.choice([c for c in ADJ_KEYS[chars[pos]] if c != 'ё'])
                elif op == 'omit':
                    chars[pos] = ''
                elif chars[pos] != chars[pos+1]:
                    chars[pos], chars[pos+1] = chars[pos+1], chars[pos]
                else:
                    break
            else:
                typed = ''.join(chars)
                if typed not in engine.valid:
                    prefix = ' '.join(words[:i]) + ' ' if i else ''
                    groups[group].append((prefix, typed, word))
                    seen.add(word)
    raise RuntimeError('Insufficient unique words')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--engine', type=Path, default=BASE / 'engine')
    parser.add_argument('--confirm', action='store_true')
    args = parser.parse_args()
    ru = NativeRussianEngine(args.engine.resolve())
    ru.set_options(eyo=False)
    groups = samples(ru, args.confirm)
    print('Sample SHA256', hashlib.sha256(json.dumps(groups).encode()).hexdigest())
    total = []
    for group, rows in groups.items():
        results = []
        for prefix, typed, word in rows:
            ru.reset()
            ru.line = (prefix + typed)[-128:]
            t0 = time.perf_counter()
            fix = ru.on_char(' ')['fix']
            results.append((fix['newWord'] if fix else None, word, (time.perf_counter()-t0)*1000))
        report(group, results)
        total.extend(results)
    report('All double', total)

