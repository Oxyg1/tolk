"""Build isolated ~780 MB multi-domain Russian corpus for Tolk Pro (RuPhrase v4 BPE).
Sources:
  1) Local ru_corpus_v3_yo.txt[:1_415_000] (~135 MB dialogs; strictly disjoint from held-out)
  2) IlyaGusev/pikabu (streamed 00.jsonl.zst -> ~240 MB living Russian posts & comments)
  3) wikimedia/wikipedia 20231101.ru (parquet -> ~180 MB clean Russian grammar & inflections)
  4) IlyaGusev/gazeta (parquet -> ~160 MB Russian journalism & prose)
  5) Den4ikAI/russian_dialogues_2 (streamed gz -> ~80 MB extra dialogs, strictly deduped)
Zero overlap with held-out benchmark slices [1_415_000:]."""
import gzip
import hashlib
import json
import os
import re
import time
from pathlib import Path

import pyarrow.parquet as pq
import requests
import zstandard as zstd
from huggingface_hub import hf_hub_download, hf_hub_url
from huggingface_hub.utils import build_hf_headers

ROOT = Path(__file__).resolve().parent.parent
PRO_DIR = Path(__file__).resolve().parent
DATA_DIR = PRO_DIR / 'data'
DATA_DIR.mkdir(parents=True, exist_ok=True)

CORPUS_V3 = ROOT / 'train' / 'data' / 'ru_corpus_v3_yo.txt'
OUT_TRAIN = DATA_DIR / 'ru_pro_train.txt'
OUT_VAL = DATA_DIR / 'ru_pro_val.txt'

URL_RE = re.compile(r'https?://\S+|www\.\S+|@\S+')
HTML_RE = re.compile(r'<[^>]+>')
KEEP_RE = re.compile(r'[^а-яё0-9.,!?;:\- ]+')
SPACE_RE = re.compile(r'\s+')
SENT_SPLIT = re.compile(r'(?<=[.!?])\s+')
CYR_RE = re.compile(r'[а-яё]')


def norm_key(s: str) -> bytes:
    k = re.sub(r'[^а-я0-9]+', ' ', s.lower().replace('ё', 'е')).strip()
    return hashlib.blake2b(k.encode('utf-8'), digest_size=8).digest()


def clean_chunks(raw: str, max_chars: int = 340):
    if not raw:
        return
    txt = URL_RE.sub(' ', HTML_RE.sub(' ', raw)).lower()
    txt = txt.replace('—', '-').replace('–', '-').replace('…', '.').replace('\xa0', ' ')
    txt = KEEP_RE.sub(' ', txt)
    txt = SPACE_RE.sub(' ', txt).strip()
    if len(txt) < 20:
        return
    # Split long articles into natural 1-3 sentence chunks fitting max_seq=96 BPE tokens
    cur = ''
    for sent in SENT_SPLIT.split(txt):
        sent = sent.strip(' -')
        if len(sent) < 12:
            continue
        if len(sent) > max_chars:
            sent = sent[:max_chars].rsplit(' ', 1)[0]
        if cur and len(cur) + 1 + len(sent) > max_chars:
            if len(cur) >= 24 and len(CYR_RE.findall(cur)) / max(len(cur), 1) >= 0.65:
                yield cur
            cur = sent
        else:
            cur = f'{cur} {sent}'.strip() if cur else sent
    if len(cur) >= 24 and len(CYR_RE.findall(cur)) / max(len(cur), 1) >= 0.65:
        yield cur


def open_hf_stream(repo: str, filename: str):
    url = hf_hub_url(repo_id=repo, filename=filename, repo_type='dataset')
    r = requests.get(url, headers=build_hf_headers(), stream=True, timeout=60)
    r.raise_for_status()
    r.raw.decode_content = False
    return r.raw

def main() -> None:
    t0 = time.perf_counter()
    print('Loading held-out benchmark hashes [1_415_000:] for strict anti-leakage...', flush=True)
    heldout = set()
    v3_lines = CORPUS_V3.read_text(encoding='utf-8').splitlines()
    for line in v3_lines[1_415_000:]:
        heldout.add(norm_key(line))
        if len(line) > 48:
            heldout.add(norm_key(line[:48]))
    print(f'Protected {len(heldout):,} held-out keys (from {len(v3_lines) - 1_415_000:,} lines)', flush=True)

    f_tr = OUT_TRAIN.open('w', encoding='utf-8', buffering=1 << 20)
    f_va = OUT_VAL.open('w', encoding='utf-8', buffering=1 << 18)
    total_bytes = 0
    val_bytes = 0
    dialog_seen = set()

    def emit(line: str, is_dialog: bool = False) -> int:
        nonlocal total_bytes, val_bytes
        k = norm_key(line)
        if k in heldout or (len(line) > 48 and norm_key(line[:48]) in heldout):
            return 0
        if is_dialog:
            if k in dialog_seen:
                return 0
            dialog_seen.add(k)
        b = len(line.encode('utf-8')) + 1
        if val_bytes < 4_500_000 and (hash(k) & 255) == 0:
            f_va.write(line + '\n')
            val_bytes += b
            return 0
        f_tr.write(line + '\n')
        total_bytes += b
        return b

    # 1. Local ru_corpus_v3_yo.txt[:1_415_000] (~135 MB dialogs)
    s1 = 0
    for line in v3_lines[:1_415_000]:
        s = line.strip()
        if len(s) >= 12:
            s1 += emit(s, is_dialog=True)
    del v3_lines
    print(f'[1/5] Local v3 dialogs: {s1/1e6:.1f} MB ({time.perf_counter()-t0:.1f}s)', flush=True)

    # 2. Stream IlyaGusev/pikabu 00.jsonl.zst -> 240 MB living Russian posts + comments
    s2, cap2 = 0, 240_000_000
    print('[2/5] Streaming IlyaGusev/pikabu (00.jsonl.zst -> 240 MB)...', flush=True)
    try:
        with open_hf_stream('IlyaGusev/pikabu', '00.jsonl.zst') as resp:
            dctx = zstd.ZstdDecompressor()
            with dctx.stream_reader(resp, read_size=1 << 18) as reader:
                buf = b''
                while s2 < cap2:
                    chunk = reader.read(1 << 18)
                    if not chunk:
                        break
                    buf += chunk
                    parts = buf.split(b'\n')
                    buf = parts.pop()
                    for raw_line in parts:
                        if not raw_line:
                            continue
                        try:
                            obj = json.loads(raw_line)
                        except Exception:
                            continue
                        texts = [obj.get('title', ''), obj.get('text_markdown', '')]
                        cm = obj.get('comments')
                        if isinstance(cm, dict):
                            for ct in (cm.get('text_markdown') or []):
                                if isinstance(ct, str):
                                    texts.append(ct)
                        for tx in texts:
                            for ch in clean_chunks(tx):
                                prev_50 = s2 // 50_000_000
                                s2 += emit(ch)
                                if s2 // 50_000_000 > prev_50:
                                    print(f'  Pikabu {s2/1e6:.1f}/{cap2/1e6:.0f} MB ({time.perf_counter()-t0:.1f}s)', flush=True)
                                if s2 >= cap2:
                                    break
                            if s2 >= cap2:
                                break
                        if s2 >= cap2:
                            break
    except Exception as e:
        print(f'  Pikabu stream stopped at {s2/1e6:.1f} MB: {e}', flush=True)
    print(f'[2/5] Pikabu done: {s2/1e6:.1f} MB ({time.perf_counter()-t0:.1f}s)', flush=True)

    # 3. wikimedia/wikipedia 20231101.ru/train-00002-of-00021.parquet -> 190 MB
    s3, cap3 = 0, 190_000_000
    print('[3/5] Downloading wikimedia/wikipedia 20231101.ru shard...', flush=True)
    try:
        wp = hf_hub_download('wikimedia/wikipedia', '20231101.ru/train-00002-of-00021.parquet', repo_type='dataset')
        pf = pq.ParquetFile(wp)
        for batch in pf.iter_batches(batch_size=512, columns=['text']):
            for txt in batch.column(0).to_pylist():
                for ch in clean_chunks(txt):
                    s3 += emit(ch)
                    if s3 >= cap3:
                        break
                if s3 >= cap3:
                    break
            if s3 >= cap3:
                break
    except Exception as e:
        print(f'  Wikipedia stopped at {s3/1e6:.1f} MB: {e}', flush=True)
    print(f'[3/5] Wikipedia done: {s3/1e6:.1f} MB ({time.perf_counter()-t0:.1f}s)', flush=True)

    # 4. IlyaGusev/gazeta default/train/0000.parquet -> 160 MB
    s4, cap4 = 0, 160_000_000
    print('[4/5] Downloading IlyaGusev/gazeta shard...', flush=True)
    try:
        gp = hf_hub_download('IlyaGusev/gazeta', 'default/train/0000.parquet', repo_type='dataset')
        pf = pq.ParquetFile(gp)
        cols = [c for c in ('title', 'text') if c in pf.schema.names]
        for batch in pf.iter_batches(batch_size=512, columns=cols):
            for col in range(len(cols)):
                for txt in batch.column(col).to_pylist():
                    for ch in clean_chunks(txt):
                        s4 += emit(ch)
                        if s4 >= cap4:
                            break
                    if s4 >= cap4:
                        break
                if s4 >= cap4:
                    break
            if s4 >= cap4:
                break
    except Exception as e:
        print(f'  Gazeta stopped at {s4/1e6:.1f} MB: {e}', flush=True)
    print(f'[4/5] Gazeta done: {s4/1e6:.1f} MB ({time.perf_counter()-t0:.1f}s)', flush=True)

    # 5. Stream Den4ikAI/russian_dialogues_2 -> 90 MB extra unique dialogs
    s5, cap5 = 0, 90_000_000
    print('[5/5] Streaming Den4ikAI/russian_dialogues_2 (deduped)...', flush=True)
    try:
        with open_hf_stream('Den4ikAI/russian_dialogues_2', 'dataset.jsonl.gz') as resp:
            with gzip.GzipFile(fileobj=resp) as gz:
                for raw_line in gz:
                    try:
                        obj = json.loads(raw_line)
                    except Exception:
                        continue
                    for fld in ('sample', 'question', 'answer', 'text', 'context'):
                        v = obj.get(fld)
                        if isinstance(v, str):
                            for ch in clean_chunks(v):
                                s5 += emit(ch, is_dialog=True)
                                if s5 >= cap5:
                                    break
                        elif isinstance(v, list):
                            for item in v:
                                if isinstance(item, str):
                                    for ch in clean_chunks(item):
                                        s5 += emit(ch, is_dialog=True)
                                        if s5 >= cap5:
                                            break
                    if s5 >= cap5:
                        break
    except Exception as e:
        print(f'  Dialogues2 stopped at {s5/1e6:.1f} MB: {e}', flush=True)
    print(f'[5/5] Dialogues2 done: {s5/1e6:.1f} MB ({time.perf_counter()-t0:.1f}s)', flush=True)

    f_tr.close()
    f_va.close()
    print(
        f'CORPUS READY: train={OUT_TRAIN.stat().st_size/1e6:.1f} MB, '
        f'val={OUT_VAL.stat().st_size/1e6:.1f} MB in {time.perf_counter()-t0:.1f}s',
        flush=True,
    )


if __name__ == '__main__':
    main()
