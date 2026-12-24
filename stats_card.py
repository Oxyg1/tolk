"""Generate a 100% local 1200x630 shareable PNG stats card for Tolk."""
from datetime import datetime
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

BG = (20, 16, 14)
SURFACE = (29, 23, 20)
LINE = (58, 46, 39)
INK = (242, 237, 230)
SOFT = (168, 155, 144)
ACCENT = (244, 86, 47)
OK = (52, 211, 153)


def _load_font(candidates: list[str], size: int):
    for p in candidates:
        fp = Path(p)
        if fp.exists():
            try:
                return ImageFont.truetype(str(fp), size)
            except Exception:
                pass
    return ImageFont.load_default()


def render_stats_card(stats: dict, out_path: Path, model_label: str = "Tolk Pro · Rust AVX2") -> Path:
    w, h = 1200, 630
    im = Image.new("RGB", (w, h), BG)
    d = ImageDraw.Draw(im)

    f_title = _load_font([r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\arialbd.ttf"], 46)
    f_brand = _load_font([r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\arialbd.ttf"], 28)
    f_num = _load_font([r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\consolab.ttf"], 64)
    f_lbl = _load_font([r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\arial.ttf"], 19)
    f_mono = _load_font([r"C:\Windows\Fonts\consolab.ttf", r"C:\Windows\Fonts\lucon.ttf"], 21)
    f_small = _load_font([r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\arial.ttf"], 18)

    # Subtle outer frame
    d.rounded_rectangle([24, 24, w - 24, h - 24], radius=28, fill=BG, outline=LINE, width=2)

    # Geometric T. brand mark
    mx, my = 66, 62
    d.rounded_rectangle([mx, my, mx + 34, my + 10], radius=3, fill=INK)
    d.rounded_rectangle([mx + 12, my + 13, mx + 22, my + 34], radius=3, fill=INK)
    d.ellipse([mx + 25, my + 25, mx + 34, my + 34], fill=ACCENT)
    d.text((mx + 48, my + 1), "TOLK", fill=INK, font=f_brand)

    # Right pill: 0 bytes sent
    pill_txt = "0 байт отправлено в сеть"
    pw = int(d.textlength(pill_txt, font=f_mono)) + 48
    px = w - 66 - pw
    d.rounded_rectangle([px, 58, w - 66, 102], radius=22, fill=(20, 42, 34), outline=OK, width=2)
    d.ellipse([px + 18, 74, px + 30, 86], fill=OK)
    d.text((px + 38, 69), pill_txt, fill=OK, font=f_mono)

    # Headline
    d.text((66, 134), "Моя статистика локальной нейро-клавиатуры", fill=INK, font=f_title)
    date_str = datetime.now().strftime("%d.%m.%Y")
    since = stats.get("since")
    period = f"с {since} по {date_str}" if (since and since != date_str) else f"Снимок от {date_str}"
    d.text((66, 198), f"{model_label}  ·  {period}", fill=SOFT, font=f_small)

    # 4 metric cards
    items = [
        (int(stats.get("fixed", 0)), "опечаток исправлено", ACCENT),
        (int(stats.get("switched", 0)), "раскладок спасено", INK),
        (int(stats.get("completed", 0)), "фраз по Tab", OK),
        (int(stats.get("guarded", 0)), "секретов удержано", ACCENT),
    ]
    cw, ch, gap = 252, 210, 20
    y0 = 258
    for i, (val, label, col) in enumerate(items):
        x0 = 66 + i * (cw + gap)
        d.rounded_rectangle([x0, y0, x0 + cw, y0 + ch], radius=22, fill=SURFACE, outline=LINE, width=2)
        d.text((x0 + 22, y0 + 36), f"{val:,}".replace(",", " "), fill=col, font=f_num)
        d.text((x0 + 22, y0 + 134), label, fill=SOFT, font=f_lbl)

    # Footer ledger
    d.line([(66, 514), (w - 66, 514)], fill=LINE, width=2)
    d.text((66, 540), "github.com/Oxyg1/tolk", fill=INK, font=f_mono)
    right_ft = "hf.co/spaces/Pulse114/tolk  ·  100% оффлайн на Rust"
    rw = int(d.textlength(right_ft, font=f_small))
    d.text((w - 66 - rw, 542), right_ft, fill=SOFT, font=f_small)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    im.save(out_path, format="PNG", optimize=True)
    return out_path
