import json
import re
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
OUT_DIR = Path(__file__).resolve().parent / 'data'
OUT_DIR.mkdir(parents=True, exist_ok=True)

VALID_PATH = BASE / 'engine' / 'ru_valid.txt'
CORPUS_PATH = OUT_DIR / 'ru_corpus.txt'
GUARD_TRAIN_PATH = OUT_DIR / 'ru_guard_train.jsonl'
GUARD_TEST_PATH = OUT_DIR / 'ru_guard_test.jsonl'

DIALOGUES_URL = 'https://huggingface.co/datasets/Den4ikAI/russian_dialogues/resolve/main/dataset.jsonl'
TOXIC_TRAIN_URL = 'https://huggingface.co/datasets/AlexSham/Toxic_Russian_Comments/resolve/main/train.jsonl'
TOXIC_TEST_URL = 'https://huggingface.co/datasets/AlexSham/Toxic_Russian_Comments/resolve/main/test.jsonl'

WORD_RE = re.compile(r'[а-яё]+')
CLEAN_RE = re.compile(r'^[а-яё0-9\s.,!?;:\-()"\'«»]+$')


def load_valid() -> set[str]:
    s = set()
    with VALID_PATH.open('r', encoding='utf-8') as f:
        for line in f:
            w = line.strip().lower().replace('ё', 'е')
            if w:
                s.add(w)
    return s


def normalize_line(text: str) -> str:
    t = text.strip().lower().replace('ё', 'е')
    t = t.replace('«', '"').replace('»', '"').replace('—', '-').replace('–', '-')
    t = re.sub(r'\s+', ' ', t)
    return t


def is_clean_ru(line: str, valid: set[str]) -> bool:
    if len(line) < 10 or len(line) > 200:
        return False
    if not CLEAN_RE.match(line):
        return False
    words = WORD_RE.findall(line)
    if len(words) < 2:
        return False
    for w in words:
        if len(w) >= 3 and w not in valid:
            return False
    return True


def stream_jsonl(url: str, max_bytes: int):
    req = urllib.request.Request(url, headers={'Range': f'bytes=0-{max_bytes - 1}'})
    with urllib.request.urlopen(req, timeout=60) as resp:
        buf = b''
        while True:
            chunk = resp.read(262144)
            if not chunk:
                break
            buf += chunk
            lines = buf.split(b'\n')
            buf = lines[-1]
            for raw in lines[:-1]:
                try:
                    yield json.loads(raw.decode('utf-8'))
                except Exception:
                    continue


def main() -> None:
    print('Loading valid Russian wordforms...')
    valid = load_valid()
    print(f'Loaded {len(valid)} valid forms.')

    seen = set()
    kept = []

    def add_text(txt: str):
        line = normalize_line(txt)
        if line not in seen and is_clean_ru(line, valid):
            seen.add(line)
            kept.append(line)

    print('Streaming AlexSham/Toxic_Russian_Comments (train & test)...')
    tr_rows, te_rows = [], []
    for row in stream_jsonl(TOXIC_TRAIN_URL, 45_000_000):
        txt = row.get('text', '')
        lbl = int(row.get('label', 0))
        if txt:
            tr_rows.append({'text': normalize_line(txt), 'label': lbl})
            if lbl == 0:
                add_text(txt)
    for row in stream_jsonl(TOXIC_TEST_URL, 11_000_000):
        txt = row.get('text', '')
        lbl = int(row.get('label', 0))
        if txt:
            te_rows.append({'text': normalize_line(txt), 'label': lbl})
    print(f'Guard rows: train={len(tr_rows)}, test={len(te_rows)} | Clean corpus so far: {len(kept)}')

    with GUARD_TRAIN_PATH.open('w', encoding='utf-8') as f:
        for r in tr_rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')
    with GUARD_TEST_PATH.open('w', encoding='utf-8') as f:
        for r in te_rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')

    print('Streaming Den4ikAI/russian_dialogues (clean everyday dialogues)...')
    for row in stream_jsonl(DIALOGUES_URL, 95_000_000):
        if row.get('relevance', 1) == 0:
            continue
        q, a = row.get('question', ''), row.get('answer', '')
        if q:
            add_text(q)
        if a:
            add_text(a)
        if len(kept) >= 260_000:
            break

    CORPUS_PATH.write_text('\n'.join(kept) + '\n', encoding='utf-8')
    total_chars = sum(len(x) + 1 for x in kept)
    print(f'DONE! Saved {len(kept)} clean Russian lines ({total_chars / 1e6:.2f}M chars) to {CORPUS_PATH}')


if __name__ == '__main__':
    main()
