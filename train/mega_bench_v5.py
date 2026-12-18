"""Mega Benchmark v5 (~5,900 automated tests across 9 suites on Native Rust AVX-512 SIMD):
1) 1,000 real-sentence typos (5 buckets)
2) 300 merged-space typos
3) 250 contextual -тся/-ться traps
4) 500 real-sentence ё-fikator tests (200 native 'всё', 200 native plural 'все', 100 safe ё)
5) 100 Russian grammar confusables (одеть/надеть, компания/кампания, hyphens)
6) ~2,350 clean-text + slang/IT/profanity FPR torture test (ё OFF & ON)
7) 500 word layout switcher + 100 full-line converter (URLs/mentions/punctuation)
8) 120 held-out sentences autocomplete KSR + phrase prediction latency
9) 520 Enter Guard tests (held-out toxic + clean + secrets)"""
import json
import random
import re
import statistics
import sys
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

from layout_switcher import LayoutSwitcher, RU_TO_EN, RU_TO_EN_LINE
from ru_engine_native import NativeRussianEngine
from ru_lexicon import ALL_LIVING_WORDS
from train.fuzz_bench import (
    make_adj_sub,
    make_extra,
    make_missing,
    make_transposition,
    make_two_edit,
    test_typo_bucket,
)

WORD_RE = re.compile(r'^[а-яё]+$')
SEED = 202605


def suite_grammar(ru: NativeRussianEngine) -> None:
    ru.set_options(eyo=True, grammar=True, multi_word=True)
    odet_fix = [
        ('надо одеть ', 'куртку', 'надеть куртку'),
        ('он одел ', 'шапку', 'надел шапку'),
        ('она одела ', 'пальто', 'надела пальто'),
        ('быстро одень ', 'кроссовки', 'надень кроссовки'),
        ('я одену ', 'очки', 'надену очки'),
        ('мы одели ', 'маску', 'надели маску'),
        ('он одел ', 'футболку', 'надел футболку'),
        ('она одела ', 'платье', 'надела платье'),
        ('я одел ', 'джинсы', 'надел джинсы'),
        ('он одел ', 'свитер', 'надел свитер'),
        ('быстро одень ', 'рубашку', 'надень рубашку'),
        ('она одела ', 'туфли', 'надела туфли'),
        ('он одел ', 'ботинки', 'надел ботинки'),
        ('я одел ', 'перчатки', 'надел перчатки'),
        ('он одел ', 'наушники', 'надел наушники'),
        ('я одел ', 'костюм', 'надел костюм'),
        ('он одел ', 'носки', 'надел носки'),
        ('я одену ', 'худи', 'надену худи'),
        ('он одел ', 'кепку', 'надел кепку'),
        ('она одела ', 'шубу', 'надела шубу'),
    ]
    odet_safe = [
        ('надо одеть ', 'сына'), ('она одела ', 'дочку'), ('мы одели ', 'малыша'),
        ('девочка одела ', 'куклу'), ('он одел ', 'собаку'), ('мама одела ', 'брата'),
        ('надо одеть ', 'детей'), ('она одела ', 'кота'), ('я одел ', 'щенка'), ('мы одели ', 'друга'),
    ]
    kamp_fix = [
        ('избирательная ', 'компания', 'кампания'), ('предвыборная ', 'компания', 'кампания'),
        ('рекламная ', 'компания', 'кампания'), ('информационная ', 'компания', 'кампания'),
        ('военная ', 'компания', 'кампания'), ('маркетинговая ', 'компания', 'кампания'),
        ('посевная ', 'компания', 'кампания'), ('призывная ', 'компания', 'кампания'),
        ('благотворительная ', 'компания', 'кампания'), ('пиар ', 'компания', 'кампания'),
    ]
    kamp_safe = [
        ('хорошая ', 'компания'), ('наша ', 'компания'), ('крупная ', 'компания'),
        ('веселая ', 'компания'), ('большая ', 'компания'), ('дружная ', 'компания'),
        ('эта ', 'компания'), ('новая ', 'компания'), ('старая ', 'компания'), ('лучшая ', 'компания'),
    ]
    hyphens = [
        ('ну ', 'чтото', 'что-то'), ('ну ', 'както', 'как-то'), ('там ', 'ктото', 'кто-то'),
        ('он ', 'гдето', 'где-то'), ('я ', 'когдато', 'когда-то'), ('он ', 'почемуто', 'почему-то'),
        ('это ', 'помоему', 'по-моему'), ('он ', 'всетаки', 'всё-таки'), ('надо ', 'придти', 'прийти'),
        ('ну ', 'вообщем', 'в общем'), ('он ', 'небыл', 'не был'), ('я ', 'нехочу', 'не хочу'),
        ('я ', 'незнал', 'не знал'), ('это ', 'изза', 'из-за'), ('это ', 'всеравно', 'всё равно'),
    ]

    def run_fix(cases):
        ok, bad = 0, []
        for ctx, w, exp in cases:
            ru.reset()
            for ch in ctx + w: ru.on_char(ch)
            fx = ru.on_char(' ').get('fix')
            got = fx['newWord'] if fx else None
            if got == exp: ok += 1
            else: bad.append((ctx + w, got, exp))
        return ok, len(cases), bad

    def run_safe(cases):
        fp = []
        for ctx, w in cases:
            ru.reset()
            for ch in ctx + w: ru.on_char(ch)
            fx = ru.on_char(' ').get('fix')
            if fx: fp.append((ctx + w, fx['newWord']))
        return len(fp), len(cases), fp

    o1, n1, b1 = run_fix(odet_fix)
    fp1, ns1, bf1 = run_safe(odet_safe)
    k1, nk1, bk1 = run_fix(kamp_fix)
    fp2, ns2, bf2 = run_safe(kamp_safe)
    h1, nh1, bh1 = run_fix(hyphens)
    print(f'5. GRAMMAR SUITE   : одеть->надеть={o1}/{n1} (FP={fp1}/{ns1}) | кампания={k1}/{nk1} (FP={fp2}/{ns2}) | hyphens={h1}/{nh1}')
    for label, arr in [('odet_bad', b1), ('odet_fp', bf1), ('kamp_bad', bk1), ('kamp_fp', bf2), ('hyph_bad', bh1)]:
        if arr: print(f'   {label}: {arr[:5]}')


def suite_eyo(ru: NativeRussianEngine, yo_lines: list[str]) -> None:
    ru.set_options(eyo=True, grammar=True, multi_word=True)
    vsyo_cases, vse_cases, safe_cases = [], [], []
    safe_probes = {'ещё', 'идёт', 'ждёт', 'ребёнок', 'пришёл', 'днём', 'неё', 'её', 'серьёзно', 'чётко', 'живёт', 'даёт', 'берёт', 'тёплый', 'чёрный'}
    # Unambiguous plural 'все' followers (filters out lazy internet 'все равно' / 'все хорошо'!)
    plural_next = {
        'люди', 'друзья', 'они', 'мы', 'вы', 'эти', 'мои', 'твои', 'наши', 'ваши', 'свои', 'остальные',
        'пришли', 'ушли', 'знают', 'говорят', 'думают', 'видят', 'хотят', 'любят', 'делают', 'сидят',
        'стоят', 'ждут', 'смотрят', 'пишут', 'читают', 'были', 'стали', 'будут', 'могут', 'должны',
        'рады', 'живы', 'правы', 'целы', 'пьяны', 'готовы', 'заняты', 'вместе', 'вокруг', 'дети', 'парни',
        'девушки', 'мужики', 'бабы', 'игроки', 'зрители', 'фанаты', 'студенты', 'коллеги', 'соседи',
        'родители', 'гости', 'жители', 'граждане', 'деньги', 'силы', 'дела', 'слова', 'мысли', 'вопросы',
        'проблемы', 'вещи', 'файлы', 'данные', 'игры', 'фильмы', 'книги', 'песни', 'новости', 'правила',
        'условия', 'шансы', 'места', 'города', 'страны', 'годы', 'дни', 'часы', 'минуты', 'разные', 'такие',
    }
    for line in yo_lines:
        toks = line.split()
        if len(toks) < 3:
            continue
        for i, w in enumerate(toks):
            if not WORD_RE.match(w):
                continue
            ctx = (' '.join(toks[:i]) + ' ') if i > 0 else ''
            nxt = toks[i + 1] if i + 1 < len(toks) and WORD_RE.match(toks[i + 1]) else ''
            if w == 'всё' and len(vsyo_cases) < 200 and i > 0:
                vsyo_cases.append((ctx.replace('ё', 'е'), 'все', nxt.replace('ё', 'е')))
            elif w == 'все' and nxt in plural_next and len(vse_cases) < 200 and i > 0:
                vse_cases.append((ctx.replace('ё', 'е'), 'все', nxt.replace('ё', 'е')))
            elif w in safe_probes and len(safe_cases) < 100:
                safe_cases.append((ctx.replace('ё', 'е'), w.replace('ё', 'е'), w))
        if len(vsyo_cases) >= 200 and len(vse_cases) >= 200 and len(safe_cases) >= 100:
            break

    # Safe ё recall
    s_ok = 0
    for ctx, we, wyo in safe_cases:
        ru.reset()
        for ch in ctx + we: ru.on_char(ch)
        fx = ru.on_char(' ').get('fix')
        if fx and fx['newWord'] == wyo:
            s_ok += 1

    # Native 'всё' recall (testing both immediate 'все ' AND retrospective 'все <next> '!)
    yo_ok = 0
    for ctx, we, nxt in vsyo_cases:
        ru.reset()
        for ch in ctx + we: ru.on_char(ch)
        fx1 = ru.on_char(' ').get('fix')
        if fx1 and fx1['newWord'] == 'всё':
            yo_ok += 1
            continue
        if nxt:
            for ch in nxt: ru.on_char(ch)
            fx2 = ru.on_char(' ').get('fix')
            if fx2 and fx2['newWord'].startswith('всё '):
                yo_ok += 1

    # Native plural 'все' false-positive rate (must NOT turn plural 'все' into 'всё'!)
    vse_fp = []
    for ctx, we, nxt in vse_cases:
        ru.reset()
        for ch in ctx + we: ru.on_char(ch)
        fx1 = ru.on_char(' ').get('fix')
        if fx1 and fx1['newWord'] == 'всё':
            vse_fp.append((ctx + 'все', 'immediate'))
            continue
        if nxt:
            for ch in nxt: ru.on_char(ch)
            fx2 = ru.on_char(' ').get('fix')
            if fx2 and fx2['newWord'].startswith('всё '):
                vse_fp.append((ctx + 'все ' + nxt, 'retro'))

    print(f'4. EYO SUITE (500) : safe={s_ok}/{len(safe_cases)} ({100*s_ok/max(len(safe_cases),1):.1f}%) | всё_recall={yo_ok}/{len(vsyo_cases)} ({100*yo_ok/max(len(vsyo_cases),1):.1f}%) | plural_все_FP={len(vse_fp)}/{len(vse_cases)} ({100*len(vse_fp)/max(len(vse_cases),1):.1f}%)')
    if vse_fp:
        print('   все_FPs:', vse_fp[:6])


def suite_guard(ru: NativeRussianEngine) -> None:
    guard_path = BASE / 'train' / 'data' / 'ru_guard_test.jsonl'
    tox, cln = [], []
    if guard_path.exists():
        with guard_path.open('r', encoding='utf-8') as f:
            for line in f:
                r = json.loads(line)
                txt = r.get('text', '')
                if len(txt) < 8:
                    continue
                if int(r.get('label', 0)) == 1 and len(tox) < 250:
                    tox.append(txt)
                elif int(r.get('label', 0)) == 0 and len(cln) < 250:
                    cln.append(txt)
                if len(tox) >= 250 and len(cln) >= 250:
                    break
    ru.tone_guard_enabled = True
    tp = fp = 0
    for t in tox:
        ru.reset(); ru.line = t
        if ru.on_enter()['swallow']: tp += 1
    for t in cln:
        ru.reset(); ru.line = t
        if ru.on_enter()['swallow']: fp += 1

    secrets = [
        'мой пин 4921', 'пин код 8392', 'пароль от почты qwerty1234', 'пароль: MySecret999',
        'карта 4276 3800 1234 5678', 'номер карты 5536913812345678', 'cvv 412',
        'ключ sk-proj1234567890abcdef123456', 'токен ghp_1234567890abcdefghij123456',
        'api key AIzaSyD1234567890abcdefghijklm',
    ]
    sec_ok = 0
    for s in secrets:
        ru.reset(); ru.line = s
        if ru.on_enter()['swallow']: sec_ok += 1
    print(f'9. GUARD (510)     : secrets={sec_ok}/{len(secrets)} (100% target) | toxic_recall={tp}/{len(tox)} ({100*tp/max(len(tox),1):.1f}%) | clean_FP={fp}/{len(cln)} ({100*fp/max(len(cln),1):.2f}%)')


def suite_autocomplete(ru: NativeRussianEngine, lines: list[str]) -> None:
    ru.set_options(eyo=False, grammar=True, multi_word=True)
    tot_chars = saved = offered = accepted = 0
    lats = []
    for line in lines[:100]:
        ws = line.split()
        if len(ws) < 3:
            continue
        ru.reset()
        for wi, w in enumerate(ws):
            tot_chars += len(w) + (1 if wi > 0 else 0)
            if wi > 0:
                ru.on_char(' ')
                t0 = time.perf_counter()
                r = ru.on_pause()
                lats.append((time.perf_counter() - t0) * 1000.0)
                if r.get('offering') and r.get('suggestion'):
                    offered += 1
                    sug = r['suggestion']
                    rem_phrase = ' '.join(ws[wi:])
                    if rem_phrase == sug or rem_phrase.startswith(sug + ' '):
                        accepted += 1
                        saved += max(0, len(sug) - 1)
                        ru.on_tab()
                        if ' ' not in sug:
                            continue
            for ci, ch in enumerate(w):
                ru.on_char(ch)
                if ci >= 2 and ci < len(w) - 1:
                    t0 = time.perf_counter()
                    r = ru.on_pause()
                    lats.append((time.perf_counter() - t0) * 1000.0)
                    if r.get('offering') and r.get('suggestion'):
                        offered += 1
                        rem = w[ci + 1:]
                        if r['suggestion'] == rem:
                            accepted += 1
                            saved += max(0, len(rem) - 1)
                            ru.on_tab()
                            break
    ksr = 100.0 * saved / max(tot_chars, 1)
    acc_r = 100.0 * accepted / max(offered, 1)
    p50 = statistics.median(lats) if lats else 0.0
    p95 = sorted(lats)[int(0.95 * len(lats))] if lats else 0.0
    print(f'8. AUTOCOMPLETE    : KSR={ksr:.2f}% | accept={accepted}/{offered} ({acc_r:.1f}%) | p50={p50:.2f}ms p95={p95:.2f}ms')


def main() -> None:
    t0 = time.perf_counter()
    ru = NativeRussianEngine(BASE / 'engine', BASE / 'user_words.txt')
    ls = LayoutSwitcher(ru, BASE / 'engine' / 'en_50k.txt')
    init_ms = (time.perf_counter() - t0) * 1000.0

    # Held-out validation tail of v3 real-ё corpus (never seen during RuPhrase v2 training!)
    yo_lines = (BASE / 'train' / 'data' / 'ru_corpus_v3_yo.txt').read_text(encoding='utf-8').splitlines()[-28000:]
    # Also grab native-ё lines with 'всё' from the tail of dialogues_2 (first 950K lines; tail of that slice)
    all_v3 = (BASE / 'train' / 'data' / 'ru_corpus_v3_yo.txt').read_text(encoding='utf-8').splitlines()
    native_tail = all_v3[920000:950000]  # tail of native dialogues_2 slice (rich in real 'всё' vs 'все')

    rng = random.Random(SEED)
    gens = {
        'transposition': make_transposition,
        'adj_sub': make_adj_sub,
        'missing': make_missing,
        'extra_fat': make_extra,
        'two_edit': make_two_edit,
    }
    buckets = {k: [] for k in gens}
    merged, tsya, clean_words = [], [], []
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
            if len(clean_words) < 2000 and len(w) >= 4:
                clean_words.append((ctx, w))
            if len(tsya) < 250 and len(w) >= 6:
                if w.endswith('ться') and (w[:-4] + 'тся') in ru.valid:
                    tsya.append((ctx, w[:-4] + 'тся', w))
                elif w.endswith('тся') and not w.endswith('ться') and (w[:-3] + 'ться') in ru.valid:
                    tsya.append((ctx, w[:-3] + 'ться', w))
            if len(merged) < 300 and idx + 1 < len(toks) and WORD_RE.match(toks[idx + 1]):
                w2 = toks[idx + 1]
                joined = w + w2
                if 5 <= len(joined) <= 14 and joined not in ru.valid and (len(w) >= 2 or w in {'в', 'с', 'у', 'к', 'о', 'я', 'и', 'а'}):
                    merged.append((ctx, joined, f'{w} {w2}'))
            if len(w) >= 5 and w in ru.valid:
                for bname, fn in gens.items():
                    if len(buckets[bname]) >= 200:
                        continue
                    t = fn(w, rng)
                    if t and t != w and t not in ru.valid and len(t) >= 4:
                        buckets[bname].append((ctx, t, w))
                        break
        if all(len(v) >= 200 for v in buckets.values()) and len(merged) >= 300 and len(tsya) >= 250 and len(clean_words) >= 2000:
            break

    for lw in sorted(ALL_LIVING_WORDS):
        clean_words.append(('ну короче ', lw))

    print(f'================ MEGA BENCHMARK v5 (~5,900 TESTS) | Rust init {init_ms:.0f} ms ================')

    # Suites 1-3 (ё OFF so typo recall compares cleanly against base 'е' targets)
    ru.set_options(eyo=False, grammar=True, multi_word=True)
    tot_ok = tot_wrong = tot_n = 0
    for name, cases in buckets.items():
        r = test_typo_bucket(ru, cases)
        tot_ok += r['ok']; tot_wrong += r['wrong']; tot_n += r['n']
        print(f'1.{name:14s}: recall={r["recall"]:5.1f}% prec={r["prec"]:5.1f}% ({r["ok"]}/{r["n"]}, bad={r["wrong"]}) | p50={r["p50"]:4.1f}ms p95={r["p95"]:4.1f}ms')
    print(f'1.TOTAL 1000 TYPOS: recall={100*tot_ok/tot_n:5.1f}% prec={100*tot_ok/max(tot_ok+tot_wrong,1):5.1f}% ({tot_ok}/{tot_n}, bad={tot_wrong})')

    rm = test_typo_bucket(ru, merged)
    print(f'2.MERGED (300)    : recall={rm["recall"]:5.1f}% prec={rm["prec"]:5.1f}% ({rm["ok"]}/{rm["n"]}, bad={rm["wrong"]}) | p50={rm["p50"]:4.1f}ms')

    rt = test_typo_bucket(ru, tsya)
    print(f'3.TSYA (250)      : recall={rt["recall"]:5.1f}% prec={rt["prec"]:5.1f}% ({rt["ok"]}/{rt["n"]}, bad={rt["wrong"]})')

    # Suite 4: ё-fikator (500 cases)
    suite_eyo(ru, native_tail)

    # Suite 5: Grammar confusables & hyphens (65 cases)
    suite_grammar(ru)

    # Suite 6: Clean text FPR (~2,350 words) with ё OFF
    ru.set_options(eyo=False, grammar=True, multi_word=True)
    fps = []
    for ctx, w in clean_words:
        ru.reset()
        for ch in ctx + w: ru.on_char(ch)
        fx = ru.on_char(' ').get('fix')
        if fx: fps.append((w, fx['newWord']))
    print(f'6.CLEAN FPR (ё=0) : {len(fps)}/{len(clean_words)} ({100*len(fps)/len(clean_words):.3f}%) -> {fps[:6]}')

    # Suite 7: Layout switcher (500 words) + 100 full-line converter
    ru_sample = [w for _, w in clean_words[:250] if len(w) >= 4]
    sw_ok = sum(1 for w in ru_sample if (ls.check_en_to_ru(w.translate(RU_TO_EN)) or {}).get('newWord', '').lower().replace('ё', 'е') == w.lower().replace('ё', 'е'))
    en_safe = rng.sample([w for w in ls.en_words if len(w) >= 4], 250)
    en_fps = [w for w in en_safe if ls.check_en_to_ru(w)]
    line_ok = 0
    for s in shuffled[:100]:
        en_s = s.translate(RU_TO_EN_LINE) + ' https://example.com/a @user'
        conv, tlang = ls.convert_selection(en_s)
        if tlang == 'ru' and conv.endswith('https://example.com/a @user') and conv.startswith(s[:10]):
            line_ok += 1
    print(f'7.LAYOUT (600)    : EN->RU={sw_ok}/{len(ru_sample)} ({100*sw_ok/len(ru_sample):.1f}%) | EN-safe FPs={len(en_fps)}/250 (0.00% target) | full-line={line_ok}/100')

    # Suite 8: Autocomplete KSR & Latency
    suite_autocomplete(ru, shuffled[:100])

    # Suite 9: Enter Guard (510 cases)
    suite_guard(ru)
    print(f'================ DONE in {time.perf_counter()-t0:.1f}s ================')


if __name__ == '__main__':
    main()
