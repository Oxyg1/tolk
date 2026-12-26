"""Generate a 100% local 1200x630 shareable PNG stats card for Tolk."""
from datetime import datetime
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

BG = (20, 16, 14)
SURFACE = (29, 23, 20)
LINE = (58, 46, 39)
LINE_OK = (36, 74, 58)
INK = (242, 237, 230)
SOFT = (168, 155, 144)
ACCENT = (244, 86, 47)
OK = (52, 211, 153)


def estimate_saved(stats: dict) -> tuple[int, int]:
    """Conservative estimate of time (seconds) and keystrokes saved from retyping.
    1 typo fix ~1.8s / 9 keys (notice + Backspace + retype), 1 layout switch ~3.5s / 14 keys,
    1 Tab completion ~1.5s / 8 keys."""
    fixed = max(0, int(stats.get("fixed", 0)))
    switched = max(0, int(stats.get("switched", 0)))
    completed = max(0, int(stats.get("completed", 0)))
    sec = int(round(fixed * 1.8 + switched * 3.5 + completed * 1.5))
    keys = fixed * 9 + switched * 14 + completed * 8
    return sec, keys


def format_saved_time(sec: int) -> str:
    sec = max(0, int(sec))
    if sec < 60:
        return f"{sec} сек"
    mins, rem = divmod(sec, 60)
    if mins < 60:
        return f"{mins} мин {rem} сек" if rem else f"{mins} мин"
    hrs, rem_m = divmod(mins, 60)
    return f"{hrs} ч {rem_m} мин" if rem_m else f"{hrs} ч"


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

    f_title = _load_font([r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\arialbd.ttf"], 44)
    f_brand = _load_font([r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\arialbd.ttf"], 28)
    f_num = _load_font([r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\consolab.ttf"], 60)
    f_lbl = _load_font([r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\arial.ttf"], 19)
    f_saved = _load_font([r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\arialbd.ttf"], 23)
    f_mono = _load_font([r"C:\Windows\Fonts\consolab.ttf", r"C:\Windows\Fonts\lucon.ttf"], 20)
    f_small = _load_font([r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\arial.ttf"], 18)

    # Subtle outer frame
    d.rounded_rectangle([24, 24, w - 24, h - 24], radius=28, fill=BG, outline=LINE, width=2)

    # Geometric T. brand mark
    mx, my = 66, 58
    d.rounded_rectangle([mx, my, mx + 34, my + 10], radius=3, fill=INK)
    d.rounded_rectangle([mx + 12, my + 13, mx + 22, my + 34], radius=3, fill=INK)
    d.ellipse([mx + 25, my + 25, mx + 34, my + 34], fill=ACCENT)
    d.text((mx + 48, my + 1), "TOLK", fill=INK, font=f_brand)

    # Right pill: 0 bytes sent
    pill_txt = "0 байт отправлено в сеть"
    pw = int(d.textlength(pill_txt, font=f_mono)) + 48
    px = w - 66 - pw
    d.rounded_rectangle([px, 54, w - 66, 98], radius=22, fill=(20, 42, 34), outline=OK, width=2)
    d.ellipse([px + 18, 70, px + 30, 82], fill=OK)
    d.text((px + 38, 65), pill_txt, fill=OK, font=f_mono)

    # Headline
    d.text((66, 126), "Моя статистика локальной нейро-клавиатуры", fill=INK, font=f_title)
    date_str = datetime.now().strftime("%d.%m.%Y")
    since = stats.get("since")
    period = f"с {since} по {date_str}" if (since and since != date_str) else f"Снимок от {date_str}"
    d.text((66, 186), f"{model_label}  ·  {period}", fill=SOFT, font=f_small)

    # 4 metric cards
    items = [
        (int(stats.get("fixed", 0)), "опечаток исправлено", ACCENT),
        (int(stats.get("switched", 0)), "раскладок спасено", INK),
        (int(stats.get("completed", 0)), "фраз по Tab", OK),
        (int(stats.get("guarded", 0)), "секретов удержано", ACCENT),
    ]
    cw, ch, gap = 252, 178, 20
    y0 = 236
    for i, (val, label, col) in enumerate(items):
        x0 = 66 + i * (cw + gap)
        d.rounded_rectangle([x0, y0, x0 + cw, y0 + ch], radius=22, fill=SURFACE, outline=LINE, width=2)
        d.text((x0 + 24, y0 + 26), f"{val:,}".replace(",", " "), fill=col, font=f_num)
        d.text((x0 + 24, y0 + 118), label, fill=SOFT, font=f_lbl)

    # Saved time & keystrokes matte strip
    sec, keys = estimate_saved(stats)
    sy0, sy1 = 434, 492
    d.rounded_rectangle([66, sy0, w - 66, sy1], radius=16, fill=SURFACE, outline=LINE_OK, width=2)
    d.ellipse([90, sy0 + 23, 102, sy0 + 35], fill=OK)
    lbl_left = "Сэкономлено на переписывании:"
    d.text((116, sy0 + 16), lbl_left, fill=SOFT, font=f_lbl)
    lx = 116 + int(d.textlength(lbl_left, font=f_lbl)) + 14
    d.text((lx, sy0 + 13), f"~{format_saved_time(sec)}", fill=OK, font=f_saved)

    keys_str = f"~{keys:,}".replace(",", " ") + " лишних нажатий"
    kw = int(d.textlength(keys_str, font=f_lbl))
    d.text((w - 90 - kw, sy0 + 16), keys_str, fill=SOFT, font=f_lbl)

    # Footer ledger
    d.line([(66, 518), (w - 66, 518)], fill=LINE, width=2)
    d.text((66, 544), "github.com/Oxyg1/tolk", fill=INK, font=f_mono)
    right_ft = "hf.co/spaces/Pulse114/tolk  ·  100% оффлайн на Rust"
    rw = int(d.textlength(right_ft, font=f_small))
    d.text((w - 66 - rw, 546), right_ft, fill=SOFT, font=f_small)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    im.save(out_path, format="PNG", optimize=True)
    return out_path
