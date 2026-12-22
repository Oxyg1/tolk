"""Rebuild engine/ru_dict_nat.bin (desktop, up to 280K valid words) and
web-demo/assets/ru_dict_nat.bin (compact WASM, top 115K) from our 823 MB
5-domain Russian corpus (pro/data/ru_pro_train.txt), strictly filtered by
engine/ru_valid_hash.bin and rescaled to match the 25.1M frequency budget so
all downstream thresholds stay calibrated.
"""
import argparse
import collections
import re
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENG = ROOT / 'engine'
CORPUS = ROOT / 'pro' / 'data' / 'ru_pro_train.txt'
TARGET_SUM = 25_100_000


def fnv64(s: str) -> int:
    h = 0xCBF29CE484222325
    for b in s.encode('utf-8'):
        h ^= b
        h = (h * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF
    return h


def load_valid_hashes(path: Path) -> set[int]:
    raw = path.read_bytes()
    assert raw[:4] == b'MSVH'
    n = struct.unpack_from('<I', raw, 4)[0]
    return set(struct.unpack_from(f'<{n}Q', raw, 8))


def load_old_dict(path: Path) -> dict[str, int]:
    raw = path.read_bytes()
    assert raw[:4] == b'NRD1'
    n = struct.unpack_from('<I', raw, 4)[0]
    out: dict[str, int] = {}
    p = 8
    for _ in range(n):
        wl = raw[p]
        cnt = struct.unpack_from('<I', raw, p + 1)[0]
        p += 5
        w = raw[p:p + wl].decode('utf-8')
        p += wl
        out[w] = cnt
    return out


def pack_nrd1(items: list[tuple[str, int]], path: Path) -> None:
    buf = bytearray()
    buf.extend(b'NRD1')
    buf.extend(struct.pack('<I', len(items)))
    for w, cnt in items:
        wb = w.encode('utf-8')
        if len(wb) > 255:
            continue
        buf.append(len(wb))
        buf.extend(struct.pack('<I', max(1, min(cnt, 0xFFFFFFFF))))
        buf.extend(wb)
    path.write_bytes(buf)
    print(f'Wrote {path} ({len(items):,} words, {len(buf)/1024/1024:.2f} MB)')


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument('--max-desktop', type=int, default=260_000)
    ap.add_argument('--max-wasm', type=int, default=115_000)
    ap.add_argument('--min-raw', type=int, default=3)
    args = ap.parse_args()

    valid_h = load_valid_hashes(ENG / 'ru_valid_hash.bin')
    old_dict = load_old_dict(ENG / 'ru_dict_nat.bin')
    print(f'Loaded {len(valid_h):,} valid hashes, {len(old_dict):,} old dict entries')

    word_re = re.compile(r'[а-яё]{2,28}')
    cnt: collections.Counter[str] = collections.Counter()
    total = 0
    with CORPUS.open('r', encoding='utf-8', errors='ignore') as f:
        for line in f:
            for w in word_re.findall(line.lower()):
                nw = w.replace('ё', 'е')
                if fnv64(nw) in valid_h:
                    cnt[nw] += 1
                    total += 1
    print(f'Scanned {CORPUS.name}: {total:,} valid tokens, {len(cnt):,} unique valid words')

    # Blend 75% 823 MB 5-domain corpus (rescaled to 25.1M) + 25% conversational v2 baseline
    # so live chat words keep natural conversational priors while wiki/news/modern words gain real freq!
    scale = TARGET_SUM / max(total, 1)
    blended: dict[str, int] = {}
    all_keys = set(old_dict.keys()) | {w for w, c in cnt.items() if c >= args.min_raw}
    for w in all_keys:
        if fnv64(w) not in valid_h:
            continue
        c_new = cnt.get(w, 0) * scale
        c_old = old_dict.get(w, 0)
        val = int(round(0.75 * c_new + 0.25 * c_old))
        if val < 1 and (c_new > 0 or c_old > 0):
            val = 1
        if val >= 1:
            blended[w] = val

    ranked = sorted(blended.items(), key=lambda kv: (-kv[1], kv[0]))
    print(f'Blended valid words: {len(ranked):,}')
    for probe in ['затевает', 'троил', 'перейдя', 'отстоем', 'менеджеру', 'арены', 'фанатиков', 'авито', 'гифка', 'стикер', 'загугли', 'промт', 'лагать']:
        print(f'  {probe:12s}: old={old_dict.get(probe, 0):5d} -> new={blended.get(probe, 0):5d}')

    desktop_items = ranked[:args.max_desktop]
    wasm_items = ranked[:args.max_wasm]
    pack_nrd1(desktop_items, ENG / 'ru_dict_nat.bin')
    pack_nrd1(wasm_items, ROOT / 'web-demo' / 'assets' / 'ru_dict_nat.bin')


if __name__ == '__main__':
    main()
