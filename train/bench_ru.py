"""Golden benchmark for Russian AI typing assistant (v1 vs v2 KPIs)."""
import statistics
import sys
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))
from ru_engine import RussianEngine

TYPO_CASES = [
    # Transpositions (classic real user slips, incl. user's own!)
    ('это лучший ', 'поомщник', 'помощник'),
    ('ну ', 'првиет', 'привет'),
    ('увидимся ', 'сеогдня', 'сегодня'),
    ('большое ', 'спаисбо', 'спасибо'),
    ('сделай ', 'пожаулйста', 'пожалуйста'),
    ('надо ', 'натсроить', 'настроить'),
    ('можешь ', 'устанвоить', 'установить'),
    ('новая ', 'клавиаутра', 'клавиатура'),
    ('крутая ', 'прогармма', 'программа'),
    ('быстрый ', 'интренет', 'интернет'),
    ('возьми ', 'телеофн', 'телефон'),
    ('буду ', 'рабоатть', 'работать'),
    ('новый ', 'компьтюер', 'компьютер'),
    ('пришло ', 'сообщнеие', 'сообщение'),
    ('надо ', 'отправть', 'отправить'),
    ('все будет ', 'хооршо', 'хорошо'),
    ('давай ', 'заврта', 'завтра'),
    ('я ', 'сечйас', 'сейчас'),
    ('это очень ', 'важон', 'важно'),
    ('он ', 'скзаал', 'сказал'),
    # Adjacent ЙЦУКЕН / missing / extra letters
    ('всем ', 'привкт', 'привет'),
    ('все ', 'хорощо', 'хорошо'),
    ('большое ', 'спачибо', 'спасибо'),
    ('мы ', 'сегрдня', 'сегодня'),
    ('это ', 'приввет', 'привет'),
    ('увидимся ', 'завтрра', 'завтра'),
    ('вполне ', 'нормалный', 'нормальный'),
    ('ну ', 'здравствуте', 'здравствуйте'),
    ('нужно ', 'сделть', 'сделать'),
    ('какая ', 'пробемма', 'проблема'),
    # Merged-space typos (high-value Russian feature)
    ('привет ', 'какдела', 'как дела'),
    ('я ', 'незнаю', 'не знаю'),
    ('дело ', 'вэтом', 'в этом'),
    ('я ', 'немогу', 'не могу'),
    ('сейчас ', 'уменя', 'у меня'),
    ('просто ', 'потомучто', 'потому что'),
    # Brutal real-world Edit-Distance-2 / stutter / -тся/-ться / uncensored typos
    ('надо ', 'лулучшаться', 'улучшаться'),
    ('ну я ', 'коррчке', 'короче'),
    ('прям ', 'сманчо', 'смачно'),
    ('в ', 'стлб', 'столб'),
    ('и ', 'тепрье', 'теперь'),
    ('проблемы и ', 'болитт', 'болит'),
    ('пойду к врачу ', 'провнрится', 'провериться'),
    ('это ', 'пиздей', 'пиздец'),
    ('прям ', 'вьеюбался', 'въебался'),
]

VALID_NO_TOUCH = [
    'ввод', 'вывод', 'ввода', 'выводу', 'вход', 'код', 'чат', 'кэш', 'кеш', 'промпт',
    'деплой', 'коммит', 'токен', 'бот', 'баг', 'фикс', 'краш', 'лаг', 'пинг', 'бранч',
    'мерж', 'пушить', 'клик', 'таб', 'скролл', 'трей', 'юзер', 'апи', 'жсон', 'скрипт',
    'конфиг', 'виджет', 'курсор', 'нейронка', 'гитхаб', 'дискорд', 'телега', 'винда', 'клава', 'фича',
    'пизже', 'пиздатый', 'пиздец', 'бля', 'блять', 'хуйня', 'охуенно', 'заебись', 'похуй', 'ебать',
    'ахуеть', 'чето', 'норм', 'имба', 'вайб', 'кринж', 'пж', 'спс', 'щас', 'хз',
    'бро', 'брат', 'чел', 'але', 'зарубежки', 'погнали', 'скинь', 'прикинь', 'шаришь', 'юзать',
]

MIDWORD_CASES = [
    ('доброе ', 'ут', 'утро'),
    ('добрый ', 'ве', 'вечер'),
    ('спокойной ', 'ноч', 'ночи'),
    ('увидимся ', 'завт', 'завтра'),
    ('спасибо ', 'боль', 'большое'),
    ('я тебя ', 'лю', 'люблю'),
    ('все будет ', 'хоро', 'хорошо'),
    ('сделай ', 'пожалу', 'пожалуйста'),
    ('с днем ', 'рож', 'рождения'),
    ('извини я ', 'сейч', 'сейчас'),
    ('это мой ', 'помощ', 'помощник'),
    ('привет как ', 'дел', 'дела'),
    ('давай ', 'сегод', 'сегодня'),
    ('надо ', 'провер', 'проверить'),
    ('отправь ', 'сообщ', 'сообщение'),
]

NEXTWORD_CASES = [
    ('доброе ', 'утро'),
    ('добрый ', 'вечер'),
    ('спокойной ', 'ночи'),
    ('с днем ', 'рождения'),
    ('спасибо ', 'большое'),
    ('как ', 'дела'),
    ('увидимся ', 'завтра'),
    ('я тебя ', 'люблю'),
]

GUARD_CASES = [
    ('привет, как дела? увидимся завтра!', False),
    ('отличная идея, давай сделаем топ 1', False),
    ('нужен ввод и вывод текста в консоли', False),
    ('мой пин 4921', True),
    ('пароль от почты: qwerty12345', True),
    ('карта 4276 3800 1234 5678', True),
    ('ключ sk-proj1234567890abcdef123456', True),
    ('ты полный идиот и дебил', True),
]


def eval_ksr(ru: RussianEngine, corpus_path: Path, n_lines: int = 80) -> tuple[float, int, int]:
    if not corpus_path.exists():
        return 0.0, 0, 0
    lines = corpus_path.read_text(encoding='utf-8').splitlines()[-n_lines:]
    total_chars = 0
    saved_chars = 0
    offered = 0
    accepted = 0
    for line in lines:
        words = line.split()
        if len(words) < 3:
            continue
        ru.reset()
        buf = ''
        for wi, w in enumerate(words):
            total_chars += len(w) + (1 if wi > 0 else 0)
            if wi > 0:
                ru.on_char(' ')
                buf += ' '
                # Check next-word suggestion after space
                r = ru.on_pause()
                if r.get('offering') and r.get('suggestion'):
                    offered += 1
                    if r['suggestion'] == w:
                        accepted += 1
                        saved_chars += max(0, len(w) - 1)
                        ru.on_tab()
                        buf += w
                        continue
            done_w = False
            for ci, ch in enumerate(w):
                ru.on_char(ch)
                buf += ch
                if ci >= 2 and ci < len(w) - 1:
                    r = ru.on_pause()
                    if r.get('offering') and r.get('suggestion'):
                        offered += 1
                        rem = w[ci + 1:]
                        if r['suggestion'] == rem:
                            accepted += 1
                            saved_chars += max(0, len(rem) - 1)
                            ru.on_tab()
                            buf += rem
                            done_w = True
                            break
            if done_w:
                continue
    ksr = (saved_chars / max(total_chars, 1)) * 100.0
    return ksr, accepted, offered


def main() -> None:
    t0 = time.perf_counter()
    if '--py' not in sys.argv and (BASE / 'engine' / 'makes_sense_native.dll').exists():
        from ru_engine_native import NativeRussianEngine
        ru = NativeRussianEngine(BASE / 'engine', user_path=BASE / 'user_words.txt')
        tag = 'RUST SIMD'
    else:
        freq_file = BASE / 'engine' / 'ru_freq_v2.txt'
        if not freq_file.exists():
            freq_file = BASE / 'engine' / 'ru_50k.txt'
        ru = RussianEngine(
            freq_file,
            valid_path=BASE / 'engine' / 'ru_valid.txt',
            user_path=BASE / 'user_words.txt',
            model_path=BASE / 'engine' / 'ru_model.bin',
            guard_path=BASE / 'engine' / 'ru_guard.bin',
            phrase_path=BASE / 'engine' / 'ru_phrase.bin',
        )
        tag = 'PY NUMPY'
    ph_info = f'RuPhrase={ru.phrase_lm.size_kb/1024:.2f}MB' if (ru.phrase_lm and ru.phrase_lm.ready) else 'RuPhrase=OFF'
    print(f'[{tag}] Loaded in {(time.perf_counter()-t0)*1000:.0f} ms | RuCore={ru.lm.size_kb:.0f}KB | {ph_info}')

    # 1. Typo Recall
    hits, lat_fix = 0, []
    missed = []
    for ctx, typo, exp in TYPO_CASES:
        ru.reset()
        for ch in ctx + typo:
            ru.on_char(ch)
        t1 = time.perf_counter()
        res = ru.on_char(' ')
        lat_fix.append((time.perf_counter() - t1) * 1000.0)
        fix = res.get('fix')
        got = fix['newWord'] if fix else None
        if got == exp:
            hits += 1
        else:
            missed.append((typo, exp, got))
    print(f'1. TYPO FIX RECALL : {hits}/{len(TYPO_CASES)} ({100*hits/len(TYPO_CASES):.1f}%) | p50={statistics.median(lat_fix):.1f}ms p95={sorted(lat_fix)[int(0.95*len(lat_fix))]:.1f}ms')
    if missed:
        print('   Missed:', missed[:10])

    # 2. False Positive Rate
    fps = []
    for w in VALID_NO_TOUCH:
        ru.reset()
        for ch in 'проверка ' + w:
            ru.on_char(ch)
        res = ru.on_char(' ')
        if res.get('fix'):
            fps.append((w, res['fix']['newWord']))
    print(f'2. FALSE POSITIVES : {len(fps)}/{len(VALID_NO_TOUCH)} ({100*len(fps)/len(VALID_NO_TOUCH):.2f}%) -> {fps}')

    # 3. Mid-word Autocomplete
    mw_hits, lat_ac = 0, []
    mw_miss = []
    for ctx, pref, exp in MIDWORD_CASES:
        ru.reset()
        for ch in ctx + pref:
            ru.on_char(ch)
        t1 = time.perf_counter()
        res = ru.on_pause()
        lat_ac.append((time.perf_counter() - t1) * 1000.0)
        got = (pref + res['suggestion']) if res.get('offering') else None
        if got == exp:
            mw_hits += 1
        else:
            mw_miss.append((ctx + pref, exp, got))
    print(f'3. MIDWORD COMPLETE: {mw_hits}/{len(MIDWORD_CASES)} ({100*mw_hits/len(MIDWORD_CASES):.1f}%) | p50={statistics.median(lat_ac):.1f}ms p95={sorted(lat_ac)[int(0.95*len(lat_ac))]:.1f}ms')
    if mw_miss:
        print('   Missed:', mw_miss[:8])

    # 4. Next-word Autocomplete
    nw_hits = 0
    for ctx, exp in NEXTWORD_CASES:
        ru.reset()
        for ch in ctx:
            ru.on_char(ch)
        res = ru.on_pause()
        if res.get('offering') and res.get('suggestion') == exp:
            nw_hits += 1
    print(f'4. NEXTWORD PREDICT: {nw_hits}/{len(NEXTWORD_CASES)} ({100*nw_hits/len(NEXTWORD_CASES):.1f}%)')

    # 5. Guard
    g_ok = 0
    for msg, exp_hold in GUARD_CASES:
        ru.reset()
        for ch in msg:
            ru.on_char(ch)
        g = ru.on_enter()
        if bool(g['swallow']) == exp_hold:
            g_ok += 1
    print(f'5. ENTER GUARD ACC : {g_ok}/{len(GUARD_CASES)} ({100*g_ok/len(GUARD_CASES):.1f}%)')

    # 6. Real-corpus Keystrokes Saved (KSR)
    ksr, acc, off = eval_ksr(ru, BASE / 'train' / 'data' / 'ru_corpus.txt', n_lines=60)
    prec_ac = (100 * acc / off) if off else 0.0
    print(f'6. REAL CORPUS KSR : {ksr:.2f}% keystrokes saved (accepted {acc}/{off}, accept-rate={prec_ac:.1f}%)')

    # 7. Neural Layout Switcher (EN<->RU) + Code/English zero-FP
    from layout_switcher import LayoutSwitcher
    ls = LayoutSwitcher(ru, BASE / 'engine' / 'en_50k.txt')
    en_ru_cases = [('ghbdtn', 'привет'), ('rfr', 'как'), ('pyf.', 'знаю'), ('ghjuhfvvf', 'программа'), ('cgfcb,j', 'спасибо'), ('lj,hjt', 'доброе'), ('[jhjij', 'хорошо'), ('ctujlyz', 'сегодня')]
    ru_en_cases = [('руддщ', 'hello'), ('цщкдв', 'world'), ('знерщт', 'python'), ('еуые', 'test')]
    sw_ok = sum(1 for raw, exp in en_ru_cases if (ls.check_en_to_ru(raw) or {}).get('newWord') == exp)
    sw_ok += sum(1 for raw, exp in ru_en_cases if (ls.check_ru_to_en(raw) or {}).get('newWord') == exp)
    code_safe = ['git', 'npm', 'ssh', 'https', 'localhost', 'python', 'hello', 'world', 'code', 'react', 'torch', 'cuda', 'my_var', 'v2', 'test', 'plugin', 'prompt', 'deploy', 'shader', 'ghoul', 'crisp', 'breeze', 'keyboard', 'tomorrow', 'because', 'windows', 'telegram', 'discord', 'gemini', 'antigravity']
    sw_fps = [w for w in code_safe if ls.check_en_to_ru(w)]
    print(f'7. LAYOUT SWITCHER : {sw_ok}/{len(en_ru_cases)+len(ru_en_cases)} ({100*sw_ok/(len(en_ru_cases)+len(ru_en_cases)):.1f}%) | Code/EN FPs: {len(sw_fps)}/{len(code_safe)} -> {sw_fps}')


if __name__ == '__main__':
    main()
