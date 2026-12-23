"""Head-to-head end-to-end Rust benchmark comparing Tolk Pro v5 weight formats:
  - v5 INT8 (NRP2, 23.23 MB)
  - v5 Mixed 8b/6b QAT (NRP3, ~19.8 MB)
  - v5 Q6-QAT (NRP3, 17.66 MB)
"""
import shutil
import sys
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ru_engine_native import NativeRussianEngine
from train.bench_double import samples as double_samples
from train.bench_quality import samples as quality_samples

ENG = ROOT / "engine"
PRO = ROOT / "pro"
LIVE_PRO = ENG / "ru_phrase_pro.bin"


def zip_size_mb(p: Path) -> float:
    tmp = PRO / f"_tmp_{p.stem}.zip"
    with zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        zf.write(p, "ru_phrase_pro.bin")
    mb = tmp.stat().st_size / 1048576.0
    tmp.unlink(missing_ok=True)
    return mb


def eval_model(label: str, bin_path: Path):
    shutil.copy2(bin_path, LIVE_PRO)
    t_load = time.perf_counter()
    ru = NativeRussianEngine(ENG)
    ru.set_options(eyo=False, grammar=True, multi_word=True)
    assert ru.set_pro_mode(True), f"Failed to load {bin_path}"
    load_ms = (time.perf_counter() - t_load) * 1000

    groups = quality_samples(ru)
    ok3 = wr3 = sk3 = 0
    ok_m = wr_m = 0
    for name, rows in groups.items():
        if name == "clean":
            continue
        for ctx, typed, target in rows:
            ru.reset()
            ru.line = (ctx + typed)[-128:]
            fx = ru.on_char(" ")["fix"]
            got = fx["newWord"] if fx else None
            if name == "merged":
                if got == target: ok_m += 1
                elif got is not None: wr_m += 1
            else:
                if got == target: ok3 += 1
                elif got is None: sk3 += 1
                else: wr3 += 1

    dgroups = double_samples(ru, confirm=True)
    okd = wrd = 0
    for _, rows in dgroups.items():
        for pref, typed, word in rows:
            ru.reset()
            ru.line = (pref + typed)[-128:]
            fx = ru.on_char(" ")["fix"]
            got = fx["newWord"] if fx else None
            if got == word: okd += 1
            elif got is not None: wrd += 1

    raw_mb = bin_path.stat().st_size / 1048576.0
    z_mb = zip_size_mb(bin_path)
    print(
        f"{label:<16} | raw={raw_mb:5.2f}MB zip={z_mb:5.2f}MB load={load_ms:4.0f}ms | "
        f"3000: {100*ok3/3000:.2f}% ({ok3}/3000, wr={wr3}, sk={sk3}, prec={100*ok3/max(ok3+wr3,1):.2f}%) | "
        f"merged: {100*ok_m/800:.2f}% ({ok_m}/800, wr={wr_m}) | "
        f"1600dbl: {100*okd/1600:.2f}% ({okd}/1600, prec={100*okd/max(okd+wrd,1):.2f}%)",
        flush=True,
    )


if __name__ == "__main__":
    for lbl, p in [
        ("v5_int8_nrp2", PRO / "ru_phrase_pro_v5_int8.bin"),
        ("v5_m86_nrp3", PRO / "ru_phrase_pro_v5_m86.bin"),
        ("v5_q6_nrp3", PRO / "ru_phrase_pro_v5_q6.bin"),
    ]:
        if p.exists():
            eval_model(lbl, p)
