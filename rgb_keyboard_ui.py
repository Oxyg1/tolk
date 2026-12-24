"""Sculpted Matte 65% Virtual RGB Mechanical Keyboard for Tolk Settings UI.
Native HiDPI-aware (1.0x..2.0x), zero glow, 2x supersampled rounded keycaps with bevel and smooth color damping.
"""
import tkinter as tk
from PIL import Image, ImageDraw, ImageTk

BG_PLATE = '#14100E'
KEY_TOP = (38, 31, 27)
KEY_EDGE = (58, 48, 42)
SKIRT = '#0A0807'
INK = '#F2EDE6'
INK_DARK = '#120F0D'
SOFT = '#9A8E83'

KB_ROWS = [
    [('TAB', 'Tab', '', 2.0), ('Q', 'Q', 'Й', 1), ('W', 'W', 'Ц', 1), ('E', 'E', 'У', 1),
     ('R', 'R', 'К', 1), ('T', 'T', 'Е', 1), ('Y', 'Y', 'Н', 1), ('U', 'U', 'Г', 1),
     ('I', 'I', 'Ш', 1), ('O', 'O', 'Щ', 1), ('P', 'P', 'З', 1), ('[', '[', 'Х', 1), (']', ']', 'Ъ', 1)],
    [('CAPS', 'Caps', '', 1.5), ('A', 'A', 'Ф', 1), ('S', 'S', 'Ы', 1), ('D', 'D', 'В', 1),
     ('F', 'F', 'А', 1), ('G', 'G', 'П', 1), ('H', 'H', 'Р', 1), ('J', 'J', 'О', 1),
     ('K', 'K', 'Л', 1), ('L', 'L', 'Д', 1), (';', ';', 'Ж', 1), ("'", "'", 'Э', 1), ('ENTER', 'Enter', '', 1.5)],
    [('LSH', 'Shift', '', 2.0), ('Z', 'Z', 'Я', 1), ('X', 'X', 'Ч', 1), ('C', 'C', 'С', 1),
     ('V', 'V', 'М', 1), ('B', 'B', 'И', 1), ('N', 'N', 'Т', 1), ('M', 'M', 'Ь', 1),
     (',', ',', 'Б', 1), ('.', '.', 'Ю', 1), ('/', '/', '.', 1), ('RSH', 'Shift', '', 2.0)],
    [('CTRL', 'Ctrl', '', 1.25), ('WIN', 'Win', '', 1.25), ('ALT', 'Alt', '', 1.25),
     ('SPACE', 'Space', 'Пробел', 6.5), ('RALT', 'Alt', '', 1.25), ('FN', 'Fn', '', 1.25), ('RCTRL', 'Ctrl', '', 1.25)],
]


def _cap_photo(master, w: int, h: int, fill_rgb: tuple[int, int, int], edge_rgb: tuple[int, int, int], scale: float, cache: dict):
    qfill = (fill_rgb[0] & 0xFC, fill_rgb[1] & 0xFC, fill_rgb[2] & 0xFC)
    key = (w, h, qfill)
    if key in cache:
        return cache[key]
    s = 2
    skirt_px = max(2, round(3 * scale))
    r = max(5, round(7 * scale)) * s
    bw = max(1, round(scale)) * s
    im = Image.new('RGBA', (w * s, (h + skirt_px) * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, skirt_px * s - s, w * s - 1, (h + skirt_px) * s - 1], r, fill=SKIRT)
    d.rounded_rectangle([0, 0, w * s - 1, h * s - 1], r, fill=qfill + (255,), outline=edge_rgb + (255,), width=bw)
    hi = (min(255, qfill[0] + 24), min(255, qfill[1] + 22), min(255, qfill[2] + 20), 190)
    d.line([(r, bw), (w * s - r, bw)], fill=hi, width=bw)
    photo = ImageTk.PhotoImage(im.resize((w, h + skirt_px), Image.Resampling.LANCZOS), master=master)
    if len(cache) > 480:
        cache.clear()
    cache[key] = photo
    return photo


class VirtualRGBKeyboard(tk.Canvas):
    def __init__(self, parent, width: int = 704, height: int = 212, scale: float = 1.0):
        self._scale = scale
        pw, ph = round(width * scale), round(height * scale)
        super().__init__(parent, width=pw, height=ph, bg=BG_PLATE, highlightthickness=0)
        self._cw, self._ch = pw, ph
        self._cache: dict = {}
        self._keys: dict[str, dict] = {}
        self._build_keys()

    def _build_keys(self) -> None:
        sc = self._scale
        u = 45.0 * sc
        gap = max(3, round(4 * sc))
        kh = round(43 * sc)
        y = round(12 * sc)
        f_ru = ('Segoe UI Semibold', -max(12, round(15 * sc)))
        f_en_sub = ('Cascadia Mono', -max(8, round(10 * sc)))
        f_mod = ('Segoe UI Semibold', -max(10, round(12 * sc)))
        f_bg = ('Cascadia Mono', -max(8, round(10 * sc)), 'bold')
        for row in KB_ROWS:
            total_w = sum(round(w * u) for *_, w in row) + gap * (len(row) - 1)
            x = round((self._cw - total_w) / 2.0)
            for kid, en, ru, wu in row:
                kw = round(wu * u)
                ph = _cap_photo(self, kw, kh, KEY_TOP, KEY_EDGE, sc, self._cache)
                img_id = self.create_image(x, y, image=ph, anchor='nw')
                if ru:
                    t_ru = self.create_text(x + kw * 0.46, y + kh * 0.43, text=ru, fill=INK, font=f_ru)
                    t_en = self.create_text(x + kw - round(6 * sc), y + kh - round(5 * sc), text=en, fill=SOFT, font=f_en_sub, anchor='se')
                else:
                    t_ru = 0
                    t_en = self.create_text(x + kw / 2, y + kh / 2, text=en, fill=SOFT, font=f_mod)
                t_bg = self.create_text(x + kw / 2, y + kh - round(8 * sc), text='', fill=INK_DARK, font=f_bg)
                self._keys[kid] = {
                    'kw': kw, 'kh': kh, 'img': img_id, 'en': t_en, 'ru': t_ru, 'bg': t_bg,
                    'cur': list(KEY_TOP), 'last': KEY_TOP,
                }
                x += kw + gap
            y += kh + gap + max(2, round(2 * sc))

    def update_colors(self, colors: dict[str, tuple[int, int, int]], labels: dict[str, str]) -> None:
        for kid, st in self._keys.items():
            tgt = colors.get(kid) or KEY_TOP
            cur = st['cur']
            cur[0] += (tgt[0] - cur[0]) * 0.28
            cur[1] += (tgt[1] - cur[1]) * 0.28
            cur[2] += (tgt[2] - cur[2]) * 0.28
            rgb = (int(round(cur[0])), int(round(cur[1])), int(round(cur[2])))
            lit = kid in colors and (rgb[0] + rgb[1] + rgb[2]) > 140
            if (rgb[0] & 0xFC, rgb[1] & 0xFC, rgb[2] & 0xFC) != st['last']:
                st['last'] = (rgb[0] & 0xFC, rgb[1] & 0xFC, rgb[2] & 0xFC)
                edge = (min(255, rgb[0] + 42), min(255, rgb[1] + 38), min(255, rgb[2] + 34)) if lit else KEY_EDGE
                ph = _cap_photo(self, st['kw'], st['kh'], rgb, edge, self._scale, self._cache)
                self.itemconfigure(st['img'], image=ph)
            luma = 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]
            fg = INK_DARK if luma > 135 else INK
            sub_fg = '#261C17' if luma > 135 else (INK if lit else SOFT)
            self.itemconfigure(st['en'], fill=sub_fg if st['ru'] else (INK_DARK if luma > 135 else (INK if lit else SOFT)))
            if st['ru']:
                self.itemconfigure(st['ru'], fill=fg)
            lbl = labels.get(kid, '') if kid in ('TAB', 'ENTER', 'SPACE') else ''
            self.itemconfigure(st['bg'], text=lbl, fill=INK_DARK if luma > 135 else INK)
