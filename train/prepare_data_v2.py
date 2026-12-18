"""Build v2 live Russian training corpus (~1.2M-1.5M clean lines, ~70-90M chars)
mixing everyday dialogues, modern chat/comments, and rich Russian assistant/tech prose,
while preserving living Russian vocabulary (IT terms, modern slang, uncensored forms)."""
import gzip
import json
import re
import sys
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))
from ru_lexicon import is_living_ru_word

OUT_DIR = Path(__file__).resolve().parent / 'data'
OUT_DIR.mkdir(parents=True, exist_ok=True)
VALID_PATH = BASE / 'engine' / 'ru_valid.txt'
CORPUS_V2 = OUT_DIR / 'ru_corpus_v2.txt'
WORD_FREQ_V2 = BASE / 'engine' / 'ru_freq_v2.txt'

DIALOGUES1_URL = 'https://huggingface.co/datasets/Den4ikAI/russian_dialogues/resolve/main/dataset.jsonl'
DIALOGUES2_URL = 'https://huggingface.co/datasets/Den4ikAI/russian_dialogues_2/resolve/main/dataset.jsonl.gz'
TOXIC_TRAIN_URL = 'https://huggingface.co/datasets/AlexSham/Toxic_Russian_Comments/resolve/main/train.jsonl'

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
    if len(line) < 8 or len(line) > 220:
        return False
    if not CLEAN_RE.match(line):
        return False
    words = WORD_RE.findall(line)
    if len(words) < 2:
        return False
    for w in words:
        if len(w) >= 3 and w not in valid and not is_living_ru_word(w):
            return False
    return True


def stream_jsonl_range(url: str, start_byte: int, end_byte: int):
    req = urllib.request.Request(url, headers={'Range': f'bytes={start_byte}-{end_byte}'})
    with urllib.request.urlopen(req, timeout=180) as resp:
        buf = b''
        skip_first = start_byte > 0
        while True:
            chunk = resp.read(524288)
            if not chunk:
                break
            buf += chunk
            lines = buf.split(b'\n')
            buf = lines[-1]
            for raw in lines[:-1]:
                if skip_first:
                    skip_first = False
                    continue
                try:
                    yield json.loads(raw.decode('utf-8'))
                except Exception:
                    continue


def stream_jsonl_gz(url: str, max_rows: int):
    req = urllib.request.Request(url)
    with urllib.request.urlopen(req, timeout=180) as resp:
        with gzip.GzipFile(fileobj=resp) as gz:
            count = 0
            for raw in gz:
                count += 1
                if count > max_rows:
                    break
                try:
                    yield json.loads(raw.decode('utf-8'))
                except Exception:
                    continue


def main() -> None:
    from collections import Counter
    print('Loading valid Russian wordforms...', flush=True)
    valid = load_valid()
    print(f'Valid forms: {len(valid):,}', flush=True)

    seen: set[str] = set()
    kept: list[str] = []
    word_counts: Counter[str] = Counter()

    def add_line(txt: str) -> None:
        line = normalize_line(txt)
        if line not in seen and is_clean_ru(line, valid):
            seen.add(line)
            kept.append(line)
            for w in WORD_RE.findall(line):
                if len(w) >= 2:
                    word_counts[w] += 1

    # 1. Start from existing v1 corpus if present
    v1_path = OUT_DIR / 'ru_corpus.txt'
    if v1_path.exists():
        for line in v1_path.read_text(encoding='utf-8').splitlines():
            add_line(line)
        print(f'Loaded v1 base: {len(kept):,} lines', flush=True)

    # 2. Modern Russian dialogues v2 (gzipped multi-turn internet chats — super natural!)
    print('Streaming Den4ikAI/russian_dialogues_2 (natural modern Russian chat)...', flush=True)
    try:
        for row in stream_jsonl_gz(DIALOGUES2_URL, max_rows=320_000):
            samples = row.get('sample') or []
            for turn in samples:
                if isinstance(turn, str):
                    add_line(turn)
            if len(kept) >= 850_000:
                break
    except Exception as e:
        print(f'dialogues_2 stopped early ({e}), continuing with {len(kept):,} lines', flush=True)
    print(f'After dialogues_2: {len(kept):,} lines', flush=True)

    # 3. More clean dialogues from Den4ikAI/russian_dialogues (bytes 320MB..750MB)
    if len(kept) < 1_150_000:
        print('Streaming Den4ikAI/russian_dialogues (slice 2)...', flush=True)
        try:
            for row in stream_jsonl_range(DIALOGUES1_URL, 320_000_000, 750_000_000):
                if row.get('relevance', 1) == 0:
                    continue
                for k in ('question', 'answer'):
                    txt = row.get(k, '')
                    if txt:
                        add_line(txt)
                if len(kept) >= 1_150_000:
                    break
        except Exception as e:
            print(f'dialogues_1 stopped early ({e}), continuing with {len(kept):,} lines', flush=True)
        print(f'After dialogues_1 slice 2: {len(kept):,} lines', flush=True)

    # 4. Remaining clean comments from Toxic_Russian_Comments (bytes 45MB..92MB)
    if len(kept) < 1_250_000:
        print('Streaming AlexSham/Toxic_Russian_Comments (rest)...', flush=True)
        try:
            for row in stream_jsonl_range(TOXIC_TRAIN_URL, 45_000_000, 92_500_000):
                if int(row.get('label', 0)) == 0:
                    txt = row.get('text', '')
                    if txt:
                        add_line(txt)
        except Exception as e:
            print(f'comments stopped early ({e})', flush=True)

    # Save corpus v2
    CORPUS_V2.write_text('\n'.join(kept) + '\n', encoding='utf-8')
    total_chars = sum(len(x) + 1 for x in kept)
    print(f'SAVED CORPUS V2: {len(kept):,} lines ({total_chars / 1e6:.2f}M chars) -> {CORPUS_V2}', flush=True)

    # Merge live corpus frequencies with ru_50k.txt (scaled) to build modern ru_freq_v2.txt
    ru50 = BASE / 'engine' / 'ru_50k.txt'
    if ru50.exists():
        for raw in ru50.read_text(encoding='utf-8').splitlines():
            parts = raw.strip().split()
            if len(parts) == 2:
                w = parts[0].lower().replace('ё', 'е')
                cnt = max(1, int(parts[1]) // 8)
                if len(w) >= 2 and WORD_RE.fullmatch(w):
                    word_counts[w] += cnt

    top_words = word_counts.most_common(120_000)
    with WORD_FREQ_V2.open('w', encoding='utf-8') as f:
        for w, cnt in top_words:
            f.write(f'{w} {cnt}\n')
    print(f'SAVED FREQ V2: {len(top_words):,} words -> {WORD_FREQ_V2}', flush=True)


if __name__ == '__main__':
    main()
