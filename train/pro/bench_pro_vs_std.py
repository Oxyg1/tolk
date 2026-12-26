"""Head-to-head comparison: Tolk Standard (RuPhrase v3, 15.8 MB) vs Tolk Pro (RuPhrase v4 BPE, 24 MB)."""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ru_engine_native import NativeRussianEngine
from train.bench_double import samples as double_samples
from train.bench_quality import report, samples as quality_samples


def run_mode(pro: bool):
    tag = 'TOLK PRO (BPE v4)' if pro else 'TOLK STANDARD (v3)'
    print(f'\n==================== {tag} ====================', flush=True)
    ru = NativeRussianEngine(ROOT / 'engine')
    ru.set_options(eyo=False, grammar=True, multi_word=True)
    if pro:
        ok = ru.set_pro_mode(True)
        assert ok, 'Failed to load engine/ru_phrase_pro.bin'

    # 1. Hard semantic / <UNK>-inflection probes
    probes = [
        ('сотрудники ', 'ьанков', 'банков'),
        ('полупустые ', 'арны', 'арены'),
        ('секта для ', 'фаанттиков', 'фанатиков'),
        ('пусть до конца жизни ', 'годястя', 'гордятся'),
        ('он сказал ', 'менеджерц', 'менеджеру'),
        ('вопросы по ', 'тлефон', 'телефону'),
        ('косметологи ', 'уирают', 'убирают'),
    ]
    p_ok = 0
    for ctx, typed, exp in probes:
        ru.reset()
        ru.line = (ctx + typed)[-128:]
        fx = ru.on_char(' ')['fix']
        got = fx['newWord'] if fx else None
        hit = (got == exp)
        p_ok += int(hit)
        print(f'  PROBE {ctx[-18:] + typed:<30} -> {str(got):<14} (exp {exp}) {"OK" if hit else "MISS"}')
    print(f'Semantic probes: {p_ok}/{len(probes)}', flush=True)

    # 2. 3,000 standard typos + 800 merged + 10,000 clean
    groups = quality_samples(ru)
    all_typos = []
    for name, rows in groups.items():
        res = []
        for ctx, typed, target in rows:
            ru.reset()
            ru.line = (ctx + typed)[-128:]
            t0 = time.perf_counter()
            fx = ru.on_char(' ')['fix']
            res.append((fx['newWord'] if fx else None, target, (time.perf_counter() - t0) * 1000))
        if name == 'clean':
            print(f'Clean unchanged edits: {sum(bool(x) for x, _, _ in res)} / {len(rows)}')
        else:
            report(name, res)
            if name != 'merged':
                all_typos.extend(res)
    report('All 3000 typos', all_typos)

    # 3. 1,600 hard nonadjacent 2-edit (--confirm)
    dgroups = double_samples(ru, confirm=True)
    all_d = []
    for gname, rows in dgroups.items():
        res = []
        for pref, typed, word in rows:
            ru.reset()
            ru.line = (pref + typed)[-128:]
            t0 = time.perf_counter()
            fx = ru.on_char(' ')['fix']
            res.append((fx['newWord'] if fx else None, word, (time.perf_counter() - t0) * 1000))
        report(f'double:{gname}', res)
        all_d.extend(res)
    report('All 1600 double', all_d)


if __name__ == '__main__':
    run_mode(False)
    run_mode(True)
