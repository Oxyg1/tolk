"""Benchmark cross-space fixer: shifted spaces left/right, accidental split inside a word,
clean multi-word sentence FPR, and real user screenshot examples."""
import random, re, sys, time
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))
from ru_engine_native import NativeRussianEngine

WORD_RE = re.compile(r'^[а-яё]+$')
ru = NativeRussianEngine(BASE / 'engine', BASE / 'user_words.txt')
ru.set_options(eyo=False, grammar=True, multi_word=True)

print('=== 1. REAL SCREENSHOT & TYPING EXAMPLES ===')
real_cases = [
    ('он не знае тгде ', 'он не знает где '),
    ('приве ткак дела ', 'привет как дела '),
    ('он знаетг де я ', 'он знает где я '),
    ('я дум аю это норм ', 'я думаю это норм '),
    ('се годня будет ', 'сегодня будет '),
    ('не зна ю что ', 'не знаю что '),
    ('я хо рошо живу ', 'я хорошо живу '),
    ('вса мом деле ', 'в самом деле '),
    ('он сказа лчто ', 'он сказал что '),
    ('мы по шли домой ', 'мы пошли домой '),
    ('она знаетч то я тут ', 'она знает что я тут '),
    ('какд ела бро ', 'как дела бро '),
    ('лого интро и порно ', 'лого интро и порно '),
]
r_ok = 0
for src, exp in real_cases:
    ru.reset()
    for ch in src:
        ru.on_char(ch)
    ok = (ru.line == exp)
    r_ok += int(ok)
    print(f'  {src!r:<24} -> {ru.line!r:<24} {"OK" if ok else "FAIL (exp " + repr(exp) + ")"}')
print(f'Real examples: {r_ok}/{len(real_cases)}')

lines = (BASE / 'train/data/ru_corpus_v3_yo.txt').read_text(encoding='utf-8').splitlines()[-28000:]
rng = random.Random(202615)
sh = [l.replace('ё', 'е') for l in lines]
rng.shuffle(sh)

shift_l, shift_r, acc_split, clean_sents = [], [], [], []
for line in sh:
    toks = [t for t in line.split() if WORD_RE.match(t)]
    if len(toks) < 4:
        continue
    if len(clean_sents) < 400:
        clean_sents.append(' '.join(toks[:7]) + ' ')
    for i in range(1, len(toks) - 1):
        w1, w2 = toks[i], toks[i + 1]
        if w1 not in ru.valid or w2 not in ru.valid:
            continue
        ctx = ' '.join(toks[:i]) + ' '
        if len(shift_l) < 200 and len(w1) >= 4 and len(w2) >= 2:
            a, b = w1[:-1], w1[-1] + w2
            if a not in ru.valid or b not in ru.valid:
                shift_l.append((ctx, f'{a} {b} ', f'{w1} {w2} '))
        elif len(shift_r) < 200 and len(w1) >= 2 and len(w2) >= 4:
            a, b = w1 + w2[0], w2[1:]
            if a not in ru.valid or b not in ru.valid:
                shift_r.append((ctx, f'{a} {b} ', f'{w1} {w2} '))
        elif len(acc_split) < 200 and len(w1) >= 6:
            k = rng.randrange(2, len(w1) - 1)
            a, b = w1[:k], w1[k:]
            if a not in ru.valid or b not in ru.valid:
                acc_split.append((ctx, f'{a} {b} ', f'{w1} '))
    if len(shift_l) >= 200 and len(shift_r) >= 200 and len(acc_split) >= 200 and len(clean_sents) >= 400:
        break

def eval_bucket(name, cases):
    ok, wrong, miss, samples = 0, 0, 0, []
    t0 = time.perf_counter()
    for ctx, inp, exp in cases:
        ru.reset()
        for ch in ctx + inp:
            ru.on_char(ch)
        got = ru.line[len(ctx):]
        if got == exp:
            ok += 1
        elif got == inp:
            miss += 1
            if len(samples) < 5: samples.append(('MISS', inp.strip(), exp.strip()))
        else:
            wrong += 1
            if len(samples) < 5: samples.append(('BAD', inp.strip(), got.strip(), exp.strip()))
    ms = (time.perf_counter() - t0) * 1000 / max(len(cases), 1)
    prec = 100 * ok / max(ok + wrong, 1)
    print(f'{name:<16}: recall={100*ok/len(cases):5.1f}% prec={prec:5.1f}% ({ok}/{len(cases)}, bad={wrong}, miss={miss}) | {ms:.1f}ms/case')
    for s in samples: print('  ', s)

print('\n=== 2. 600 HELD-OUT SPACE-ERROR BENCHMARK ===')
eval_bucket('shift_left', shift_l)
eval_bucket('shift_right', shift_r)
eval_bucket('acc_split', acc_split)

# 3. Clean multi-word sentence FPR (check cross-space false edits across ~2,400 adjacent word pairs!)
clean_pairs = 0
space_fps = []
for s in clean_sents:
    toks = s.strip().split()
    clean_pairs += max(0, len(toks) - 1)
    ru.reset()
    for ch in s:
        r = ru.on_char(ch)
        fx = r.get('fix')
        if fx and ' ' in fx['oldWord']:
            space_fps.append((fx['oldWord'], fx['newWord'], s.strip()[:55]))
print(f'\n=== 3. CLEAN MULTI-WORD SPACE FPR: {len(space_fps)}/{clean_pairs} ({100*len(space_fps)/max(clean_pairs,1):.3f}%) ===')
for x in space_fps[:10]: print('  FP:', x)
