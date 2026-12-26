"""Evaluate Tolk Pro (RuPhrase v4 BPE) on right-context, space-shift, -тся/-ться, eyo & autocomplete."""
import random
import re
import statistics
import sys
import time
from itertools import islice
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ru_engine_native import NativeRussianEngine
from train.bench_quality import DATA, GENS


def main():
    ru = NativeRussianEngine(ROOT / 'engine', ROOT / 'user_words.txt')
    assert ru.set_pro_mode(True), 'Pro mode failed'
    ru.set_options(eyo=False, grammar=True, multi_word=True)

    # 1. Right-context 2,000 held-out sentences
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
            typo = rng.choice(GENS)(w, rng)
            if typo and len(typo) >= 4 and typo not in ru.valid:
                ctx = (' '.join(words[:i]) + ' ') if i else ''
                cases.append((ctx, typo, w, nxt))
                if len(cases) >= 2000:
                    break
        if len(cases) >= 2000:
            break

    ok1 = bad1 = miss1 = ok2 = bad2 = miss2 = helped = hurt = 0
    t0 = time.perf_counter()
    for ctx, typo, target, nxt in cases:
        ru.reset()
        ru.line = (ctx + typo)[-128:]
        fx1 = ru.on_char(' ')['fix']
        w1 = fx1['newWord'] if fx1 else None
        if w1 == target: ok1 += 1
        elif w1 is None: miss1 += 1
        else: bad1 += 1
        for c in nxt: ru.on_char(c)
        fx2 = ru.on_char(' ')['fix']
        w2 = fx2['newWord'].split(' ', 1)[0] if (fx2 and ' ' in fx2['oldWord'] and ' ' in fx2['newWord']) else w1
        if w2 == target:
            ok2 += 1
            if w1 != target: helped += 1
        elif w2 is None: miss2 += 1
        else:
            bad2 += 1
            if w1 == target: hurt += 1
    ms = (time.perf_counter() - t0) * 1000 / len(cases)
    print(f'PRO RIGHT-CTX 2000 ({ms:.1f}ms/pair):')
    print(f'  Word-1 only: ok={ok1} bad={bad1} miss={miss1} recall={100*ok1/2000:.2f}% prec={100*ok1/max(ok1+bad1,1):.2f}%')
    print(f'  +Right-Ctx : ok={ok2} bad={bad2} miss={miss2} recall={100*ok2/2000:.2f}% prec={100*ok2/max(ok2+bad2,1):.2f}% (helped=+{helped}, hurt=-{hurt})')

    # 2. Autocomplete KSR + latency on 100 held-out lines (same slice as mega_bench_v5)
    va_lines = (DATA / 'ru_corpus_v3_yo.txt').read_text(encoding='utf-8').splitlines()[-28000:]
    rng2 = random.Random(202605)
    sample_ac = [l for l in va_lines if 25 <= len(l) <= 90]
    rng2.shuffle(sample_ac)
    ru.set_options(eyo=False, grammar=True, multi_word=True)
    saved = total_ch = offers = accepts = 0
    lat = []
    for sent in sample_ac[:100]:
        ru.reset()
        i = 0
        total_ch += len(sent)
        while i < len(sent):
            ru.on_char(sent[i])
            i += 1
            if i >= 4 and (sent[i - 1] == ' ' or (i >= 3 and sent[i - 1].isalpha() and (i == len(sent) or not sent[i].isalpha() or i % 3 == 0))):
                t1 = time.perf_counter()
                r = ru.on_pause()
                lat.append((time.perf_counter() - t1) * 1000)
                if r.get('offering') and r.get('suggestion'):
                    offers += 1
                    sug = r['suggestion']
                    if sent[i:].startswith(sug):
                        ru.on_tab()
                        accepts += 1
                        saved += len(sug) - 1
                        i += len(sug)
    lat.sort()
    p50 = lat[len(lat) // 2] if lat else 0.0
    p95 = lat[int(len(lat) * 0.95)] if lat else 0.0
    print(f'PRO AUTOCOMPLETE (100 sents): KSR={100*saved/max(total_ch,1):.2f}% | accept={accepts}/{offers} ({100*accepts/max(offers,1):.1f}%) | p50={p50:.2f}ms p95={p95:.2f}ms')


if __name__ == '__main__':
    main()
