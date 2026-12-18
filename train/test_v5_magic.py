"""Verification suite for v5 AI Magic features:
2-3 word phrase autocomplete, neural context ё-fikator ('всё' vs 'все'),
Russian grammar ('одеть/надеть', 'компания/кампания', hyphens), and full-line layout conversion."""
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

from layout_switcher import LayoutSwitcher
from ru_engine_native import NativeRussianEngine


def main() -> None:
    ru = NativeRussianEngine(BASE / 'engine', BASE / 'user_words.txt')
    ru.set_options(eyo=True, grammar=True, multi_word=True)
    ls = LayoutSwitcher(ru, BASE / 'engine' / 'en_50k.txt')

    print('=== 1. MULTI-WORD PHRASE AUTOCOMPLETE (RuPhrase v2 24K) ===')
    for p in ['доброе ', 'добрый ', 'спокойной ', 'с днем ', 'на самом ', 'в любом ', 'как у ', 'я не ', 'все будет ', 'большое ', 'по моему ']:
        ru.reset()
        for ch in p:
            ru.on_char(ch)
        r = ru.on_pause()
        print(f'  {p:<16} -> [{r.get("suggestion", ""):<18}] conf={r.get("conf", 0):2d}%  {r.get("ms", 0):.2f}ms')

    print('\n=== 2. NEURAL CONTEXT ё-FIKATOR (safe + всё vs все) ===')
    yo_cases = [
        ('ну ', 'еще', 'ещё'),
        ('он ', 'идет', 'идёт'),
        ('мой ', 'ребенок', 'ребёнок'),
        ('все ', 'четко', 'чётко'),
        ('у меня ', 'все', 'всё'),
        ('ну это ', 'все', 'всё'),
        ('пришли ', 'все', None),
        ('там ', 'все', None),
    ]
    for ctx, w, exp in yo_cases:
        ru.reset()
        for ch in ctx + w:
            ru.on_char(ch)
        r = ru.on_char(' ')
        got = r['fix']['newWord'] if r.get('fix') else None
        print(f'  {(ctx + w):<22} -> {str(got):<12} (exp: {exp})  {ru.last_infer_ms:.2f}ms')

    print('\n=== 3. GRAMMAR CONFUSABLES & HYPHENS ===')
    gr_cases = [
        ('надо одеть ', 'куртку', 'надеть куртку'),
        ('он одел ', 'наушники', 'надел наушники'),
        ('надо одеть ', 'ребенка', 'ребёнка'),
        ('избирательная ', 'компания', 'кампания'),
        ('хорошая ', 'компания', None),
        ('ну ', 'чтото', 'что-то'),
        ('это ', 'помоему', 'по-моему'),
        ('он ', 'всетаки', 'всё-таки'),
        ('надо ', 'придти', 'прийти'),
        ('я ', 'нехочу', 'не хочу'),
        ('он ', 'небыл', 'не был'),
    ]
    for ctx, w, exp in gr_cases:
        ru.reset()
        for ch in ctx + w:
            ru.on_char(ch)
        r = ru.on_char(' ')
        got = r['fix']['newWord'] if r.get('fix') else None
        print(f'  {(ctx + w):<26} -> {str(got):<16} (exp: {exp})')

    print('\n=== 4. FULL-LINE LAYOUT CONVERTER (Ctrl+Shift+L) ===')
    for sample in ['ghbdtn? rfr ltkf& https://github.com/test', 'руддщ цщкдв!']:
        conv, lang = ls.convert_selection(sample)
        print(f'  {sample!r} -> {conv!r} ({lang})')


if __name__ == '__main__':
    main()
