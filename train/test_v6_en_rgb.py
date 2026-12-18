"""Verify v6 100% Native RU+EN Engine (EnCore v1 + RuCore v2 + RuPhrase v2 + OpenRGB)."""
import sys
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

from rgb_engine import OpenRGBController
from ru_engine_native import NativeEnglishEngine, NativeRussianEngine

t0 = time.perf_counter()
ru = NativeRussianEngine(BASE / 'engine', BASE / 'user_words.txt')
en = NativeEnglishEngine(ru)
print(f'Init RU+EN native DLL: {(time.perf_counter()-t0)*1000:.1f} ms | EnCore ready={ru.en_lm.ready} ({ru.en_lm.size_kb:.1f} KB)')

print('\n=== EN AUTOCOMPLETE (100% OUR EnCore v1) ===')
for prompt in ['see you tomor', 'good morn', 'thank you very mu', 'machine learn', 'i dont underst', 'this is amaz']:
    en.reset()
    for ch in prompt:
        en.on_char(ch)
    r = en.on_pause()
    print(f'  {prompt:<20} -> [{r.get("suggestion", ""):<12}] conf={r.get("conf", 0):2d}%  {r.get("ms", 0):.2f}ms  next={r.get("next", [])}')

print('\n=== EN TYPO FIXER (QWERTY physics + EnCore v1) ===')
en_typos = [
    ('i saw ', 'teh', 'the'),
    ('see you ', 'tomorow', 'tomorrow'),
    ('i will ', 'recieve', 'receive'),
    ('my new ', 'keybaord', 'keyboard'),
    ('she is ', 'defintely', 'definitely'),
    ('hello my ', 'freind', 'friend'),
    ('i love ', 'pyhton', 'python'),
    ('very ', 'importnat', 'important'),
    ('this is ', 'becuase', 'because'),
    ('it works ', 'perfetly', 'perfectly'),
]
ok = 0
for ctx, typo, exp in en_typos:
    en.reset()
    for ch in ctx + typo:
        en.on_char(ch)
    fx = en.on_char(' ').get('fix')
    got = fx['newWord'] if fx else None
    ok += int(got == exp)
    print(f'  {ctx + typo:<24} -> {str(got):<12} (exp {exp})  {en.last_infer_ms:.2f}ms')
print(f'EN typos: {ok}/{len(en_typos)}')

print('\n=== EN GUARD ===')
en.reset(); en.line = 'my pin is 4921'
print('  secret hold:', en.on_enter())

print('\n=== RGB CONTROLLER ===')
rgb = OpenRGBController()
rgb.set_next_predictions([('а', 62), ('о', 21), ('е', 11)], lang='ru', offering_tab=True)
rgb.pulse_guard(1.5)
snap = rgb.snapshot()
print('  RGB snapshot:', snap['status'], '| active keys:', snap['colors'])
rgb.stop()
