"""Benchmark Stage 2 retrospective right-context re-scoring on held-out sentences."""
import random
import re
import sys
import time
from itertools import islice
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))
from ru_engine_native import NativeRussianEngine
from train.bench_quality import DATA, GENS


def main():
    ru = NativeRussianEngine(BASE / 'engine')
    ru.set_options(eyo=False, grammar=True, multi_word=True)

    print('=== 1. TARGETED RIGHT-CONTEXT CASES ===')
    targeted = [
        ('бороба за ', 'борьба за '),
        ('бороба у ', 'борода у '),
        ('кажддгй женщины ', 'каждой женщины '),
        ('кажддгй день ', 'каждый день '),
        ('очень красвие глаза ', 'очень красивые глаза '),
        ('очень красвие платье ', 'очень красивое платье '),
        ('малеьки мальчик ', 'маленький мальчик '),
        ('малеьки девочки ', 'маленькие девочки '),
        ('он тстановится сильнее ', 'он становится сильнее '),
    ]
    tok_ok = 0
    for seq, exp in targeted:
        ru.reset()
        for c in seq:
            ru.on_char(c)
        ok = ru.line == exp
        tok_ok += int(ok)
        print(f'  {seq!r:<26} -> {ru.line!r:<26} {"OK" if ok else "DIFF (exp " + repr(exp) + ")"}')
    print(f'Targeted: {tok_ok}/{len(targeted)}\n')

    rng = random.Random(731906)
    with (DATA / 'ru_corpus_v3_yo.txt').open(encoding='utf-8') as f:
        lines = list(islice(f, 1415000, 1422000))
    rng.shuffle(lines)
    valid = re.compile('[а-я]+').fullmatch
    cases = []
    for line in lines:
        words = line.replace('ё', 'е').split()
        for i in range(len(words) - 1):
            w, nxt = words[i], words[i + 1]
            if len(w) < 5 or not valid(w) or not valid(nxt) or w not in ru.valid or nxt not in ru.valid:
                continue
            gen = rng.choice(GENS)
            typo = gen(w, rng)
            if typo and len(typo) >= 4 and typo not in ru.valid:
                ctx = (' '.join(words[:i]) + ' ') if i else ''
                cases.append((ctx, typo, w, nxt))
                if len(cases) >= 2000:
                    break
        if len(cases) >= 2000:
            break

    ok1 = bad1 = miss1 = 0
    ok2 = bad2 = miss2 = 0
    helped = hurt = 0
    t0 = time.perf_counter()
    for ctx, typo, target, nxt in cases:
        ru.reset()
        ru.line = (ctx + typo)[-128:]
        fx1 = ru.on_char(' ')['fix']
        w1_after1 = fx1['newWord'] if fx1 else None
        if w1_after1 == target:
            ok1 += 1
        elif w1_after1 is None:
            miss1 += 1
        else:
            bad1 += 1
        for c in nxt:
            ru.on_char(c)
        fx2 = ru.on_char(' ')['fix']
        got_w1 = w1_after1
        if fx2 and ' ' in fx2['oldWord'] and ' ' in fx2['newWord']:
            got_w1 = fx2['newWord'].split(' ', 1)[0]
        if got_w1 == target:
            ok2 += 1
            if w1_after1 != target:
                helped += 1
        elif got_w1 is None:
            miss2 += 1
        else:
            bad2 += 1
            if w1_after1 == target:
                hurt += 1
    ms = (time.perf_counter() - t0) * 1000 / len(cases)
    p1 = 100 * ok1 / max(ok1 + bad1, 1)
    p2 = 100 * ok2 / max(ok2 + bad2, 1)
    print(f'=== 2. 2000 HELD-OUT SENTENCES WITH REAL NEXT WORD ({ms:.2f} ms/pair) ===')
    print(f'  Word-1 only : ok={ok1} bad={bad1} miss={miss1} recall={100*ok1/len(cases):.2f}% prec={p1:.2f}%')
    print(f'  +Right-Ctx  : ok={ok2} bad={bad2} miss={miss2} recall={100*ok2/len(cases):.2f}% prec={p2:.2f}%')
    print(f'  Net impact  : helped=+{helped}, hurt=-{hurt}, net=+{helped-hurt}')


if __name__ == '__main__':
    main()
