"""Live Virtual RGB Mechanical Keyboard Canvas for Settings UI.
Mirrors the exact live LED colors pushed to OpenRGB SDK (top-3 AI predicted keys,
Tab suggestion glow, Enter Guard crimson pulse, Space autofix flash)."""
import tkinter as tk

GROUND = '#17110e'
CARD = '#211915'
KEY_BG = '#241c18'
KEY_EDGE = '#3d312b'
INK = '#efe9e0'
SOFT = '#a69b91'

# Compact 65% layout: list of rows of (key_id, en_label, ru_label, width_u)
KB_ROWS = [
    [('TAB', 'Tab', '', 1.5), ('Q', 'Q', 'Й', 1), ('W', 'W', 'Ц', 1), ('E', 'E', 'У', 1),
     ('R', 'R', 'К', 1), ('T', 'T', 'Е', 1), ('Y', 'Y', 'Н', 1), ('U', 'U', 'Г', 1),
     ('I', 'I', 'Ш', 1), ('O', 'O', 'Щ', 1), ('P', 'P', 'З', 1), ('[', '[', 'Х', 1), (']', ']', 'Ъ', 1)],
    [('CAPS', 'Caps', '', 1.75), ('A', 'A', 'Ф', 1), ('S', 'S', 'Ы', 1), ('D', 'D', 'В', 1),
     ('F', 'F', 'А', 1), ('G', 'G', 'П', 1), ('H', 'H', 'Р', 1), ('J', 'J', 'О', 1),
     ('K', 'K', 'Л', 1), ('L', 'L', 'Д', 1), (';', ';', 'Ж', 1), ("'", "'", 'Э', 1), ('ENTER', 'Enter', '', 1.75)],
    [('LSH', 'Shift', '', 2.25), ('Z', 'Z', 'Я', 1), ('X', 'X', 'Ч', 1), ('C', 'C', 'С', 1),
     ('V', 'V', 'М', 1), ('B', 'B', 'И', 1), ('N', 'N', 'Т', 1), ('M', 'M', 'Ь', 1),
     (',', ',', 'Б', 1), ('.', '.', 'Ю', 1), ('/', '/', '.', 1), ('RSH', 'Shift', '', 2.25)],
    [('CTRL', 'Ctrl', '', 1.5), ('WIN', 'Win', '', 1.25), ('ALT', 'Alt', '', 1.25),
     ('SPACE', 'Space', 'Пробел', 6.5), ('RALT', 'Alt', '', 1.25), ('FN', 'Fn', '', 1.25), ('RCTRL', 'Ctrl', '', 1.5)],
]


def _hex(rgb: tuple[int, int, int]) -> str:
    return f'#{max(0, min(255, rgb[0])):02x}{max(0, min(255, rgb[1])):02x}{max(0, min(255, rgb[2])):02x}'


class VirtualRGBKeyboard(tk.Canvas):
    def __init__(self, parent, width: int = 532, height: int = 166):
        super().__init__(parent, width=width, height=height, bg='#120d0b', highlightthickness=1, highlightbackground='#382c26')
        self._rects: dict[str, tuple[int, int, int, int]] = {}
        self._badges: dict[str, int] = {}
        self._build_keys()

    def _build_keys(self) -> None:
        u = 36
        gap = 3
        y = 10
        for row in KB_ROWS:
            total_w = sum(w * u for *_, w in row) + gap * (len(row) - 1)
            x = (532 - total_w) / 2.0
            for kid, en, ru, wu in row:
                kw = wu * u
                kh = 34
                r_id = self.create_rectangle(x, y, x + kw, y + kh, fill=KEY_BG, outline=KEY_EDGE, width=1)
                t_en = self.create_text(x + 6, y + 8, text=en, fill=SOFT, font=('Segoe UI', 7, 'bold'), anchor='nw')
                t_ru = self.create_text(x + kw - 6, y + kh - 6, text=ru, fill=INK, font=('Segoe UI', 8, 'bold'), anchor='se') if ru else 0
                t_bg = self.create_text(x + kw / 2, y + kh / 2 + 1, text='', fill='#ffffff', font=('Consolas', 7, 'bold'))
                self._rects[kid] = (r_id, t_en, t_ru, t_bg)
                x += kw + gap
            y += 37

    def update_colors(self, colors: dict[str, tuple[int, int, int]], labels: dict[str, str]) -> None:
        for kid, (r_id, t_en, t_ru, t_bg) in self._rects.items():
            rgb = colors.get(kid)
            if rgb:
                col = _hex(rgb)
                edge = _hex((min(255, rgb[0] + 60), min(255, rgb[1] + 60), min(255, rgb[2] + 60)))
                self.itemconfigure(r_id, fill=col, outline=edge, width=2)
                self.itemconfigure(t_en, fill='#ffffff')
                if t_ru:
                    self.itemconfigure(t_ru, fill='#ffffff')
                lbl = labels.get(kid, '')
                self.itemconfigure(t_bg, text=lbl if kid in ('TAB', 'ENTER', 'SPACE') else '')
            else:
                self.itemconfigure(r_id, fill=KEY_BG, outline=KEY_EDGE, width=1)
                self.itemconfigure(t_en, fill=SOFT)
                if t_ru:
                    self.itemconfigure(t_ru, fill=INK)
                self.itemconfigure(t_bg, text='')
