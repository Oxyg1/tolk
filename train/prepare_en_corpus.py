"""Download clean open-licensed English conversational & everyday text directly
from Hugging Face Hub (zero external dependencies) for training our 100% original EnCore v1."""
import gzip
import json
import random
import re
import urllib.request
from pathlib import Path

DATA = Path(__file__).resolve().parent / 'data'
DATA.mkdir(parents=True, exist_ok=True)
OUT = DATA / 'en_corpus.txt'

ALLOWED = set("abcdefghijklmnopqrstuvwxyz 0123456789.,!?;:-()\"'")
SENT_SPLIT = re.compile(r'(?<=[.!?])\s+|\n+')
SPACE_RE = re.compile(r'\s+')

SOURCES = [
    ('oasst1_msg.jsonl.gz', 'https://huggingface.co/datasets/OpenAssistant/oasst1/resolve/main/2023-04-12_oasst_ready.messages.jsonl.gz', 'oasst'),
    ('oasst2_msg.jsonl.gz', 'https://huggingface.co/datasets/OpenAssistant/oasst2/resolve/main/2023-11-05_oasst2_ready.messages.jsonl.gz', 'oasst'),
    ('tinystories_val.txt', 'https://huggingface.co/datasets/roneneldan/TinyStories/resolve/main/TinyStoriesV2-GPT4-valid.txt', 'txt'),
]


def clean_lines(raw: str) -> list[str]:
    out = []
    for part in SENT_SPLIT.split(raw):
        if '```' in part or 'http://' in part or 'https://' in part:
            continue
        s = part.strip().lower().replace('’', "'").replace('“', '"').replace('”', '"').replace('—', '-')
        s = ''.join(c for c in s if c in ALLOWED)
        s = SPACE_RE.sub(' ', s).strip()
        if 12 <= len(s) <= 160 and sum(c.isalpha() for c in s) >= 10:
            out.append(s)
    return out


def fetch(fname: str, url: str) -> Path:
    p = DATA / fname
    if not p.exists():
        print(f'Downloading {fname}...', flush=True)
        urllib.request.urlretrieve(url, p)
    return p


def main() -> None:
    lines: list[str] = []
    for fname, url, kind in SOURCES:
        p = fetch(fname, url)
        cnt = 0
        if kind == 'oasst':
            with gzip.open(p, 'rt', encoding='utf-8', errors='ignore') as f:
                for raw in f:
                    try:
                        r = json.loads(raw)
                    except Exception:
                        continue
                    if r.get('lang') != 'en' or not r.get('text'):
                        continue
                    for s in clean_lines(r['text']):
                        lines.append(s)
                        cnt += 1
        else:
            for raw in p.read_text(encoding='utf-8', errors='ignore').split('<|endoftext|>'):
                for s in clean_lines(raw):
                    lines.append(s)
                    cnt += 1
                    if cnt >= 140000:
                        break
                if cnt >= 140000:
                    break
        print(f'  {fname}: {cnt:,} lines', flush=True)

    lines = list(dict.fromkeys(lines))
    rng = random.Random(2026)
    rng.shuffle(lines)
    OUT.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print(f'Wrote {OUT.name}: {len(lines):,} unique lines ({OUT.stat().st_size/1048576:.1f} MB)', flush=True)


if __name__ == '__main__':
    main()
