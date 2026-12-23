"""Expand engine/ru_valid_hash.bin with missing -ция/-сия plurals, modern Russian
paradigm-inflected IT/AI/gaming/social/brand/slang words, and strictly typo-filtered
high-frequency words from pro/data/ru_pro_train.txt.

Usage:
    python train/expand_valid_modern.py --dry-run   # audit mined words
    python train/expand_valid_modern.py --apply     # rebuild engine/ru_valid_hash.bin
"""
import argparse
import collections
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from ru_lexicon import ALL_LIVING_WORDS

RU_ALPHA = 'абвгдежзийклмнопрстуфхцчшщъыьэюя'
VOWELS = set('аеиоуыэюя')

# Never add grammar-fix targets or notorious misspellings to valid_hash!
TYPO_BLACKLIST = {
    'чтото', 'както', 'ктото', 'гдето', 'когдато', 'почемуто', 'зачемто',
    'кудато', 'откудато', 'какойто', 'какаято', 'какоето', 'какието',
    'помоему', 'потвоему', 'посвоему', 'всетаки', 'изза', 'изпод',
    'придти', 'вообщем', 'небыл', 'небыло', 'небыла', 'небыли',
    'нехочу', 'немог', 'незнал', 'незнала', 'незнаю', 'немогу', 'нехочется',
    'всеравно', 'тоесть', 'вобще', 'вообщето', 'впринципе', 'врятли',
    'наврятли', 'извеняюсь', 'извени', 'симпотичный', 'гавно', 'гавна',
    'кстате', 'пожалуста', 'пажалуйста', 'корочи', 'этож', 'чтож', 'какбы',
    'итд', 'итп', 'тп', 'тд', 'пишеш', 'делаеш', 'знаеш', 'хочеш',
    'можеш', 'будеш', 'видиш', 'думаеш', 'говориш', 'понимаеш', 'смотриш',
    'любиш', 'скажеш', 'помниш', 'найдеш', 'пойдеш', 'делат',
    'тейлитэ', 'што', 'шта', 'вабще', 'вопще', 'щасть', 'щастье',
    'нетути', 'превет', 'првиет', 'спаисбо', 'пасиб', 'пасиба', 'пож',
    'канешно', 'канешн', 'наверн', 'похду', 'чот', 'чота',
    'агенство', 'агенства', 'агенстве', 'агенству', 'агенством',
    'сдесь', 'зделать', 'зделал', 'зделала', 'зделали', 'зделаю', 'зделает',
    'учавствовать', 'учавствовал', 'учавствует', 'будующее', 'следущий',
    'вобщем', 'черезчур', 'девченки', 'девченка', 'девченку',
    'прийдется', 'прийдет', 'прийду', 'прийди', 'прийдти', 'прекрастно',
}

FUNC_PREFIXES = (
    'не', 'ни', 'по', 'на', 'за', 'до', 'от', 'из', 'со', 'во', 'об',
    'что', 'как', 'все', 'это', 'так', 'уже', 'где', 'кто', 'про', 'при',
    'под', 'над', 'без', 'для', 'или', 'то',
)


def fnv64(s: str) -> int:
    h = 0xCBF29CE484222325
    for b in s.encode('utf-8'):
        h ^= b
        h = (h * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF
    return h


def norm(w: str) -> str:
    return w.lower().replace('ё', 'е')


def inflect_masc(stem: str) -> list[str]:
    """Hard masculine noun (промт, стикер, акк, реф, стак, траст, дуров, крафт...)."""
    return [stem + e for e in ('', 'а', 'у', 'ом', 'е', 'ы', 'ов', 'ам', 'ами', 'ах')]


def inflect_masc_velar(stem: str) -> list[str]:
    """Masculine noun ending in г/к/х (акк, баг, скрин, рофл->masc, фейк, лайк, трек, токсик...)."""
    return [stem + e for e in ('', 'а', 'у', 'ом', 'е', 'и', 'ов', 'ам', 'ами', 'ах')]


def inflect_masc_soft(stem: str) -> list[str]:
    """Soft masculine noun ending in -ь (дембель -> stem='дембел')."""
    return [stem + e for e in ('ь', 'я', 'ю', 'ем', 'е', 'и', 'ей', 'ям', 'ями', 'ях')]


def inflect_fem_ka(stem: str) -> list[str]:
    """Feminine -ка noun (гифка -> stem='гиф', премка -> 'прем', рефка -> 'реф', нейронка -> 'нейрон')."""
    out = [stem + e for e in ('ка', 'ки', 'ку', 'ке', 'кой', 'кам', 'ками', 'ках')]
    out.append(stem + ('ок' if stem[-1] not in 'жшчщ' else 'ек'))
    return out


def inflect_fem_a(stem: str) -> list[str]:
    """Feminine -а noun (имба -> 'имб', тима -> 'тим', телега -> 'телег', общага -> 'общаг')."""
    pl = 'и' if stem[-1] in 'гкхжшчщ' else 'ы'
    return [stem + e for e in ('а', pl, 'у', 'е', 'ой', '', 'ам', 'ами', 'ах')]


def inflect_adj(stem: str, soft_velar: bool = False) -> list[str]:
    """Adjective (пиздатый -> 'пиздат', охуенный -> 'охуенн', вайбовый -> 'вайбов', топовый -> 'топов')."""
    ii = 'и' if soft_velar else 'ы'
    return [
        stem + e for e in (
            ii + 'й', 'ая', 'ое', ii + 'е', 'ого', 'ой', 'ому', ii + 'м',
            'ую', ii + 'х', ii + 'ми', 'ом', 'о',
        )
    ]


def inflect_verb_at(stem: str) -> list[str]:
    """Productive -ать verb (лагать -> 'лаг', лутать -> 'лут', свайпать -> 'свайп', чекать -> 'чек')."""
    return [
        stem + e for e in (
            'ать', 'аю', 'аешь', 'ает', 'аем', 'аете', 'ают',
            'ал', 'ала', 'ало', 'али', 'ай', 'айте', 'ая', 'ая',
        )
    ]


def inflect_verb_it(stem: str) -> list[str]:
    """Productive -ить verb (гуглить -> 'гугл', крафтить -> 'крафт', фиксить -> 'фикс', деплоить -> 'депло')."""
    end1 = 'ю' if stem[-1] not in 'жшчщ' else 'у'
    end3p = 'ят' if stem[-1] not in 'жшчщ' else 'ат'
    return [
        stem + e for e in (
            'ить', end1, 'ишь', 'ит', 'им', 'ите', end3p,
            'ил', 'ила', 'ило', 'или', 'и', 'ите',
        )
    ]


def inflect_verb_nut(stem: str) -> list[str]:
    """Productive -нуть verb (ливнуть -> 'лив', свайпнуть -> 'свайп', чекнуть -> 'чек', дропнуть -> 'дроп')."""
    return [
        stem + e for e in (
            'нуть', 'ну', 'нешь', 'нет', 'нем', 'нете', 'нут',
            'нул', 'нула', 'нуло', 'нули', 'ни', 'ните',
        )
    ]


def build_curated_modern() -> set[str]:
    words: set[str] = {norm(w) for w in ALL_LIVING_WORDS}

    # Masculine hard nouns (full 10-form paradigm)
    masc_hard = [
        'промт', 'промпт', 'стикер', 'свайп', 'старс', 'реф', 'траст', 'крафт',
        'дуров', 'дюрекс', 'хорор', 'хоррор', 'загруз', 'гугл', 'ютуб', 'дискорд',
        'стим', 'твич', 'реддит', 'озон', 'яндекс', 'сбер', 'блендер', 'курсор',
        'вайб', 'кринж', 'рофл', 'фикс', 'деплой', 'коммит', 'релиз', 'патч',
        'коммент', 'комент', 'пруф', 'игнор', 'вброс', 'универ', 'хардкор',
        'фотошоп', 'инет', 'срач', 'созвон', 'дедлайн', 'оффер', 'скам', 'скамер',
        'фрод', 'таргет', 'трафик', 'промокод', 'биткоин', 'донат', 'скин',
        'кейс', 'билд', 'тиммейт', 'рандом', 'хайп', 'мем', 'пранк', 'спойлер',
        'кликбейт', 'офтоп', 'оффтоп', 'скрин', 'скриншот', 'смарт', 'айфон',
        'андроид', 'линукс', 'вайфай', 'блютуз', 'кулер', 'косарь', 'лям', 'чел',
        'видос', 'подкаст', 'рилс', 'шортс', 'стрим', 'стример', 'админ', 'модер',
        'инвайт', 'абуз', 'абузер', 'тильт', 'хейт', 'хейтер', 'спам', 'спамер',
        'дроп', 'фарм', 'гринд', 'спавн', 'респавн', 'нерф', 'баф', 'хил', 'дамаг',
        'фриз', 'пинг', 'пресет', 'ассет', 'шейдер', 'рендер', 'парсер', 'бэкенд',
        'бекенд', 'фронтенд', 'опенсорс', 'гитхаб', 'токен', 'инференс', 'файнтюн',
        'бенчмарк', 'сабагент', 'плагин', 'виджет', 'конфиг', 'скрипт', 'датасет',
        'долбоеб', 'еблан', 'уебан', 'пидор', 'пидорас', 'пидар', 'мудак', 'гондон',
        'гандон', 'пиздабол', 'пиздюк', 'хуесос', 'девайс', 'гаджет', 'инстаграмм',
        'телеграм', 'инстаграм', 'ватсап', 'вайбер', 'тикток', 'макинтош', 'айпад',
        'андервольт', 'таймкод', 'плейлист', 'кэшбэк', 'кешбэк', 'кэшбек', 'кешбек',
        'стикерпак', 'лут', 'лутбокс', 'босс', 'моб', 'квест', 'данж', 'рейд',
        'сквад', 'клан', 'нуб', 'кайф', 'чилл', 'чил', 'мульт', 'агент', 'меш',
        'риг', 'фреймворк', 'проц', 'хост', 'домен', 'прайс', 'лид', 'лидген',
        'лендинг', 'нейрослоп', 'слоп', 'бенчмарк', 'инференс', 'файрвол', 'фаервол',
        'вирал', 'шортс', 'рилс', 'тикток', 'хабр', 'реддит', 'гитхаб', 'васм',
        'опенсорс', 'префлайт', 'бренд', 'репост', 'рефактор', 'квантован',
    ]
    for s in masc_hard:
        words.update(inflect_masc(s))

    # Masculine velar (-г/-к/-х) nouns
    masc_velar = [
        'акк', 'стак', 'баг', 'лаг', 'фейк', 'лайк', 'дизлайк', 'трек', 'токсик',
        'сервак', 'моник', 'макбук', 'павербанк', 'пауэрбанк', 'дебаг', 'кик',
        'ник', 'чек', 'уник', 'мемасик', 'видосик', 'чатик', 'файлик', 'постик',
        'скринчик', 'промптик', 'промтик', 'топчик', 'лудик', 'фриланс', 'тбанк',
    ]
    for s in masc_velar:
        words.update(inflect_masc_velar(s))

    # Masculine soft (-ь) nouns
    for s in ('дембел', 'монобров'):
        words.update(inflect_masc_soft(s))
    words.update(['монобровь', 'моноброви', 'монобровью', 'монобровей'])

    # Feminine -ка nouns
    fem_ka = [
        'гиф', 'прем', 'реф', 'нейрон', 'аватар', 'фот', 'тас', 'кат', 'дем',
        'флеш', 'оператив', 'материн', 'лич', 'обнов', 'прош', 'тулз', 'апиш',
        'превьюш', 'накрут', 'админ', 'локал', 'веб', 'заряд', 'мыш', 'сбороч',
    ]
    for s in fem_ka:
        words.update(inflect_fem_ka(s))

    # Feminine -а nouns
    fem_a = [
        'телег', 'имб', 'тим', 'фич', 'клав', 'винд', 'видюх', 'общаг',
        'инст', 'инф', 'тыщ', 'крипт', 'мет', 'ульт', 'капч', 'голосовух',
        'реп', 'прог', 'тулз', 'жиз', 'баз', 'шаурм', 'шаверм', 'википеди',
    ]
    words.update(['ава', 'авы', 'аву', 'аве', 'авой'])
    for s in fem_a:
        if s == 'википеди':
            words.update(['википедия', 'википедии', 'википедию', 'википедией'])
        elif s != 'теле':
            words.update(inflect_fem_a(s))

    # Adjectives (modern + full uncensored paradigms so inflections never misfire!)
    adjs = [
        ('пиздат', False), ('охуенн', False), ('ахуенн', False), ('ебан', False),
        ('ебанут', False), ('ебнут', False), ('заебат', False), ('хуев', False),
        ('офигенн', False), ('топов', False), ('вайбов', False), ('кринжов', False),
        ('имбов', False), ('кайфов', False), ('хайпов', False), ('токсичн', False),
        ('рандомн', False), ('трастов', False), ('дефолтн', False), ('прикольн', False),
        ('стремн', False), ('мемн', False), ('хардкорн', False), ('фейков', False),
        ('лагуч', True), ('багованн', False), ('ютубн', False), ('телеграмн', False),
        ('вирусн', False), ('виральн', False), ('нейросетев', False), ('квантованн', False),
    ]
    for stem, sv in adjs:
        words.update(inflect_adj(stem, soft_velar=sv))

    # Verbs (-ать, -ить, -нуть)
    verbs_at = [
        'лаг', 'подлаг', 'лут', 'налут', 'залут', 'свайп', 'чек', 'почек', 'зачек',
        'лив', 'ю', 'пою', 'лайк', 'клик', 'баф', 'нерф', 'фарм', 'сфотк', 'фотк',
        'зафотк', 'пофотк', 'тильтов', 'шар', 'кик', 'бан', 'мута', 'стак',
    ]
    for s in verbs_at:
        if s not in ('ю', 'пою', 'тильтов', 'шар', 'мута', 'стак'):
            words.update(inflect_verb_at(s))
    words.update(['юзать', 'юзаю', 'юзаешь', 'юзает', 'юзаем', 'юзаете', 'юзают', 'юзал', 'юзала', 'юзали', 'поюзать', 'поюзал'])
    words.update(['стакаться', 'стакается', 'стакаются', 'стакался', 'стакались'])
    words.update(['тильтовать', 'тильтую', 'тильтует', 'тильтуют', 'тильтовал', 'тильтовали'])

    verbs_it = [
        'гугл', 'загугл', 'погугл', 'нагугл', 'крафт', 'скрафт', 'фикс', 'пофикс',
        'депло', 'задепло', 'коммит', 'закоммит', 'мерж', 'смерж', 'пуш', 'запуш',
        'парс', 'спарс', 'рендер', 'отрендер', 'дебаж', 'подебаж', 'тест', 'потест',
        'затест', 'протест', 'бан', 'забан', 'разбан', 'мут', 'замут', 'размут',
        'стрим', 'пострим', 'донат', 'задонат', 'фарм', 'нафарм', 'пофарм', 'гринд',
        'спавн', 'заспавн', 'хил', 'похил', 'абуз', 'заабуз', 'рофл', 'порофл',
        'чилл', 'почилл', 'чил', 'почил', 'вайб', 'повайб', 'скам', 'заскам',
        'хейт', 'захейт', 'хайп', 'пост', 'запост', 'репост', 'коммент', 'скрини',
        'заскрини', 'билди', 'забилди', 'компил', 'скомпил', 'хост', 'генер',
        'сгенер', 'пизд', 'спизд', 'отпизд', 'минус', 'заминус', 'плюс',
    ]
    for s in verbs_it:
        if s.endswith('и') and len(s) > 4:
            words.update(inflect_verb_it(s[:-1]))
        else:
            words.update(inflect_verb_it(s))

    verbs_nut = [
        'лив', 'свайп', 'чек', 'дроп', 'кик', 'клик', 'лайк', 'репост', 'баф',
        'нерфа', 'фикса', 'хайпа', 'краш', 'пизда', 'еба', 'еб', 'залип', 'скрип',
    ]
    for s in verbs_nut:
        if s == 'залип':
            words.update(['залипнуть', 'залип', 'залипла', 'залипли', 'залипну', 'залипнет', 'залипать', 'залипаю', 'залипает'])
        elif s != 'скрип':
            words.update(inflect_verb_nut(s))

    # Prefix-derived valid verbs & invariables / brands / acronyms / colloquialisms
    invariables = [
        'авито', 'велком', 'чтоль', 'чтоли', 'трипо', 'монобровь', 'попредлагал',
        'попредлагала', 'попредлагали', 'попредлагать', 'попредлагаю', 'попредлагает',
        'сторис', 'сториз', 'прокси', 'крио', 'крео', 'медиа', 'лобби', 'соло',
        'дуо', 'трио', 'афк', 'изи', 'изич', 'сорян', 'капец', 'пипец', 'бабло',
        'бабла', 'баблу', 'баблом', 'бабле', 'пикабу', 'гибдд', 'мск', 'спб',
        'екб', 'нск', 'ввп', 'пдд', 'мчс', 'смс', 'кхл', 'нхл', 'нба', 'втб',
        'рпц', 'мтс', 'егэ', 'огэ', 'дпс', 'жкх', 'осаго', 'мкад', 'коап', 'омс',
        'бмв', 'чсв', 'збс', 'пздц', 'ппц', 'ржд', 'нтв', 'фсб', 'мвд', 'сми',
        'снг', 'фпс', 'впн', 'ссд', 'хдд', 'гпу', 'цпу', 'лгбт', 'юсб', 'тайпси',
        'тг', 'вк', 'вб', 'лс', 'кд', 'хп', 'мп', 'дпс', 'нпс', 'нпц', 'гг', 'бб',
        'гпт', 'чатгпт', 'клод', 'джемини', 'гемини', 'миджорни', 'макос', 'убунту',
        'тинькофф', 'тинька', 'тиньке', 'вайлдберриз', 'юнити', 'анрил', 'биос',
        'юсдт', 'тон', 'тона', 'тоне', 'тоном', 'руб', 'тыщ', 'лям', 'скок', 'скока',
        'кста', 'кст', 'ток', 'тока', 'норм', 'хз', 'спс', 'пж', 'пжл', 'пжлст',
        'ща', 'щас', 'лан', 'ок', 'окей', 'мб', 'мда', 'хех', 'ахах', 'ахаха',
        'ахахах', 'воу', 'дык', 'офф', 'плей', 'офлайн', 'оффлайн', 'онлайн',
        'окей', 'эмодзи', 'эмоджи', 'нехуй', 'похуй', 'похую', 'нахуй', 'нахуя',
        'нихуя', 'дохуя', 'нихрена', 'дохрена', 'похрен', 'похер', 'нахер',
        'ебет', 'ебут', 'ебешь', 'ебать', 'пиздит', 'пиздят', 'пиздишь', 'пиздеж',
        'пизды', 'блеать', 'проебал', 'проебали', 'проебать', 'заебал', 'заебали',
        'заебать', 'заебись', 'охуел', 'охуели', 'охуеть', 'ахуел', 'ахуеть',
        'въебал', 'въебался', 'съебал', 'съебался', 'наебал', 'наебали', 'наебать',
        'уебал', 'уебали', 'поебать', 'доебал', 'доебался', 'выебал', 'выебон',
        'спиздил', 'спиздили', 'отпиздил', 'отпиздили', 'адун', 'хиггсфилд',
        'клинг', 'суно', 'хейген', 'вайбкодинг', 'дообучить', 'дообучил',
        'дообучили', 'дообучается', 'претрен', 'автофикс', 'автодополнение',
    ]
    words.update(invariables)
    return {norm(w) for w in words if len(norm(w)) >= 2 and all(c in RU_ALPHA for c in norm(w))}


def build_missing_ciya_plurals(valid_txt_path: Path) -> set[str]:
    valid_txt = set(valid_txt_path.read_text(encoding='utf-8').splitlines())
    out: set[str] = set()
    for w in valid_txt:
        if w != w.lower():
            continue
        if len(w) >= 6 and (w.endswith('ция') or w.endswith('сия')):
            stem = w[:-1]
            if (stem + 'и') in valid_txt and (stem + 'ей') in valid_txt and (stem + 'й') not in valid_txt:
                for suf in ('й', 'ям', 'ями', 'ях'):
                    out.add(norm(stem + suf))
    return out


def is_typo_shadow(w: str, w_cnt: int, valid_freq: dict[str, int]) -> bool:
    """Reject corpus words that look like a 1-edit typo or merged function-word pair."""
    if w in TYPO_BLACKLIST or len(w) < 3:
        return True
    if re.search(r'(.)\1\1', w):
        return True
    # Reject merged function-word + valid word (e.g. небыло, тоесть, впринципе, этож)
    for pref in FUNC_PREFIXES:
        if w.startswith(pref) and len(w) - len(pref) >= 3:
            tail = w[len(pref):]
            if valid_freq.get(tail, 0) >= 80:
                return True
    # Reject edit-distance-1 shadow of a much more frequent valid word (8x ratio catches агенство/извеняюсь)
    thr = max(w_cnt * 8, 120)
    n = len(w)
    # 1. adjacent swap
    for i in range(n - 1):
        sw = w[:i] + w[i + 1] + w[i] + w[i + 2:]
        if valid_freq.get(sw, 0) >= thr:
            return True
    # 2. single deletion (extra letter typed)
    for i in range(n):
        d1 = w[:i] + w[i + 1:]
        if valid_freq.get(d1, 0) >= thr:
            return True
    # 3. single insertion (omitted letter)
    for i in range(n + 1):
        for ch in RU_ALPHA:
            ins = w[:i] + ch + w[i:]
            if valid_freq.get(ins, 0) >= thr:
                return True
    # 4. single substitution (wrong letter)
    for i in range(n):
        for ch in RU_ALPHA:
            if ch != w[i]:
                sub = w[:i] + ch + w[i + 1:]
                if valid_freq.get(sub, 0) >= thr:
                    return True
    return False


def mine_clean_corpus_words(corpus_path: Path, valid_h: set[int], min_count: int = 50) -> set[str]:
    if not corpus_path.exists():
        return set()
    word_re = re.compile(r'[а-яё]{3,22}')
    miss_cnt: collections.Counter[str] = collections.Counter()
    valid_cnt: collections.Counter[str] = collections.Counter()
    with corpus_path.open('r', encoding='utf-8', errors='ignore') as f:
        for line in f:
            for w in word_re.findall(line.lower()):
                nw = norm(w)
                if fnv64(nw) in valid_h:
                    valid_cnt[nw] += 1
                else:
                    miss_cnt[nw] += 1
    accepted: set[str] = set()
    for w, c in miss_cnt.items():
        if c < min_count:
            continue
        if len(w) == 3 and c < 250:
            continue
        # Require at least one vowel unless very frequent acronym (>= 300)
        if not (set(w) & VOWELS) and c < 300:
            continue
        if is_typo_shadow(w, c, valid_cnt):
            continue
        accepted.add(w)
    return accepted


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--min-count', type=int, default=50)
    args = ap.parse_args()

    eng = ROOT / 'engine'
    vh_path = eng / 'ru_valid_hash.bin'
    raw = vh_path.read_bytes()
    assert raw[:4] == b'MSVH'
    n_old = struct.unpack_from('<I', raw, 4)[0]
    hashes = set(struct.unpack_from(f'<{n_old}Q', raw, 8))

    curated = build_curated_modern() - TYPO_BLACKLIST
    ciya = build_missing_ciya_plurals(eng / 'ru_valid.txt') - TYPO_BLACKLIST
    mined = mine_clean_corpus_words(ROOT / 'pro' / 'data' / 'ru_pro_train.txt', hashes, args.min_count)

    new_cur = sorted(w for w in curated if fnv64(w) not in hashes)
    new_ciya = sorted(w for w in ciya if fnv64(w) not in hashes)
    new_mined = sorted(w for w in mined if fnv64(w) not in hashes and w not in curated and w not in ciya)
    all_new = sorted(set(new_cur) | set(new_ciya) | set(new_mined))

    print(f'Existing valid_hash: {n_old:,}')
    print(f'  + Curated modern paradigms: +{len(new_cur):,}')
    print(f'  + Missing -ция/-сия plurals: +{len(new_ciya):,}')
    print(f'  + Clean corpus mined (>={args.min_count}): +{len(new_mined):,}')
    print(f'Total NEW valid words: +{len(all_new):,}')
    print('Sample mined:', new_mined[:60])

    if args.apply:
        for w in all_new:
            hashes.add(fnv64(w))
        sorted_h = sorted(hashes)
        out = bytearray(8 + 8 * len(sorted_h))
        out[0:4] = b'MSVH'
        struct.pack_into('<I', out, 4, len(sorted_h))
        struct.pack_into(f'<{len(sorted_h)}Q', out, 8, *sorted_h)
        vh_path.write_bytes(out)
        print(f'WROTE {vh_path} ({len(sorted_h):,} hashes, {len(out)/1024/1024:.2f} MB)')


if __name__ == '__main__':
    main()
