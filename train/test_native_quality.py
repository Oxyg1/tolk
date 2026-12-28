"""Regression tests for the shipped Windows wrapper; no keyboard hook or profile."""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import sys
import unittest

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / 'src'))
from ru_engine_native import NativeRussianEngine, NativeEnglishEngine


class NativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ru = NativeRussianEngine(Path(os.getenv('TOLK_TEST_ENGINE', BASE / 'engine')))
        cls.en = NativeEnglishEngine(cls.ru)

    @classmethod
    def tearDownClass(cls):
        cls.ru.close()

    def setUp(self):
        self.ru.reset()
        self.ru.set_options(eyo=True)

    def type_line(self, text):
        self.ru.reset()
        for ch in text + ' ':
            before = self.ru.line
            fix = self.ru.on_char(ch)['fix']
            if fix:
                self.assertTrue(before.endswith(fix['oldWord']))
                self.assertEqual(self.ru.line, before[:-len(fix['oldWord'])] + fix['newWord'] + ' ')
        return self.ru.line.rstrip()

    def test_pair(self):
        for text, expected in [('все еще', 'всё ещё'), ('Все  идет', 'Всё  идёт'),
                               ('ВСЕ ХОРОШО', 'ВСЁ ХОРОШО'), ('Одень  куртку', 'Надень  куртку'),
                               ('Все люди', 'Все люди'), ('мы все хорошо знаем', 'мы все хорошо знаем'),
                               ('пришли все', 'пришли все'), ('Все', 'Все'),
                               ('Првиет', 'Привет')]:
            with self.subTest(text=text):
                self.assertEqual(self.type_line(text), expected)

    def test_options(self):
        self.ru.set_options(eyo=False, grammar=False)
        self.assertEqual(self.type_line('Все еще'), 'Все еще')
        self.assertEqual(self.type_line('Одень куртку'), 'Одень куртку')

    def test_guard(self):
        self.ru.line = 'мой пин 4921'
        self.assertEqual(self.ru.on_enter()['holdReason'], 'secret')
        self.assertTrue(self.ru.on_enter()['sendAnyway'])
        self.assertFalse(self.ru.line)
        self.assertFalse(self.ru.on_enter()['swallow'])

    def test_dictionary(self):
        self.ru.learn_word('првиет')
        try:
            self.assertEqual(self.type_line('првиет'), 'првиет')
        finally:
            self.ru.remove_user_word('првиет')

    def test_shared_cache(self):
        # score_word and on_pause use the same Rust engine, including scratch buffers.
        prompts = ['на самом ', 'на самом де', 'на самом дел', 'на сам', 'на самом деле ',
                   'сегодня я ', 'сегодня я пр', 'на самом ', 'я ' * 60, 'доброе ']
        def predict(prompt):
            self.ru.line = prompt
            r = self.ru.on_pause()
            return r.get('suggestion'), r.get('conf'), r.get('next')
        expected = [predict(p) for p in prompts]
        with ThreadPoolExecutor(max_workers=2) as pool:
            other = pool.submit(lambda: [self.ru.score_word('привет') for _ in range(50)])
            for _ in range(3):
                self.assertEqual([predict(p) for p in prompts], expected)
            self.assertEqual(len(set(other.result())), 1)
        self.en.line = 'see you tomor'
        self.assertEqual(self.en.on_pause()['suggestion'], 'row')

    def test_short_3_and_false_positive_guards(self):
        # 3-letter high-frequency Russian typos must fix while keeping acronyms/expressives untouched.
        for bad, expected in [('тчо', 'что'), ('еае', 'как'), ('нме', 'мне'), ('дял', 'для'),
                              ('атк', 'так'), ('жти', 'эти'), ('эот', 'это'), ('овт', 'вот'),
                              ('тту', 'тут'), ('лоъ', 'лох'), ('ввообщето', 'вообще-то'),
                              ('полюбому', 'по-любому')]:
            with self.subTest(bad=bad):
                self.assertEqual(self.type_line(bad), expected)
        for keep in ['тгк', 'гта', 'нфт', 'пнг', 'вдс', 'крч', 'вау', 'ааа', 'соо',
                     'референсы', 'верифов', 'вишлист']:
            with self.subTest(keep=keep):
                self.assertEqual(self.type_line(keep), keep)


if __name__ == '__main__':
    unittest.main()

