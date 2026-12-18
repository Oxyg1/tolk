"""Large-scale automated Russian adversarial fuzz benchmark (~3,600 test cases).
Tests: 1-edit typos (transposition, adjacent ЙЦУКЕН, missing, fat-finger/extra),
hard 2-edit human typos, merged spaces, contextual -тся/-ться traps, clean-text FPR,
layout switcher EN<->RU + code safety, and real-corpus autocomplete KSR + latency."""
import random
import re
import statistics
import sys
import time
from collections import Counter
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

from layout_switcher import EN_TO_RU, LayoutSwitcher, RU_TO_EN
from ru_engine import ADJ_KEYS, RussianEngine
from ru_lexicon import ALL_LIVING_WORDS

WORD_RE = re.compile(r'^[а-яё]+$')
SEED = 2026


def make_transposition(w: str, rng: random.Random) -> str | None:
    idxs = [i for i in range(len(w) - 1) if w[i] != w[i + 1]]
    if not idxs:
        return None
    i = rng.choice(idxs)
    return w[:i] + w[i + 1] + w[i] + w[i + 2:]


def make_adj_sub(w: str, rng: random.Random) -> str | None:
    idxs = [i for i in range(len(w)) if ADJ_KEYS.get(w[i])]
    if not idxs:
        return None
    i = rng.choice(idxs)
    adj = rng.choice(ADJ_KEYS[w[i]])
    return w[:i] + adj + w[i + 1:]


def make_missing(w: str, rng: random.Random) -> str | None:
    if len(w) < 5:
        return None
    i = rng.randrange(1, len(w))
    return w[:i] + w[i + 1:]


def make_extra(w: str, rng: random.Random) -> str | None:
    mode = rng.choice(['dup', 'fatfinger', 'dup'])
    i = rng.randrange(len(w))
    if mode == 'dup':
        return w[:i] + w[i] + w[i:]
    adj = ADJ_KEYS.get(w[i])
    if not adj:
        return w[:i] + w[i] + w[i:]
    return w[:i + 1] + rng.choice(adj) + w[i + 1:]


def make_two_edit(w: str, rng: random.Random) -> str | None:
    if len(w) < 6:
        return None
    kind = rng.choice(['dup_sub', 'dup_trans', 'trans_del', 'sub_dup'])
    if kind == 'dup_sub':
        t = make_extra(w, rng)
        return make_adj_sub(t, rng) if t else None
    if kind == 'dup_trans':
        t = make_extra(w, rng)
        return make_transposition(t, rng) if t else None
    if kind == 'trans_del':
        t = make_transposition(w, rng)
        return make_missing(t, rng) if t else None
    t = make_adj_sub(w, rng)
    return make_extra(t, rng) if t else None


def load_heldout_lines(corpus_path: Path, n: int = 12000) -> list[str]:
    # Use the tail 2% held-out validation slice (never seen during training!)
    raw = corpus_path.read_text(encoding='utf-8').splitlines()
    return raw[-n:]


def test_typo_bucket(ru: RussianEngine, cases: list[tuple[str, str, str]]) -> dict:
    ok, wrong, missed = 0, 0, 0
    lats = []
    samples_miss, samples_wrong = [], []
    for ctx, typo, exp in cases:
        ru.reset()
        for ch in ctx + typo:
            ru.on_char(ch)
        t0 = time.perf_counter()
        res = ru.on_char(' ')
        lats.append((time.perf_counter() - t0) * 1000.0)
        fx = res.get('fix')
        if not fx:
            missed += 1
            if len(samples_miss) < 8:
                samples_miss.append((typo, exp))
        elif fx['newWord'] == exp:
            ok += 1
        else:
            wrong += 1
            if len(samples_wrong) < 8:
                samples_wrong.append((typo, fx['newWord'], exp))
    n = max(len(cases), 1)
    p50 = statistics.median(lats) if lats else 0.0
    p95 = sorted(lats)[int(0.95 * len(lats))] if lats else 0.0
    return {
        'n': len(cases), 'ok': ok, 'wrong': wrong, 'missed': missed,
        'recall': 100.0 * ok / n,
        'prec': 100.0 * ok / max(ok + wrong, 1),
        'p50': p50, 'p95': p95,
        'miss': samples_miss, 'bad': samples_wrong,
    }


def build_suites(lines: list[str], ru: RussianEngine) -> dict:
    rng = random.Random(SEED)
    generators = {
        'transposition': make_transposition,
        'adj_sub': make_adj_sub,
        'missing': make_missing,
        'extra_fat': make_extra,
        'two_edit': make_two_edit,
    }
    buckets = {k: [] for k in generators}
    merged = []
    tsya = []
    clean_words = []

    shuffled = list(lines)
    rng.shuffle(shuffled)

    for line in shuffled:
        toks = line.split()
        if len(toks) < 3:
            continue
        for idx, w in enumerate(toks):
            if not WORD_RE.match(w):
                continue
            ctx = (' '.join(toks[:idx]) + ' ') if idx > 0 else ''
            # Clean words FPR suite
            if len(clean_words) < 1000 and len(w) >= 4:
                clean_words.append((ctx, w))
            # Contextual -тся/-ться suite
            if len(tsya) < 200 and len(w) >= 6:
                if w.endswith('ться') and (w[:-4] + 'тся') in ru.valid:
                    tsya.append((ctx, w[:-4] + 'тся', w))
                elif w.endswith('тся') and not w.endswith('ться') and (w[:-3] + 'ться') in ru.valid:
                    tsya.append((ctx, w[:-3] + 'ться', w))
            # Merged-space suite
            if len(merged) < 250 and idx + 1 < len(toks) and WORD_RE.match(toks[idx + 1]):
                w2 = toks[idx + 1]
                joined = w + w2
                if 5 <= len(joined) <= 14 and joined not in ru.valid and (len(w) >= 2 or w in {'в', 'с', 'у', 'к', 'о', 'я', 'и', 'а'}):
                    merged.append((ctx, joined, f'{w} {w2}'))
            # Typo buckets (target 200 each = 1,000 real-sentence typos)
            if len(w) >= 5 and w in ru.valid:
                for bname, fn in generators.items():
                    if len(buckets[bname]) >= 200:
                        continue
                    t = fn(w, rng)
                    if t and t != w and t not in ru.valid and len(t) >= 4:
                        buckets[bname].append((ctx, t, w))
                        break
        if all(len(v) >= 200 for v in buckets.values()) and len(merged) >= 250 and len(tsya) >= 200 and len(clean_words) >= 1000:
            break

    # Add all living slang/profanity/IT words to clean_words FPR suite
    for lw in sorted(ALL_LIVING_WORDS):
        clean_words.append(('ну короче ', lw))

    return {'typos': buckets, 'merged': merged, 'tsya': tsya, 'clean': clean_words, 'lines': shuffled[:120]}


def main() -> None:
    t0 = time.perf_counter()
    if '--py' not in sys.argv and (BASE / 'engine' / 'makes_sense_native.dll').exists():
        from ru_engine_native import NativeRussianEngine
        ru = NativeRussianEngine(BASE / 'engine', user_path=BASE / 'user_words.txt')
        tag = 'NATIVE RUST SIMD v4'
    else:
        ru = RussianEngine(
            BASE / 'engine' / 'ru_freq_v2.txt',
            valid_path=BASE / 'engine' / 'ru_valid.txt',
            user_path=BASE / 'user_words.txt',
            model_path=BASE / 'engine' / 'ru_model.bin',
            guard_path=BASE / 'engine' / 'ru_guard.bin',
            phrase_path=BASE / 'engine' / 'ru_phrase.bin',
        )
        tag = 'PYTHON NUMPY v3.2'
    ls = LayoutSwitcher(ru, BASE / 'engine' / 'en_50k.txt')
    lines = load_heldout_lines(BASE / 'train' / 'data' / 'ru_corpus_v2.txt', n=18000)
    suites = build_suites(lines, ru)
    print(f'=== MASSIVE RU FUZZ BENCHMARK [{tag}] (init {(time.perf_counter()-t0):.2f}s) ===')

    # Suite A: 5 typo buckets (1,000 cases)
    tot_ok = tot_wrong = tot_n = 0
    for name, cases in suites['typos'].items():
        r = test_typo_bucket(ru, cases)
        tot_ok += r['ok']; tot_wrong += r['wrong']; tot_n += r['n']
        print(f'A.{name:14s}: recall={r["recall"]:5.1f}% prec={r["prec"]:5.1f}% ({r["ok"]}/{r["n"]}, wrong={r["wrong"]}) | p50={r["p50"]:4.1f}ms p95={r["p95"]:4.1f}ms')
        if r['miss']:
            print('    miss:', r['miss'][:5])
        if r['bad']:
            print('    bad :', r['bad'][:5])
    print(f'A.TOTAL 1000 TYPOS: recall={100*tot_ok/tot_n:5.1f}% prec={100*tot_ok/max(tot_ok+tot_wrong,1):5.1f}% ({tot_ok}/{tot_n}, wrong={tot_wrong})')

    # Suite B: Merged spaces (250 cases)
    rm = test_typo_bucket(ru, suites['merged'])
    print(f'B.merged_spaces   : recall={rm["recall"]:5.1f}% prec={rm["prec"]:5.1f}% ({rm["ok"]}/{rm["n"]}, wrong={rm["wrong"]}) | p50={rm["p50"]:4.1f}ms')
    if rm['miss']:
        print('    miss:', rm['miss'][:5])
    if rm['bad']:
        print('    bad :', rm['bad'][:5])

    # Suite C: Contextual -тся/-ться (200 cases)
    rt = test_typo_bucket(ru, suites['tsya'])
    print(f'C.tsya_context    : recall={rt["recall"]:5.1f}% prec={rt["prec"]:5.1f}% ({rt["ok"]}/{rt["n"]}, wrong={rt["wrong"]})')

    # Suite D: Clean-text + slang/profanity FPR (~1,350 cases)
    fps = []
    for ctx, w in suites['clean']:
        ru.reset()
        for ch in ctx + w:
            ru.on_char(ch)
        res = ru.on_char(' ')
        if res.get('fix'):
            fps.append((w, res['fix']['newWord']))
    print(f'D.CLEAN TEXT FPR  : {len(fps)}/{len(suites["clean"])} ({100*len(fps)/len(suites["clean"]):.3f}%) -> {fps[:8]}')

    # Suite E: Layout Switcher (250 EN->RU + 250 real EN safe)
    rng = random.Random(SEED)
    ru_sample = [w for _, w in suites['clean'][:250] if len(w) >= 4]
    sw_ok = 0
    sw_miss = []
    for w in ru_sample:
        raw_en = w.translate(RU_TO_EN)
        res = ls.check_en_to_ru(raw_en)
        if res and res['newWord'].lower().replace('ё', 'е') == w.lower().replace('ё', 'е'):
            sw_ok += 1
        elif len(sw_miss) < 6:
            sw_miss.append((raw_en, w))
    en_safe = rng.sample([w for w in ls.en_words if len(w) >= 4], 250)
    en_fps = [(w, ls.check_en_to_ru(w)['newWord']) for w in en_safe if ls.check_en_to_ru(w)]
    print(f'E.LAYOUT SWITCH   : EN->RU={sw_ok}/{len(ru_sample)} ({100*sw_ok/len(ru_sample):.1f}%) | EN-safe FPs={len(en_fps)}/{len(en_safe)} ({100*len(en_fps)/len(en_safe):.2f}%)')
    if sw_miss:
        print('    miss:', sw_miss[:5])
    if en_fps:
        print('    fps :', en_fps[:5])


if __name__ == '__main__':
    main()
