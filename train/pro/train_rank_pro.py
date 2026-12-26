"""Fit 32-feature conditional logit ranker specifically for Tolk Pro (RuPhrase v4 BPE).
Writes ONLY native/rust_core/src/rank_weights_pro.in (Standard rank_weights.in stays untouched)."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from train.train_rank import RUST, examples, fit


def collect_pro(folder: Path):
    data = folder / 'examples_pro.tsv'
    data.write_text(''.join(examples()), encoding='utf8')
    cmd = ['cargo', 'test', '--release', '--lib', 'rank::rank_data', '--', '--ignored', '--nocapture']
    env = dict(os.environ, TOLK_RANK_DATA=str(data), TOLK_RANK_PRO='1')
    with (folder / 'scores').open('wb') as out:
        subprocess.run(cmd, cwd=RUST, env=env, stdout=out, check=True)
    target = ''
    rows = {}
    with (folder / 'scores').open(encoding='utf8') as f:
        for line in f:
            if '\t' not in line:
                continue
            key, value = line.rstrip().split('\t')
            if key == '@target':
                if target in rows and len(rows) > 1:
                    yield [rows.pop(target), *rows.values()]
                target, rows = value, {}
            else:
                rows[key] = json.loads(value)
    if target in rows and len(rows) > 1:
        yield [rows.pop(target), *rows.values()]


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as tmp:
        groups = list(collect_pro(Path(tmp)))
    weights = fit(groups)
    print('Pro ambiguous sets:', len(groups), weights, flush=True)
    (RUST / 'src' / 'rank_weights_pro.in').write_text(json.dumps(weights) + '\n', encoding='utf8')
