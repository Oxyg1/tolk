"""Inspect exact failure samples from Mega Benchmark v5."""
import random
import re
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

from layout_switcher import LayoutSwitcher, RU_TO_EN
from ru_engine_native import NativeRussianEngine
from ru_lexicon import ALL_LIVING_WORDS

WORD_RE = re.compile(r'^[а-яё]+$')
SEED = 202605

ru = NativeRussianEngine(BASE / 'engine', BASE / 'user_words.txt')
ls = LayoutSwitcher(ru, BASE / 'engine' / 'en_50k.txt')

clothes = {
    'куртку', 'шапку', 'пальто', 'кофту', 'штаны', 'кроссовки', 'очки', 'маску',
    'футболку', 'джинсы', 'свитер', 'платье', 'рубашку', 'туфли', 'ботинки',
    'перчатки', 'наушники', 'костюм', 'пиджак', 'носки', 'шорты', 'кепку',
    'шубу', 'кеды', 'толстовку', 'худи', 'ремень', 'галстук', 'кольцо', 'часы', 'одежду',
}
missing_wear = sorted(w for w in clothes if w not in ru.valid)
print('MISSING WEARABLES IN ru.valid:', missing_wear)

all_v3 = (BASE / 'train' / 'data' / 'ru_corpus_v3_yo.txt').read_text(encoding='utf-8').splitlines()
yo_lines = all_v3[-28000:]
native_tail = all_v3[920000:950000]

rng = random.Random(SEED)
shuffled = [l.replace('ё', 'е') for l in yo_lines]
rng.shuffle(shuffled)

# 2. Clean FPR with full context
clean_words = []
for line in shuffled:
    toks = line.split()
    if len(toks) < 3:
        continue
    for idx, w in enumerate(toks):
        if not WORD_RE.match(w):
            continue
        ctx = (' '.join(toks[:idx]) + ' ') if idx > 0 else ''
        if len(clean_words) < 2000 and len(w) >= 4:
            clean_words.append((ctx, w, line))
    if len(clean_words) >= 2000:
        break
for lw in sorted(ALL_LIVING_WORDS):
    clean_words.append(('ну короче ', lw, 'ну короче ' + lw))

ru.set_options(eyo=False, grammar=True, multi_word=True)
print('\n--- CLEAN FPR DETAILS ---')
for ctx, w, line in clean_words:
    ru.reset()
    for ch in ctx + w:
        ru.on_char(ch)
    fx = ru.on_char(' ').get('fix')
    if fx:
        print(f'  {w} -> {fx["newWord"]}  | line: {line[:100]}')

# 3. Full-line layout failures
print('\n--- FULL-LINE LAYOUT FAILURES ---')
for s in shuffled[:100]:
    en_s = s.translate(RU_TO_EN) + ' https://example.com/a @user'
    conv, tlang = ls.convert_selection(en_s)
    if not (tlang == 'ru' and conv.endswith('https://example.com/a @user') and conv.startswith(s[:10])):
        print(f'  tlang={tlang} | orig={s[:50]!r} | conv={conv[:50]!r}')

# 4. EN->RU misses
print('\n--- EN->RU MISSES ---')
for _, w, _ in clean_words[:250]:
    if len(w) < 4:
        continue
    res = ls.check_en_to_ru(w.translate(RU_TO_EN))
    if (res or {}).get('newWord', '').lower().replace('ё', 'е') != w.lower().replace('ё', 'е'):
        print(f'  w={w} en={w.translate(RU_TO_EN)} -> {res}')

# 5. All 'все' FPs in native_tail (inspect real plural vs lazy 'все')
ru.set_options(eyo=True, grammar=True, multi_word=True)
vse_cases = []
for line in native_tail:
    toks = line.split()
    if len(toks) < 3:
        continue
    for i, w in enumerate(toks):
        if w == 'все' and i > 0 and len(vse_cases) < 200:
            ctx = ' '.join(toks[:i]) + ' '
            nxt = toks[i + 1] if i + 1 < len(toks) and WORD_RE.match(toks[i + 1]) else ''
            vse_cases.append((ctx.replace('ё', 'е'), nxt.replace('ё', 'е'), line))
    if len(vse_cases) >= 200:
        break

print('\n--- VSE -> VSYO FLIPS (out of 200) ---')
cnt = 0
for ctx, nxt, line in vse_cases:
    ru.reset()
    for ch in ctx + 'все':
        ru.on_char(ch)
    fx1 = ru.on_char(' ').get('fix')
    if fx1 and fx1['newWord'] == 'всё':
        cnt += 1
        print(f'  [IMM #{cnt}] {line[:110]}')
        continue
    if nxt:
        for ch in nxt:
            ru.on_char(ch)
        fx2 = ru.on_char(' ').get('fix')
        if fx2 and fx2['newWord'].startswith('всё '):
            cnt += 1
            print(f'  [RET #{cnt}] ({nxt}) {line[:105]}')
