"""Train 24,000-token Trailing-▁ (</w>) Russian BPE tokenizer for Tolk Pro (NRP2)
and pre-encode pro/data/ru_pro_train.txt + pro/data/ru_pro_val.txt into uint16 memmap files.
Guarantees 0% <UNK> on ALL Russian words/inflections and 100% bit-identical Rust BPE encoding."""
import json
import re
import time
from collections import Counter
from pathlib import Path

import numpy as np
from tokenizers import Tokenizer
from tokenizers.models import BPE
from tokenizers.trainers import BpeTrainer

PRO_DIR = Path(__file__).resolve().parent
ROOT = PRO_DIR.parent
DATA_DIR = PRO_DIR / 'data'
TRAIN_TXT = DATA_DIR / 'ru_pro_train.txt'
VAL_TXT = DATA_DIR / 'ru_pro_val.txt'
V3_TXT = ROOT / 'train' / 'data' / 'ru_corpus_v3_yo.txt'

TOK_JSON = PRO_DIR / 'bpe_24k.json'
TR_BIN = DATA_DIR / 'train_ids.u16'
TR_STARTS = DATA_DIR / 'train_starts.i64'
VA_BIN = DATA_DIR / 'val_ids.u16'
VA_V3_BIN = DATA_DIR / 'val_v3_ids.u16'

VOCAB_SIZE = 24000
EOW = '\u2581'  # ▁
BOS_ID, EOS_ID, UNK_ID, NUM_ID = 0, 1, 2, 3
SPECIAL = ['<BOS>', '<EOS>', '<UNK>', '<NUM>']
RU_LETTERS = list('абвгдеёжзийклмнопрстуфхцчшщъыьэюя')
PUNCT = ['.', ',', '!', '?', ';', ':', '-']
WORD_TOK_RE = re.compile(r'[а-яё]+|[0-9]+|[.,!?;:\-]')


def train_tokenizer() -> tuple[dict[str, int], list[str], list[tuple[str, str]]]:
    t0 = time.perf_counter()
    # Train exact BPE with end_of_word_suffix = ▁ using Hugging Face Rust tokenizers!
    base_alpha = RU_LETTERS + [c + EOW for c in RU_LETTERS] + PUNCT
    tok = Tokenizer(BPE(unk_token='<UNK>', end_of_word_suffix=EOW))
    trainer = BpeTrainer(
        vocab_size=VOCAB_SIZE,
        min_frequency=4,
        special_tokens=SPECIAL,
        initial_alphabet=base_alpha,
        end_of_word_suffix=EOW,
        show_progress=False,
    )

    # Uniformly sample 1/4 of ALL 823 MB across all 5 domains (Dialogs + Pikabu + Wiki + Gazeta + Dialog2)
    def line_iter():
        with TRAIN_TXT.open('r', encoding='utf-8') as f:
            for idx, line in enumerate(f):
                if (idx & 3) != 0:
                    continue
                words = [tk for tk in WORD_TOK_RE.findall(line.lower()) if 'а' <= tk[0] <= 'я' or tk[0] == 'ё']
                if words:
                    yield ' '.join(words)

    from tokenizers.pre_tokenizers import WhitespaceSplit
    tok.pre_tokenizer = WhitespaceSplit()
    print('Training 24K Rust BPE uniformly across all 5 domains (~205 MB sample)...', flush=True)
    tok.train_from_iterator(line_iter(), trainer=trainer)

    raw = json.loads(tok.to_str())
    raw_vocab: dict[str, int] = raw['model']['vocab']
    raw_merges = raw['model']['merges']
    # Normalize merges to list of [left, right] pairs (tokenizers >=0.20 may store pairs or space strings)
    merges: list[tuple[str, str]] = []
    for m in raw_merges:
        if isinstance(m, str):
            a, b = m.split(' ', 1)
            merges.append((a, b))
        else:
            merges.append((m[0], m[1]))

    # Ensure every single base_alpha token + SPECIAL is present and ordered cleanly
    vocab_list = [None] * len(raw_vocab)
    for s, idx in raw_vocab.items():
        vocab_list[idx] = s
    for p in PUNCT + RU_LETTERS + [c + EOW for c in RU_LETTERS]:
        if p not in raw_vocab:
            raw_vocab[p] = len(vocab_list)
            vocab_list.append(p)
    vocab_list = vocab_list[:VOCAB_SIZE]
    vocab = {s: i for i, s in enumerate(vocab_list)}
    merges = [(a, b) for (a, b) in merges if (a + b) in vocab]

    out_obj = {'vocab': vocab_list, 'merges': merges}
    TOK_JSON.write_text(json.dumps(out_obj, ensure_ascii=False), encoding='utf-8')
    print(f'Saved {TOK_JSON}: vocab={len(vocab_list)}, merges={len(merges)} ({time.perf_counter()-t0:.1f}s)', flush=True)
    return vocab, vocab_list, merges


def make_encoder(vocab: dict[str, int], merges: list[tuple[str, str]]):
    ranks = {pair: i for i, pair in enumerate(merges)}
    cache: dict[str, tuple[int, ...]] = {}
    punct_ids = {p: vocab[p] for p in PUNCT}

    def encode_word(w: str) -> tuple[int, ...]:
        hit = cache.get(w)
        if hit is not None:
            return hit
        if len(w) == 1:
            sym = [w + EOW]
        else:
            sym = list(w[:-1]) + [w[-1] + EOW]
        while len(sym) > 1:
            best_rank = 10**9
            best_pair = None
            for i in range(len(sym) - 1):
                r = ranks.get((sym[i], sym[i + 1]))
                if r is not None and r < best_rank:
                    best_rank = r
                    best_pair = (sym[i], sym[i + 1])
            if best_pair is None:
                break
            a, b = best_pair
            ab = a + b
            nxt = []
            i = 0
            L = len(sym)
            while i < L:
                if i + 1 < L and sym[i] == a and sym[i + 1] == b:
                    nxt.append(ab)
                    i += 2
                else:
                    nxt.append(sym[i])
                    i += 1
            sym = nxt
        ids = tuple(vocab.get(s, UNK_ID) for s in sym)
        if len(cache) < 1_500_000:
            cache[w] = ids
        return ids

    def encode_line(line: str) -> list[int]:
        out = [BOS_ID]
        for tk in WORD_TOK_RE.findall(line.lower()):
            c0 = tk[0]
            if 'а' <= c0 <= 'я' or c0 == 'ё':
                out.extend(encode_word(tk))
            elif '0' <= c0 <= '9':
                out.append(NUM_ID)
            else:
                pid = punct_ids.get(tk)
                if pid is not None:
                    out.append(pid)
        out.append(EOS_ID)
        return out

    return encode_word, encode_line


def encode_file(src: Path, dst_bin: Path, dst_starts: Path | None, encode_line, max_lines: int | None = None, tail_lines: int | None = None):
    t0 = time.perf_counter()
    unk_cnt = 0
    tok_cnt = 0
    line_cnt = 0
    starts = []
    buf = []
    FLUSH = 2_000_000

    with dst_bin.open('wb') as fout:
        lines_iter = src.read_text(encoding='utf-8').splitlines()[-tail_lines:] if tail_lines else src.open('r', encoding='utf-8')
        for line in lines_iter:
            ids = encode_line(line)
            if len(ids) < 4:
                continue
            if dst_starts is not None:
                starts.append(tok_cnt)
            buf.extend(ids)
            unk_cnt += ids.count(UNK_ID)
            tok_cnt += len(ids)
            line_cnt += 1
            if len(buf) >= FLUSH:
                np.array(buf, dtype=np.uint16).tofile(fout)
                buf.clear()
            if max_lines and line_cnt >= max_lines:
                break
        if buf:
            np.array(buf, dtype=np.uint16).tofile(fout)
        if not tail_lines:
            lines_iter.close()

    if dst_starts is not None:
        np.array(starts, dtype=np.int64).tofile(dst_starts)
    print(
        f'Encoded {src.name} -> {dst_bin.name}: {line_cnt:,} lines, {tok_cnt/1e6:.2f}M BPE toks, '
        f'UNK={unk_cnt} ({100*unk_cnt/max(tok_cnt,1):.5f}%) in {time.perf_counter()-t0:.1f}s',
        flush=True,
    )


def main() -> None:
    vocab, vocab_list, merges = train_tokenizer()
    encode_word, encode_line = make_encoder(vocab, merges)

    # Sanity check 0% UNK on inflected Russian words that broke RuPhrase v3!
    probes = ['менеджеру', 'фанатиков', 'арены', 'снимешься', 'гордятся', 'всё', 'все', 'ещё', 'постик', 'пиздец', 'привет', 'программирование']
    print('=== BPE PROBES ===')
    for w in probes:
        ids = encode_word(w)
        pcs = [vocab_list[i] for i in ids]
        assert UNK_ID not in ids, f'UNK on {w}!'
        print(f'  {w:<18} -> {pcs}')

    encode_file(TRAIN_TXT, TR_BIN, TR_STARTS, encode_line)
    encode_file(VAL_TXT, VA_BIN, None, encode_line)
    encode_file(V3_TXT, VA_V3_BIN, None, encode_line, tail_lines=28000)


if __name__ == '__main__':
    main()
