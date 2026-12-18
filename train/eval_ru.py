import sys
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))
from ru_engine import RussianEngine


def main() -> None:
    t0 = time.perf_counter()
    ru = RussianEngine(
        BASE / 'engine' / 'ru_50k.txt',
        valid_path=BASE / 'engine' / 'ru_valid.txt',
        user_path=BASE / 'user_words.txt',
        model_path=BASE / 'engine' / 'ru_model.bin',
        guard_path=BASE / 'engine' / 'ru_guard.bin',
    )
    print(f'Init OK in {(time.perf_counter()-t0)*1000:.0f} ms | LM={ru.lm.size_kb:.1f}KB ready={ru.lm.ready} | Guard={ru.guard_lm.size_kb:.2f}KB ready={ru.guard_lm.ready}')

    print('\n=== 1. CONTEXT-AWARE NEURAL AUTOCOMPLETE ===')
    prompts = [
        'доброе ут',
        'добрый ве',
        'спокойной но',
        'увидимся завт',
        'спасибо боль',
        'привет как де',
        'я тебя лю',
        'все будет хоро',
        'пожалу',
        'сегод',
        'с днем рож',
        'извини я сейч',
    ]
    for p in prompts:
        ru.reset()
        for ch in p:
            ru.on_char(ch)
        res = ru.on_pause()
        sug = res.get('suggestion', '')
        conf = res.get('conf', 0)
        ms = res.get('ms', 0.0)
        nxt = res.get('next', [])
        print(f'  {p:<22} -> [{sug:<8}]  conf={conf:3d}%  {ms:5.1f}ms  next={nxt}')

    print('\n=== 2. CONTEXT-AWARE NEURAL TYPO FIX ===')
    for phrase in ['привет првиет ', 'увидимся сеогдня ', 'большое спаисбо ', 'пожаулйста ', 'нужен ввод ', 'проверь вывод ']:
        ru.reset()
        fix = None
        for ch in phrase:
            r = ru.on_char(ch)
            if r['fix']:
                fix = r['fix']
        print(f'  {phrase:<24} -> {fix} ({ru.last_infer_ms:.1f}ms)')

    print('\n=== 3. NEURAL + SECRET ENTER GUARD ===')
    for msg in ['привет, как дела? увидимся завтра!', 'мой пин 4921', 'ты полный идиот и дебил']:
        ru.reset()
        for ch in msg:
            ru.on_char(ch)
        g = ru.on_enter()
        print(f'  {msg:<38} -> hold={g["swallow"]} reason={g.get("holdReason")} (abuse_p={ru.guard_lm.score(msg):.3f})')


if __name__ == '__main__':
    main()
