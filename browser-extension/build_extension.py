"""Package zero-permission Chrome/Edge MV3 Tolk extension into release/Tolk-Chrome-Extension.zip."""
import shutil
import zipfile
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
EXT = ROOT / "browser-extension"
OUT_DIR = ROOT / "release" / "Tolk-Chrome-Extension"
OUT_ZIP = ROOT / "release" / "Tolk-Chrome-Extension.zip"

WASM_ASSETS = [
    "tolk.wasm",
    "ru_dict_nat.bin",
    "ru_core_nat.bin",
    "ru_eyo_nat.bin",
    "ru_guard.bin",
    "en_dict_nat.bin",
    "en_core_nat.bin",
]


def draw_icon(size: int, out_png: Path):
    s = size * 4
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, s - 1, s - 1], radius=s // 5, fill=(20, 16, 14, 255))
    pad = int(s * 0.16)
    bar_h = int(s * 0.18)
    d.rounded_rectangle([pad, pad, s - pad, pad + bar_h], radius=bar_h // 4, fill=(242, 237, 230, 255))
    stem_w = int(s * 0.19)
    sx0 = (s - stem_w) // 2
    d.rounded_rectangle([sx0, pad + bar_h + int(s * 0.05), sx0 + stem_w, s - pad], radius=stem_w // 4, fill=(242, 237, 230, 255))
    r = int(s * 0.09)
    cx, cy = s - pad - r, s - pad - r
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(244, 86, 47, 255))
    im.resize((size, size), Image.Resampling.LANCZOS).save(out_png, format="PNG")


def build():
    if OUT_DIR.exists():
        shutil.rmtree(OUT_DIR)
    (OUT_DIR / "assets").mkdir(parents=True, exist_ok=True)
    for f in ("manifest.json", "popup.html", "popup.js", "content-loader.js", "content-core.js"):
        shutil.copy2(EXT / f, OUT_DIR / f)
    shutil.copy2(ROOT / "web-demo" / "engine.js", OUT_DIR / "engine.js")
    for a in WASM_ASSETS:
        shutil.copy2(ROOT / "web-demo" / "assets" / a, OUT_DIR / "assets" / a)
    draw_icon(48, OUT_DIR / "icon-48.png")
    draw_icon(128, OUT_DIR / "icon-128.png")

    if OUT_ZIP.exists():
        OUT_ZIP.unlink()
    with zipfile.ZipFile(OUT_ZIP, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for p in OUT_DIR.rglob("*"):
            if p.is_file():
                zf.write(p, p.relative_to(OUT_DIR))
    print(f"OK Extension built: {OUT_ZIP} ({OUT_ZIP.stat().st_size / 1048576:.2f} MB)")


if __name__ == "__main__":
    build()
