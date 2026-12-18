"""Build eyo binary lookup (engine/ru_eyo_nat.bin) and real-ё training corpus v3
(train/data/ru_corpus_v3_yo.txt) that preserves authentic native 'всё' vs 'все' usage."""
import gzip
import re
import struct
import sys
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))
from ru_lexicon import is_living_ru_word

ENG = BASE / 'engine'
DATA = Path(__file__).resolve().parent / 'data'
DIALOGUES2_URL = 'https://huggingface.co/datasets/Den4ikAI/russian_dialogues_2/resolve/main/dataset.jsonl.gz'

WORD_RE = re.compile(r'[а-яё]+')
CLEAN_RE = re.compile(r'^[а-яё0-9\s.,!?;:\-()"\'«»]+$')
GROUP_RE = re.compile(r'^([^\(]+)\(([^\)]+)\)$')


def expand_eyo(path: Path) -> dict[str, str]:
    """Expand eyo compressed lines like 'ёжик(|а|е|и|у)' -> {'ежик': 'ёжик', ...}."""
    out: dict[str, str] = {}
    for raw in path.read_text(encoding='utf-8').splitlines():
        line = raw.strip()
        if not line or line.startswith('#'):
            continue
        # Only lowercase common words (skip proper nouns starting with uppercase unless all-lower exists)
        if line[0].isupper():
            continue
        m = GROUP_RE.match(line)
        forms = []
        if m:
            stem, body = m.group(1), m.group(2)
            for suf in body.split('|'):
                forms.append(stem + suf)
        else:
            forms.append(line)
        for w in forms:
            wl = w.lower()
            if 'ё' in wl:
                key = wl.replace('ё', 'е')
                out.setdefault(key, wl)
    return out


def pack_eyo_bin(safe: dict[str, str], ambig: dict[str, str], valid_freq: set[str]) -> None:
    # Keep safe words that appear in our 120K modern frequency list + core common words
    core_safe = {
        'еще': 'ещё', 'идет': 'идёт', 'ждет': 'ждёт', 'придет': 'придёт', 'пойдет': 'пойдёт',
        'пойдешь': 'пойдёшь', 'придешь': 'придёшь', 'найдешь': 'найдёшь', 'найдет': 'найдёт',
        'живет': 'живёт', 'живешь': 'живёшь', 'дает': 'даёт', 'берет': 'берёт', 'берешь': 'берёшь',
        'зовет': 'зовёт', 'ведет': 'ведёт', 'несет': 'несёт', 'везет': 'везёт', 'врет': 'врёт',
        'ребенок': 'ребёнок', 'самолет': 'самолёт', 'вертолет': 'вертолёт', 'черный': 'чёрный',
        'желтый': 'жёлтый', 'зеленый': 'зелёный', 'теплый': 'тёплый', 'темный': 'тёмный',
        'легкий': 'лёгкий', 'жесткий': 'жёсткий', 'четкий': 'чёткий', 'четко': 'чётко',
        'серьезно': 'серьёзно', 'серьезный': 'серьёзный', 'днем': 'днём', 'вдвоем': 'вдвоём',
        'втроем': 'втроём', 'причем': 'причём', 'нипочем': 'нипочём', 'ее': 'её', 'нее': 'неё',
        'нем': 'нём', 'моем': 'моём', 'твоем': 'твоём', 'своем': 'своём', 'счет': 'счёт',
        'пришел': 'пришёл', 'пошел': 'пошёл', 'ушел': 'ушёл', 'нашел': 'нашёл', 'прошел': 'прошёл',
        'вышел': 'вышел', 'вернемся': 'вернёмся', 'пойдем': 'пойдём', 'придем': 'придём',
        'начнем': 'начнём', 'возьмем': 'возьмём', 'живем': 'живём', 'ждем': 'ждём', 'идем': 'идём',
        'веселый': 'весёлый', 'звезд': 'звёзд', 'слезы': 'слёзы', 'актер': 'актёр', 'режиссер': 'режиссёр',
    }
    core_safe.pop('вышел', None)
    safe_out = {k: v for k, v in safe.items() if k in valid_freq and k not in ambig}
    safe_out.update(core_safe)
    # Remove any accidental context-ambiguous words from safe_out
    for k in ('все', 'всем', 'всех', 'узнаем', 'небо', 'передохнем', 'совершенный', 'ведро', 'дешевле', 'чем', 'осел', 'мел'):
        safe_out.pop(k, None)

    ctx_pairs = {
        'все': 'всё',
        'узнаем': 'узнаём',
        'передохнем': 'передохнём',
        'совершенный': 'совершённый',
        'совершенная': 'совершённая',
        'совершенное': 'совершённое',
        'ведра': 'вёдра',
        'небо': 'нёбо',
        'признаем': 'признаём',
        'передаем': 'передаём',
        'создаем': 'создаём',
        'отдаем': 'отдаём',
        'продаем': 'продаём',
        'поем': 'поём',
        'пьем': 'пьём',
        'бьем': 'бьём',
        'шьем': 'шьём',
    }

    out = ENG / 'ru_eyo_nat.bin'
    with out.open('wb') as f:
        f.write(b'NRYO')
        f.write(struct.pack('<II', len(safe_out), len(ctx_pairs)))
        for k, v in sorted(safe_out.items()):
            kb, vb = k.encode('utf-8'), v.encode('utf-8')
            f.write(struct.pack('<BB', len(kb), len(vb)) + kb + vb)
        for k, v in sorted(ctx_pairs.items()):
            kb, vb = k.encode('utf-8'), v.encode('utf-8')
            f.write(struct.pack('<BB', len(kb), len(vb)) + kb + vb)
    print(f'Packed {out.name}: safe={len(safe_out):,}, ctx_pairs={len(ctx_pairs)}, size={out.stat().st_size/1024:.1f} KB', flush=True)
    return safe_out


def normalize_keep_yo(text: str) -> str:
    t = text.strip().lower()
    t = t.replace('«', '"').replace('»', '"').replace('—', '-').replace('–', '-')
    return re.sub(r'\s+', ' ', t)


def apply_safe_yo(line: str, safe_map: dict[str, str]) -> str:
    return WORD_RE.sub(lambda m: safe_map.get(m.group(0), m.group(0)), line)


def main() -> None:
    import json
    print('Expanding eyo safe & not_safe dictionaries...', flush=True)
    safe = expand_eyo(ENG / 'eyo_safe.txt')
    ambig = expand_eyo(ENG / 'eyo_not_safe.txt')
    print(f'Expanded eyo: safe={len(safe):,}, not_safe={len(ambig):,}', flush=True)

    valid_freq = set()
    for raw in (ENG / 'ru_freq_v2.txt').read_text(encoding='utf-8').splitlines():
        p = raw.split()
        if p:
            valid_freq.add(p[0].lower().replace('ё', 'е'))

    safe_map = pack_eyo_bin(safe, ambig, valid_freq)

    valid_all = {l.strip().lower().replace('ё', 'е') for l in (ENG / 'ru_valid.txt').read_text(encoding='utf-8').splitlines() if l.strip()}

    def is_clean(line: str) -> bool:
        if len(line) < 8 or len(line) > 220 or not CLEAN_RE.match(line):
            return False
        ws = WORD_RE.findall(line)
        if len(ws) < 2:
            return False
        for w in ws:
            nw = w.replace('ё', 'е')
            if len(nw) >= 3 and nw not in valid_all and not is_living_ru_word(nw):
                return False
        return True

    # 1. Harvest authentic native-ё dialogues from Den4ikAI/russian_dialogues_2 (preserves real 'всё' vs 'все'!)
    kept = []
    seen = set()
    yo_vse = 0
    e_vse = 0
    print('Streaming native-ё lines from Den4ikAI/russian_dialogues_2...', flush=True)
    try:
        req = urllib.request.Request(DIALOGUES2_URL)
        with urllib.request.urlopen(req, timeout=180) as resp:
            with gzip.GzipFile(fileobj=resp) as gz:
                for row_idx, raw in enumerate(gz):
                    if row_idx >= 360_000 or len(kept) >= 950_000:
                        break
                    try:
                        row = json.loads(raw.decode('utf-8'))
                    except Exception:
                        continue
                    for turn in (row.get('sample') or []):
                        if not isinstance(turn, str):
                            continue
                        line = normalize_keep_yo(turn)
                        if line not in seen and is_clean(line):
                            # Restore unambiguous safe ё (leaves native 'все' vs 'всё' completely intact!)
                            line = apply_safe_yo(line, safe_map)
                            if line not in seen:
                                seen.add(line)
                                kept.append(line)
                                if ' всё ' in f' {line} ':
                                    yo_vse += 1
                                elif ' все ' in f' {line} ':
                                    e_vse += 1
    except Exception as e:
        print(f'dialogues_2 stopped early ({e}), kept={len(kept):,}', flush=True)
    print(f'Native-ё harvest: {len(kept):,} lines (всё={yo_vse:,}, все={e_vse:,})', flush=True)

    # 2. Enrich with non-vse lines from ru_corpus_v2.txt (so 'все' doesn't drown out native 'всё'!)
    v2 = DATA / 'ru_corpus_v2.txt'
    if v2.exists():
        added = 0
        for line in v2.read_text(encoding='utf-8').splitlines():
            if ' все ' in f' {line} ':
                continue  # skip e-flattened 'все' lines so model learns clean 'все' vs 'всё' boundary!
            line2 = apply_safe_yo(line, safe_map)
            if line2 not in seen:
                seen.add(line2)
                kept.append(line2)
                added += 1
            if len(kept) >= 1_450_000:
                break
        print(f'Added {added:,} safe-ё lines from v2 -> total {len(kept):,} lines', flush=True)

    out_corpus = DATA / 'ru_corpus_v3_yo.txt'
    out_corpus.write_text('\n'.join(kept) + '\n', encoding='utf-8')
    print(f'SAVED {out_corpus}: {len(kept):,} lines ({out_corpus.stat().st_size/(1024*1024):.1f} MB)', flush=True)


if __name__ == '__main__':
    main()
