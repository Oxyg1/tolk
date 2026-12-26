"""Run with python -m unittest pro.test_abstentions from the project root."""
import unittest

from pro.bench_abstentions import ROOT, load, predict


CASES = (
    ('что делать когда не ', 'сожешь', 'можешь'),
    ('вместе ', 'боятлся', 'бояться'),
    ('табуретом по тыкве ', 'треснуь', 'треснуть'),
    ('не нормально. а есть причина по которой к людям у вас ', 'возникат', 'возникает'),
    ('одеваю наушники. включаю любимую музыку-и жду, когда ', 'закончтся', 'закончится'),
    ('жар-птицы ', 'успеа', 'успеха'),
    ('', 'удалли', 'удали'),
    ('', 'каодидаат', 'кандидат'),
    ('что вы делаете когда ', 'мтановитсчя', 'становится'),
    ('муж и жена одна сатана. почему они ', 'такми', 'такими'),
    ('ты ', 'наху', 'нахуй'),
    ('когда полюбишь душой, тогда полюбишь телом. у всех по-разному, ', 'реецптв', 'рецептов'),
    ('давайте определимся в том если ', 'утверюденния', 'утверждения'),
)


class ProAbstentions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = load(ROOT / 'engine')

    def test_contextual_corrections(self):
        for prefix, typo, target in CASES:
            with self.subTest(typo=typo):
                self.assertEqual(predict(self.engine, prefix, typo), target)

    def test_valid_words(self):
        for target in ("треснуть", "возникает", "закончится", "удали", "кандидат",
                       "становится", "рецептов", "утверждения", "такими", "успеха"):
            with self.subTest(target=target):
                self.assertIsNone(predict(self.engine, "", target))
        self.assertIsNone(predict(self.engine, "не надо ", "бояться"))
