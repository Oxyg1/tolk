"""Exact error autopsy of the 1,000 typos in mega_bench_v5."""
import random, re, sys
from collections import Counter
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

from ru_engine_native import NativeRussianEngine
from train.fuzz_bench import make_adj_sub, make_extra, make_missing, make_transposition, make_two_edit

WORD_RE = re.compile(r'^[а-яё]+$')
SEED = 202605

ru = NativeRussianEngine(BASE / 'engine', BASE / 'user_words.txt')
ru.set_options(eyo=False, grammar=True, multi_word=True)

yo_lines = (BASE / 'train' / 'data' / 'ru_corpus_v3_yo.txt').read_text(encoding='utf-8').splitlines()[-28000:]
rng = random.Random(SEED)
gens = {'transposition': make_transposition, 'adj_sub': make_adj_sub, 'missing': make_missing, 'extra_fat': make_extra, 'two_edit': make_two_edit}
buckets = {k: [] for k in gens}
shuffled = [l.replace('ё', 'е') for l in yo_lines]
rng.shuffle(shuffled)

for line in shuffled:
    toks = line.split()
    if len(toks) < 3:
        continue
    for idx, w in enumerate(toks):
        if not WORD_RE.match(w):
            continue
        ctx = (' '.join(toks[:idx]) + ' ') if idx > 0 else ''
        if len(w) >= 5 and w in ru.valid:
            for bname, fn in gens.items():
                if len(buckets[bname]) >= 200:
                    continue
                t = fn(w, rng)
                if t and t != w and t not in ru.valid and len(t) >= 4:
                    buckets[bname].append((ctx, t, w))
                    break
    if all(len(v) >= 200 for v in buckets.values()):
        break

tot_ok = tot_bad = tot_miss = 0
for bname, cases in buckets.items():
    ok = bad = miss = 0
    bad_samples, miss_samples = [], []
    freq_zero_miss = freq_zero_bad = 0
    for ctx, typo, exp in cases:
        ru.reset()
        for ch in ctx + typo:
            ru.on_char(ch)
        fx = ru.on_char(' ').get('fix')
        fr_exp = ru.freq.get(exp, 0)
        if not fx:
            miss += 1
            if fr_exp == 0: freq_zero_miss += 1
            if len(miss_samples) < 12: miss_samples.append((typo, exp, fr_exp, ctx[-24:]))
        elif fx['newWord'] == exp:
            ok += 1
        else:
            bad += 1
            if fr_exp == 0: freq_zero_bad += 1
            if len(bad_samples) < 12: bad_samples.append((typo, fx['newWord'], exp, fr_exp, ru.freq.get(fx['newWord'], 0), ctx[-24:]))
    tot_ok += ok; tot_bad += bad; tot_miss += miss
    print(f'\n=== {bname}: ok={ok}/200 ({ok/2:.1f}%) | bad={bad} (exp_not_in_50k={freq_zero_bad}) | miss={miss} (exp_not_in_50k={freq_zero_miss}) ===')
    if bad_samples:
        print('  WRONG FIXES (typo -> got | exp [f_exp, f_got] | ctx):')
        for s in bad_samples: print('   ', s)
    if miss_samples:
        print('  MISSED/SKIP (typo | exp [f_exp] | ctx):')
        for s in miss_samples: print('   ', s)

print(f'\nTOTAL: ok={tot_ok}/1000 ({tot_ok/10:.1f}%) | bad={tot_bad} | miss={tot_miss}')
