"""Pack RuCore v2, RuPhrase, and filtered living frequency dictionary into clean
fixed-header binary files for zero-dependency native Rust loading."""
import json
import re
import struct
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))
from ru_lexicon import ALL_LIVING_WORDS

ENG = BASE / 'engine'
RU_WORD_RE = re.compile(r'^[а-яё]{2,}$')


def pack_transformer(src: Path, dst: Path, magic_in: bytes, magic_out: bytes, is_word: bool) -> None:
    raw = src.read_bytes()
    assert raw[:4] == magic_in, f'Bad magic in {src}'
    meta_len = struct.unpack('<I', raw[4:8])[0]
    meta = json.loads(raw[8:8 + meta_len].decode('utf-8'))
    blob = memoryview(raw)[8 + meta_len:]
    tmap = {t['name']: t for t in meta['tensors']}

    def write_t(f, name: str):
        t = tmap[name]
        if t['dtype'] == 'i8':
            f.write(blob[t['q_off']:t['q_off'] + t['q_len']])
            f.write(blob[t['s_off']:t['s_off'] + t['s_len']])
        else:
            f.write(blob[t['off']:t['off'] + t['len']])

    vocab_bytes = ('\n'.join(meta['vocab']) if is_word else meta['vocab']).encode('utf-8')
    with dst.open('wb') as f:
        f.write(magic_out)
        f.write(struct.pack(
            '<IIIIIII',
            int(meta['n_layers']), int(meta['d_model']), int(meta['n_heads']),
            int(meta['d_ff']), int(meta['max_seq']), int(meta['vocab_size']),
            len(vocab_bytes),
        ))
        f.write(vocab_bytes)
        write_t(f, 'tok')
        for i in range(int(meta['n_layers'])):
            write_t(f, f'b{i}.n1')
            write_t(f, f'b{i}.qkv')
            write_t(f, f'b{i}.proj')
            write_t(f, f'b{i}.n2')
            write_t(f, f'b{i}.w_gate')
            write_t(f, f'b{i}.w_up')
            write_t(f, f'b{i}.w_down')
        write_t(f, 'norm_f')
    print(f'Packed {dst.name}: {dst.stat().st_size / 1024:.1f} KB')


def pack_dict() -> None:
    valid = set()
    with (ENG / 'ru_valid.txt').open('r', encoding='utf-8') as f:
        for line in f:
            w = line.strip().lower().replace('ё', 'е')
            if w:
                valid.add(w)
    living = {w.lower().replace('ё', 'е') for w in ALL_LIVING_WORDS}
    valid |= living

    # Pack sorted 64-bit FNV-1a hashes of all valid Russian wordforms + living lexicon
    mask = 0xFFFFFFFFFFFFFFFF
    hashes = []
    for w in valid:
        h = 14695981039346656037
        for b in w.encode('utf-8'):
            h = ((h ^ b) * 1099511628211) & mask
        hashes.append(h)
    hashes = sorted(set(hashes))
    vh_out = ENG / 'ru_valid_hash.bin'
    with vh_out.open('wb') as f:
        f.write(b'MSVH')
        f.write(struct.pack('<I', len(hashes)))
        f.write(struct.pack(f'<{len(hashes)}Q', *hashes))
    print(f'Packed {vh_out.name}: {len(hashes):,} hashes, {vh_out.stat().st_size / 1024:.1f} KB')

    freq: dict[str, int] = {}
    with (ENG / 'ru_freq_v2.txt').open('r', encoding='utf-8') as f:
        for line in f:
            parts = line.strip().split()
            if len(parts) != 2:
                continue
            w = parts[0].lower().replace('ё', 'е')
            if RU_WORD_RE.match(w) and w in valid and w not in freq:
                freq[w] = int(parts[1])
    for lw in living:
        freq[lw] = max(freq.get(lw, 0), 150)

    ranked = sorted(freq.items(), key=lambda kv: kv[1], reverse=True)[:120000]
    out = ENG / 'ru_dict_nat.bin'
    with out.open('wb') as f:
        f.write(b'NRD1')
        f.write(struct.pack('<I', len(ranked)))
        for w, cnt in ranked:
            wb = w.encode('utf-8')
            f.write(struct.pack('<BI', len(wb), cnt))
            f.write(wb)
    print(f'Packed {out.name}: {len(ranked):,} words, {out.stat().st_size / 1024:.1f} KB')


def pack_en_dict() -> None:
    src = ENG / 'en_50k.txt'
    if not src.exists():
        return
    en_re = re.compile(r'^[a-z]{2,24}$')
    freq: dict[str, int] = {}
    with src.open('r', encoding='utf-8', errors='ignore') as f:
        for line in f:
            parts = line.strip().split()
            if len(parts) < 2:
                continue
            w = parts[0].lower()
            if en_re.match(w) and w not in freq:
                try:
                    freq[w] = int(parts[1])
                except ValueError:
                    continue
    for tw in ('github', 'python', 'rust', 'wasm', 'openai', 'gemini', 'claude', 'nvidia', 'docker', 'linux', 'windows', 'macos', 'chrome', 'discord', 'telegram', 'openrgb', 'keyboard', 'autofix', 'transformer'):
        freq[tw] = max(freq.get(tw, 0), 5000)
    ranked = sorted(freq.items(), key=lambda kv: kv[1], reverse=True)[:45000]
    out = ENG / 'en_dict_nat.bin'
    with out.open('wb') as f:
        f.write(b'NRD1')
        f.write(struct.pack('<I', len(ranked)))
        for w, cnt in ranked:
            wb = w.encode('utf-8')
            f.write(struct.pack('<BI', len(wb), cnt))
            f.write(wb)
    print(f'Packed {out.name}: {len(ranked):,} words, {out.stat().st_size / 1024:.1f} KB')


if __name__ == '__main__':
    pack_transformer(ENG / 'ru_model.bin', ENG / 'ru_core_nat.bin', b'MSRU', b'NRC2', is_word=False)
    pack_transformer(ENG / 'ru_phrase.bin', ENG / 'ru_phrase_nat.bin', b'MSRP', b'NRP1', is_word=True)
    pack_dict()
    pack_en_dict()
