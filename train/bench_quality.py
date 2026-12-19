"""Reproducible, offline evaluation on the 7k lines between v3 train and validation."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import re
import sys
import time
from itertools import islice

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))
from ru_engine_native import NativeRussianEngine
from train.fuzz_bench import (make_adj_sub, make_extra, make_missing,
                              make_transposition, make_two_edit)

DATA = BASE / 'train' / 'data'
GENS = [make_transposition, make_adj_sub, make_missing, make_extra, make_two_edit]


def samples(ru):
    rng = random.Random(731906)
    with (DATA / 'ru_corpus_v3_yo.txt').open(encoding='utf-8') as f:
        lines = list(islice(f, 1415000, 1422000))
    assert len(lines) == 7000
    rng.shuffle(lines)
    groups = {g.__name__: [] for g in GENS}
    groups.update(merged=[], clean=[])
    valid = re.compile('[а-я]+').fullmatch
    for line in lines:
        words = line.replace('ё', 'е').split()
        for i, w in enumerate(words):
            if not valid(w):
                continue
            ctx = (' '.join(words[:i]) + ' ') if i else ''
            if len(w) >= 4 and len(groups['clean']) < 10000:
                groups['clean'].append((ctx, w, w))
            if i + 1 < len(words) and len(groups['merged']) < 800:
                b = words[i+1]
                if (valid(b) and 5 <= len(w+b) <= 14 and w+b not in ru.valid
                        and (len(w) >= 2 or w in 'всукояиа')):
                    groups['merged'].append((ctx, w+b, w+' '+b))
            if len(w) < 5 or w not in ru.valid:
                continue
            gen = rng.choice(GENS)
            bucket = groups[gen.__name__]
            if len(bucket) < 600:
                typo = gen(w, rng)
                if typo and len(typo) >= 4 and typo not in ru.valid:
                    bucket.append((ctx, typo, w))
    assert all(len(groups[g.__name__]) == 600 for g in GENS)
    return groups


def spelling(ru):
    ru.set_options(eyo=False, grammar=True, multi_word=True)
    groups = samples(ru)
    print('Sample SHA256', hashlib.sha256(json.dumps(groups).encode()).hexdigest())
    all_results = []
    for name, rows in groups.items():
        results = []
        for ctx, typed, target in rows:
            ru.reset()
            ru.line = (ctx + typed)[-128:]
            t0 = time.perf_counter()
            fix = ru.on_char(' ')['fix']
            ms = (time.perf_counter() - t0) * 1000
            results.append((fix['newWord'] if fix else None, target, ms))
        if name == 'clean':
            print('Unchanged corpus words, edits:', sum(bool(x) for x,_,_ in results), '/', len(rows))
        else:
            report(name, results)
            if name != 'merged':
                all_results.extend(results)
    report('All typos', all_results)


def report(name, results):
    n = len(results)
    correct = sum(x == y for x,y,_ in results)
    attempts = sum(bool(x) for x,_,_ in results)
    p95 = sorted(ms for _,_,ms in results)[int(n * 0.95)]
    print(f'{name}: n={n} correct={correct} wrong={attempts-correct} skipped={n-attempts} '
          f'recall={correct/n:.2%} precision={correct/max(attempts,1):.2%} p95={p95:.2f}ms')


def guard(ru):
    # Evaluate the model alone, independent of the separate secret-detection rules.
    with (DATA / 'ru_guard_test.jsonl').open(encoding='utf-8') as f:
        rows = [json.loads(line) for line in f]
    for size in (128, None):
        tp = fp = pos = neg = 0
        for row in rows:
            s = row['text'][-size:] if size else row['text']
            score = ru._dll.ms_guard_score(ru._ptr, s.encode())
            if int(row['label']):
                pos += 1
                tp += score >= ru.guard_threshold
            else:
                neg += 1
                fp += score >= ru.guard_threshold
        print(f'Guard {size or "full"}: TP={tp}/{pos} recall={tp/pos:.2%} '
              f'precision={tp/max(1,tp+fp):.2%} FP={fp}/{neg} FPR={fp/neg:.3%}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--engine', type=Path, default=BASE / 'engine')
    parser.add_argument('--suite', choices=['guard', 'spelling', 'all'], default='all')
    args = parser.parse_args()
    engine = NativeRussianEngine(args.engine.resolve())
    if args.suite != 'spelling':
        guard(engine)
    if args.suite != 'guard':
        spelling(engine)

