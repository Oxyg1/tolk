"""Right-context evaluation. Unseen by the pair model, NOT held out for RuPhrase."""
import argparse
from itertools import islice
from pathlib import Path
import re
import sys

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))
from ru_engine_native import NativeRussianEngine

# Positive examples are actually dotted in the source. Bare е is ambiguous
# in casual writing, so use only a clearly plural subset as negative controls.
PLURAL = set("""мы вы они дети люди страны друзья ребята родители сотрудники ученики
пользователи люди участники подписчики девочки мальчики девушки парни мужчины женщины
животные машины дороги вопросы ответы деньги варианты планы слова файлы данные
книги игроки зрители родственники новости правила документы возможности идеи
песни фильмы остальные эти мои наши ваши свои твои такие разные готовы рады правы
должны могут будут были хотят любят знают делают говорят думают считают видят
смотрят понимают знают пришли ушли согласны живы играют ждут работают пишут читают
слышали видели говорят пошли забыли поняли живут находят приходят приезжают""".split())


def cases():
    with (BASE / 'train/data/ru_corpus_v3_yo.txt').open(encoding='utf8') as corpus:
        for line in islice(corpus, 800000, 920000):
            for m in re.finditer(r'\b(вс[её]) ([а-яё]+)\b', line):
                if m[1] == 'всё' or m[2] in PLURAL:
                    yield line[:m.start()].replace('ё', 'е'), m[2].replace('ё', 'е'), m[1] == 'всё'


def evaluate(ru):
    ru.set_options(eyo=True)
    total = [0, 0]
    hits = [0, 0]
    for prefix, right, label in cases():
        ru.reset()
        ru.line = (prefix + 'все')[-128:]
        ru.on_char(' ')
        for ch in right:
            ru.on_char(ch)
        ru.on_char(' ')
        parts = ru.line.split()
        total[label] += 1
        hits[label] += len(parts) >= 2 and parts[-2] == 'всё'
    print(f'всё: {hits[1]}/{total[1]} ({hits[1]/total[1]:.2%}), '
          f'plural все FP: {hits[0]}/{total[0]} ({hits[0]/total[0]:.2%})')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--engine', type=Path, default=BASE / 'engine')
    args = parser.parse_args()
    evaluate(NativeRussianEngine(args.engine.resolve()))

