"""Regression test for EVERY annoying error caught in real 3-hour usage debug.log!"""
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

from layout_switcher import LayoutSwitcher
from ru_engine_native import NativeEnglishEngine, NativeRussianEngine

ru = NativeRussianEngine(BASE / 'engine', BASE / 'user_words.txt')
ru.set_options(eyo=True, grammar=True, multi_word=True)
en = NativeEnglishEngine(ru)
ls = LayoutSwitcher(ru, BASE / 'engine' / 'en_50k.txt')

# 1. Real words that MUST NOT be destroyed anymore
must_keep = ['инфу', 'вконтакте', 'спамить', 'батл', 'сантой', 'пролудил', 'лудик', 'елочный', 'маркетов', 'худи']
print('=== 1. PROTECTED REAL WORDS (must be None / only ё) ===')
ok1 = 0
for w in must_keep:
    ru.reset()
    for ch in 'скинь ' + w:
        ru.on_char(ch)
    fx = ru.on_char(' ').get('fix')
    got = fx['newWord'] if fx else None
    passed = (got is None) or (got.replace('ё', 'е') == w.replace('ё', 'е'))
    ok1 += int(passed)
    print(f'  {w:<12} -> {str(got):<12} {"OK" if passed else "FAIL"}')

# 2. Real typos / layout cases from debug.log that MUST fix cleanly now
print('\n=== 2. REAL-LOG BUGS FIXED ===')
checks = [
    ('елочны -> елочный (NOT слоны!)', 'красивый ', 'елочны', 'елочный'),
    ('тстановится -> становится (NOT остановиться!)', 'он ', 'тстановится', 'становится'),
    ('прикринь -> прикинь', 'ну ', 'прикринь', 'прикинь'),
    ('бьегали -> бегали', 'мы ', 'бьегали', 'бегали'),
    ('занмаемся -> занимаемся', 'мы ', 'занмаемся', 'занимаемся'),
    ('макисмалньо -> максимально', 'это ', 'макисмалньо', 'максимально'),
    ('двусторониий -> двусторонний', 'это ', 'двусторониий', 'двусторонний'),
    ('будетеще -> будет еще', 'там ', 'будетеще', 'будет еще'),
    ('заспасение -> за спасение', 'спасибо ', 'заспасение', 'за спасение'),
]
ok2 = 0
for desc, ctx, w, exp in checks:
    ru.reset()
    for ch in ctx + w:
        ru.on_char(ch)
    fx = ru.on_char(' ').get('fix')
    got = fx['newWord'] if fx else None
    passed = bool((got == exp) or (got and got.replace('ё', 'е') == exp.replace('ё', 'е')))
    ok2 += int(passed)
    print(f'  {desc:<48} -> {str(got):<16} {"OK" if passed else "FAIL"}')

# 3. Priority RU->EN ('пшерги' -> 'github', NOT 'перми'!)
sw = ls.check_ru_to_en_priority('пшерги')
print(f'\n=== 3. PRIORITY RU->EN ===\n  пшерги -> {sw}')

# 4. EN garbage solo guard ('afrn' MUST NOT become 'arn'!)
en.reset()
for ch in 'afrn':
    en.on_char(ch)
efx = en.on_char(' ').get('fix')
print(f'\n=== 4. EN ANTI-GARBAGE ===\n  afrn -> {efx} (must be None!)')

print(f'\nSUMMARY: keep={ok1}/{len(must_keep)} | fixes={ok2}/{len(checks)} | github_ok={bool(sw and sw["newWord"]=="github")} | afrn_safe={efx is None}')
