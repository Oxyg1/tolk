"""Tolk Desktop Settings UI — Teenage Engineering / Linear matte hardware aesthetic.
Zero glow, 3x supersampled geometry, crisp vector icons, 60fps dt-damped spring toggles,
animated sidebar rail, zero-flicker sliders, live OP-1 keycap telemetry.
Same public API: SettingsWindow(app).open(root).
"""
import ctypes
import math
import os
import threading
import time
import tkinter as tk
from datetime import datetime
from pathlib import Path
from PIL import Image, ImageDraw, ImageTk

from rgb_keyboard_ui import VirtualRGBKeyboard

# Matte anodized obsidian palette (100% consistent with Tolk landing & brand — zero glow)
BG = '#120F0D'
RAIL = '#171311'
CARD = '#1B1613'
CARD_HOV = '#221C18'
CARD2 = '#251F1B'
CARD2_HOV = '#2E2621'
LINE = '#2B231E'
LINE_HI = '#463931'
INK = '#F2EDE6'
SOFT = '#9A8E83'
DIM = '#6A6058'
SIG = '#F4562F'
SIG_HOV = '#FF6A45'
OK = '#34D399'
DANGER = '#EF4444'

W, H = 1040, 700
RAIL_W = 224
CX = RAIL_W + 32
CW = W - RAIL_W - 64  # 752px content width

PAGES = [
    ('home', 'Обзор', 'Статус, статистика и живая песочница'),
    ('fix', 'Исправления', 'Морфология, раскладка, Enter Guard и языки'),
    ('hint', 'Подсказки', 'Автодополнение, модель Pro и тайминги'),
    ('dict', 'Словарь', 'Исключения, автозапуск и обновления'),
    ('rgb', 'Подсветка', 'Нативный HID для AJAZZ AK980 и OpenRGB'),
]

FIX_GROUPS = [
    ('ВВОД И МОРФОЛОГИЯ', [
        ('autofix', 'Исправление опечаток', 'Backspace мгновенно откатывает правку'),
        ('layout_switch', 'Нейро-раскладка', 'ghbdtn → привет, не трогая код'),
        ('grammar_fix', 'Грамматика и паронимы', 'что-то, по-моему, надеть куртку'),
        ('eyo_fikator', 'Контекстная «ё»', 'отличает «всё хорошо» от «все люди»'),
    ]),
    ('БЕЗОПАСНОСТЬ И ЗАЩИТА', [
        ('guard', 'Enter Guard (секреты)', 'удержит PIN, пароли, sk-proj- и карты'),
        ('tone_guard', 'Фильтр грубости RuGuard', 'придержит резкое сообщение в чат'),
        ('app_guard', 'Автопауза в коде и паролях', 'терминалы, IDE и поля пароля'),
    ]),
    ('ЯЗЫКИ', [
        ('ru_enabled', 'Русский язык', 'RuCore v3 + RuPhrase / Pro v5'),
        ('en_enabled', 'English', 'EnCore v1 + QWERTY-автофикс'),
    ]),
]

SLIDERS = [
    ('pause_ms', 'Пауза до подсказки', 150, 900, 25, 1, 'мс'),
    ('hud_ttl_ms', 'Окно подсказки видно', 1.5, 8.0, 0.5, 1000, 'с'),
    ('hud_alpha', 'Непрозрачность окна', 65, 100, 5, 0.01, '%'),
    ('guard_hold_sec', 'Окно второго Enter', 1.0, 8.0, 0.5, 1, 'с'),
]


SCALE_STEPS = (0.9, 1.0, 1.15, 1.25, 1.4, 1.5, 1.65, 1.75, 2.0)


def _detect_dpi_scale(win: tk.Toplevel) -> tuple[float, float]:
    dpi = 96
    try:
        hwnd = ctypes.windll.user32.GetParent(win.winfo_id()) or win.winfo_id()
        d = ctypes.windll.user32.GetDpiForWindow(hwnd)
        if d >= 72:
            dpi = d
    except Exception:
        try:
            dpi = ctypes.windll.user32.GetDpiForSystem()
        except Exception:
            dpi = 96
    sw = max(800, win.winfo_screenwidth())
    sh = max(600, win.winfo_screenheight())
    max_sc = min(2.25, (sw * 0.92) / W, (sh * 0.90) / H)
    auto_sc = max(0.85, min(max_sc, dpi / 96.0))
    return round(auto_sc, 3), round(max(0.85, max_sc), 3)


def ui_font(size: int, bold: bool = False, mono: bool = False):
    if mono:
        return ('Cascadia Mono SemiBold' if bold else 'Cascadia Mono', -size)
    return ('Segoe UI Semibold' if bold else 'Segoe UI', -size)


def _lerp_hex(c1: str, c2: str, t: float) -> str:
    t = max(0.0, min(1.0, t))
    r1, g1, b1 = int(c1[1:3], 16), int(c1[3:5], 16), int(c1[5:7], 16)
    r2, g2, b2 = int(c2[1:3], 16), int(c2[3:5], 16), int(c2[5:7], 16)
    return f'#{int(r1 + (r2 - r1) * t):02x}{int(g1 + (g2 - g1) * t):02x}{int(b1 + (b2 - b1) * t):02x}'


def _render_logo(master, size: int = 24):
    im = Image.new('RGBA', (96, 96), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([8, 8, 88, 32], 7, fill=INK)
    d.rounded_rectangle([36, 40, 60, 88], 7, fill=INK)
    d.ellipse([68, 68, 88, 88], fill=SIG)
    return ImageTk.PhotoImage(im.resize((size, size), Image.Resampling.LANCZOS), master=master)


def _render_icon(master, name: str, color: str, size: int = 16):
    im = Image.new('RGBA', (96, 96), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    w = 9
    if name == 'home':
        for rx, ry in ((8, 8), (52, 8), (8, 52), (52, 52)):
            d.rounded_rectangle([rx, ry, rx + 34, ry + 34], 8, outline=color, width=w)
    elif name == 'fix':
        for y, cx in ((22, 36), (48, 66), (74, 42)):
            d.line([(10, y), (86, y)], fill=color, width=8)
            d.ellipse([cx - 10, y - 10, cx + 10, y + 10], fill=color)
    elif name == 'hint':
        d.rounded_rectangle([10, 22, 86, 74], 16, outline=color, width=w)
        d.line([(26, 48), (58, 48)], fill=color, width=w)
        d.line([(46, 36), (60, 48), (46, 60)], fill=color, width=8)
    elif name == 'dict':
        d.rounded_rectangle([16, 10, 80, 86], 12, outline=color, width=w)
        d.line([(32, 32), (64, 32)], fill=color, width=8)
        d.line([(32, 50), (64, 50)], fill=color, width=8)
        d.line([(32, 68), (50, 68)], fill=color, width=8)
    elif name == 'rgb':
        d.rounded_rectangle([8, 20, 88, 76], 14, outline=color, width=w)
        for rx in (22, 40, 58):
            d.rectangle([rx, 34, rx + 12, 46], fill=color)
        d.rectangle([28, 56, 68, 64], fill=color)
    elif name == 'card':
        d.rounded_rectangle([8, 18, 88, 78], 14, outline=color, width=w)
        d.ellipse([22, 32, 36, 46], fill=color)
        d.line([(22, 66), (44, 46), (60, 58), (76, 40)], fill=color, width=8)
    elif name == 'folder':
        d.polygon([(10, 22), (38, 22), (46, 32), (86, 32), (86, 76), (10, 76)], outline=color, width=w)
    elif name == 'power':
        d.arc([18, 22, 78, 82], -55, 235, fill=color, width=w)
        d.line([(48, 12), (48, 44)], fill=color, width=w)
    elif name == 'update':
        d.arc([14, 14, 82, 82], 35, 315, fill=color, width=w)
        d.polygon([(82, 14), (82, 40), (58, 34)], fill=color)
    return ImageTk.PhotoImage(im.resize((size, size), Image.Resampling.LANCZOS), master=master)


class SettingsWindow:
    def __init__(self, app):
        self.app = app
        self._win = None
        self._img: dict = {}
        self._icons: dict = {}
        self._scale: float = 1.0
        self._auto_scale: float = 1.0
        self._max_scale: float = 2.0

    def _s(self, v: float) -> int:
        return int(round(v * self._scale))

    def _sw(self, v: float) -> int:
        return max(1, int(round(v * self._scale)))

    def _font(self, size: float, bold: bool = False, mono: bool = False):
        return ui_font(max(9, int(round(size * self._scale))), bold, mono)

    def _shape(self, w: float, h: float, r: float, fill: str, outline: str | None = None, width: float = 1):
        pw, ph = self._sw(w), self._sw(h)
        pr = max(0, self._s(r))
        pbw = self._sw(width) if outline else 0
        key = (pw, ph, pr, fill, outline, pbw)
        if key not in self._img:
            s = 2 if max(pw, ph) > 420 else 3
            im = Image.new('RGBA', (pw * s, ph * s), (0, 0, 0, 0))
            ImageDraw.Draw(im).rounded_rectangle(
                [0, 0, pw * s - 1, ph * s - 1], pr * s, fill=fill, outline=outline, width=pbw * s if outline else 0
            )
            self._img[key] = ImageTk.PhotoImage(im.resize((pw, ph), Image.Resampling.LANCZOS), master=self._win)
        return self._img[key]

    def _icon(self, name: str, color: str, size: float = 16):
        ps = self._sw(size)
        k = (name, color, ps)
        if k not in self._icons:
            self._icons[k] = _render_icon(self._win, name, color, ps)
        return self._icons[k]

    def box(self, x, y, w, h, r=14, fill=CARD, outline=LINE, width=1, **kw):
        return self.c.create_image(self._s(x), self._s(y), image=self._shape(w, h, r, fill, outline, width), anchor='nw', **kw)

    def text(self, x, y, s, size=13, color=INK, bold=False, mono=False, anchor='nw', **kw):
        if 'width' in kw:
            kw = dict(kw)
            kw['width'] = self._s(kw['width'])
        return self.c.create_text(self._s(x), self._s(y), text=s, fill=color, font=self._font(size, bold, mono), anchor=anchor, **kw)

    def dot(self, x, y, d, color):
        return self.box(x, y, d, d, d / 2, color, None)

    def rect(self, x1, y1, x2, y2, **kw):
        if 'width' in kw and kw['width']:
            kw = dict(kw)
            kw['width'] = self._sw(kw['width'])
        return self.c.create_rectangle(self._s(x1), self._s(y1), self._s(x2), self._s(y2), **kw)

    def line(self, x1, y1, x2, y2, **kw):
        if 'width' in kw and kw['width']:
            kw = dict(kw)
            kw['width'] = self._sw(kw['width'])
        return self.c.create_line(self._s(x1), self._s(y1), self._s(x2), self._s(y2), **kw)

    def oval(self, x1, y1, x2, y2, **kw):
        if 'width' in kw and kw['width']:
            kw = dict(kw)
            kw['width'] = self._sw(kw['width'])
        return self.c.create_oval(self._s(x1), self._s(y1), self._s(x2), self._s(y2), **kw)

    def icon_at(self, x, y, name, color, size=16, anchor='w'):
        return self.c.create_image(self._s(x), self._s(y), image=self._icon(name, color, size), anchor=anchor)

    def embed(self, x, y, window, width=None, anchor='center'):
        kw = {'window': window, 'anchor': anchor}
        if width is not None:
            kw['width'] = self._s(width)
        return self.c.create_window(self._s(x), self._s(y), **kw)

    def _bind_placeholder(self, entry: tk.Entry, text: str):
        entry._ph = text
        entry._ph_on = True
        entry.delete(0, 'end')
        entry.insert(0, text)
        entry.configure(fg=DIM)

        def on_in(_e):
            if getattr(entry, '_ph_on', False):
                entry.delete(0, 'end')
                entry.configure(fg=INK)
                entry._ph_on = False

        def on_out(_e):
            if not entry.get():
                entry.insert(0, text)
                entry.configure(fg=DIM)
                entry._ph_on = True

        entry.bind('<FocusIn>', on_in)
        entry.bind('<FocusOut>', on_out)

    def _add_hit(self, x, y, w, h, fn, on_hover=None):
        self._hits.append((x, y, x + w, y + h, fn, on_hover))

    def button(self, x, y, w, h, label, fn, variant='secondary', icon=None, font_size=13, mono=False):
        if variant == 'primary':
            bg0, bg1, brd0, brd1, fg0, fg1 = SIG, SIG_HOV, None, None, BG, BG
        elif variant == 'ghost':
            bg0, bg1, brd0, brd1, fg0, fg1 = RAIL, CARD_HOV, None, None, SOFT, INK
        elif variant == 'danger':
            bg0, bg1, brd0, brd1, fg0, fg1 = CARD, '#2A1715', '#3A2320', '#6E2B26', SOFT, '#FCA5A5'
        elif variant == 'active':
            bg0, bg1, brd0, brd1, fg0, fg1 = CARD2, CARD2_HOV, SIG, SIG, INK, INK
        else:
            bg0, bg1, brd0, brd1, fg0, fg1 = CARD2, CARD2_HOV, LINE, LINE_HI, INK, INK
        r = min(10, h / 2)
        img_id = self.box(x, y, w, h, r, bg0, brd0)
        ic_id = None
        if icon:
            ic_id = self.icon_at(x + 14, y + h / 2, icon, fg0, 15, anchor='w')
            txt_id = self.text(x + 38, y + h / 2, label, font_size, fg0, True, mono=mono, anchor='w')
        else:
            txt_id = self.text(x + w / 2, y + h / 2, label, font_size, fg0, True, mono=mono, anchor='center')

        def hov(state: bool):
            self.c.itemconfigure(img_id, image=self._shape(w, h, r, bg1 if state else bg0, brd1 if state else brd0))
            self.c.itemconfigure(txt_id, fill=fg1 if state else fg0)
            if ic_id:
                self.c.itemconfigure(ic_id, image=self._icon(icon, fg1 if state else fg0, 15))

        self._add_hit(x, y, w, h, fn, hov)
        return img_id, txt_id

    def toggle(self, x, y, key, accent_col=SIG, fn=None, tile_info=None):
        on = self._value(key)
        p = self._tog_anim.get(key, 1.0 if on else 0.0)
        self._tog_anim[key] = p
        tr_col = _lerp_hex('#312822', accent_col, p)
        tr_id = self.box(x, y, 44, 24, 12, tr_col, None)
        kx = x + 3 + p * 20.0
        kn_id = self.box(kx, y + 3, 18, 18, 9, INK, None)
        self._toggles.append({
            'key': key, 'x': x, 'y': y, 'tr': tr_id, 'kn': kn_id,
            'col': accent_col, 'tile': tile_info,
        })
        self._add_hit(x - 6, y - 6, 56, 36, fn or (lambda k=key: self._flip(k)))

    def tile(self, x, y, w, h, key, title, desc, accent_col=SIG):
        on = self._value(key)
        brd = '#4B2E24' if (on and accent_col == SIG) else ('#214A3B' if (on and accent_col == OK) else LINE)
        bg_id = self.box(x, y, w, h, 14, CARD, brd)
        self.text(x + 16, y + 13, title, 14.5, INK, True)
        self.text(x + 16, y + 37, desc, 12.5, SOFT)
        self.toggle(x + w - 60, y + (h - 24) / 2, key, accent_col, tile_info=(bg_id, w, h))

        def hov(state: bool):
            now_on = self._value(key)
            b_idle = '#4B2E24' if (now_on and accent_col == SIG) else ('#214A3B' if (now_on and accent_col == OK) else LINE)
            self.c.itemconfigure(bg_id, image=self._shape(w, h, 14, CARD_HOV if state else CARD, LINE_HI if state else b_idle))

        self._add_hit(x, y, w - 68, h, lambda k=key: self._flip(k), hov)

    def _apply_scale(self, new_scale: float, save_val: float | None = None):
        sc = round(max(0.85, min(self._max_scale, new_scale)), 3)
        if save_val is not None:
            self.app.update_setting('ui_scale', save_val)
        if abs(sc - self._scale) < 0.005:
            return
        w = self._win
        old_pw, old_ph = self._s(W), self._s(H)
        cx_win = w.winfo_x() + old_pw // 2
        cy_win = w.winfo_y() + old_ph // 2
        self._scale = sc
        pw, ph = self._s(W), self._s(H)
        sw, sh = w.winfo_screenwidth(), w.winfo_screenheight()
        px = max(0, min(sw - pw, cx_win - pw // 2))
        py = max(0, min(sh - ph, cy_win - ph // 2))
        w.geometry(f'{pw}x{ph}+{px}+{py}')
        self.c.configure(width=pw, height=ph)
        self._img.clear()
        self._icons.clear()
        self._logo = _render_logo(w, self._sw(24))
        self._try.configure(font=self._font(15))
        self._word.configure(font=self._font(14))
        if getattr(self, '_kb', None) is not None:
            self._kb.destroy()
        self._kb = VirtualRGBKeyboard(self.c, width=704, height=212, scale=self._scale)
        self._draw()

    def _step_scale(self, direction: int):
        steps = [s for s in SCALE_STEPS if s <= self._max_scale + 0.01]
        if not steps:
            return
        if direction > 0:
            nxt = next((s for s in steps if s > self._scale + 0.02), steps[-1])
        else:
            nxt = next((s for s in reversed(steps) if s < self._scale - 0.02), steps[0])
        self._apply_scale(nxt, save_val=nxt)

    def _reset_scale(self):
        self._apply_scale(self._auto_scale, save_val=0)

    def open(self, root):
        if self._win and self._win.winfo_exists():
            self._win.deiconify()
            self._win.lift()
            self._win.focus_force()
            return
        w = self._win = tk.Toplevel(root)
        w.withdraw()
        self._img, self._icons = {}, {}
        w.title('Tolk')
        w.resizable(False, False)
        w.protocol('WM_DELETE_WINDOW', w.withdraw)
        try:
            w.iconbitmap(str(self.app.icon_path))
        except Exception:
            pass
        w.update_idletasks()
        self._auto_scale, self._max_scale = _detect_dpi_scale(w)
        saved = float(self.app.cfg.get('ui_scale', 0) or 0)
        self._scale = round(max(0.85, min(self._max_scale, saved)), 3) if saved > 0 else self._auto_scale
        pw, ph = self._s(W), self._s(H)
        px = max(0, (w.winfo_screenwidth() - pw) // 2)
        py = max(0, (w.winfo_screenheight() - ph) // 2)
        w.geometry(f'{pw}x{ph}+{px}+{py}')
        try:
            hwnd = ctypes.windll.user32.GetParent(w.winfo_id())
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(ctypes.c_int(1)), 4)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(ctypes.c_int(2)), 4)
        except Exception:
            pass
        c = self.c = tk.Canvas(w, width=pw, height=ph, bg=BG, highlightthickness=0)
        c.pack()
        self._logo = _render_logo(w, self._sw(24))
        self._try = tk.Entry(c, font=self._font(15), bg='#161210', fg=INK, insertbackground=SIG, relief='flat', highlightthickness=0)
        self._bind_placeholder(self._try, 'Попробуйте напечатать здесь: ghbdtn, првиет, какдела...')
        self._word = tk.Entry(c, font=self._font(14), bg='#161210', fg=INK, insertbackground=SIG, relief='flat', highlightthickness=0)
        self._bind_placeholder(self._word, 'Например: нейрослоп, лендинг, вайбкодинг...')
        self._word.bind('<Return>', lambda _e: self._add())
        self._kb = VirtualRGBKeyboard(c, width=704, height=212, scale=self._scale)
        c.bind('<Button-1>', self._click)
        c.bind('<Motion>', self._hover)
        c.bind('<Leave>', self._leave)
        c.bind('<B1-Motion>', self._slide)
        c.bind('<ButtonRelease-1>', self._release)
        w.bind('<Tab>', self._next_focus)
        w.bind('<space>', self._activate)
        w.bind('<Escape>', lambda _e: w.withdraw())
        for seq in ('<Control-plus>', '<Control-equal>', '<Control-KP_Add>'):
            w.bind(seq, lambda _e: self._step_scale(1))
        for seq in ('<Control-minus>', '<Control-KP_Subtract>'):
            w.bind(seq, lambda _e: self._step_scale(-1))
        for seq in ('<Control-0>', '<Control-KP_0>'):
            w.bind(seq, lambda _e: self._reset_scale())

        self._page = 'home'
        self._drag = None
        self._focus = -1
        self._hov_idx = -1
        self._log_on = False
        self._bars = [0.0] * 6
        self._tog_anim: dict[str, float] = {}
        self._nav_y = 104.0
        self._upd_key = None
        self._last_t = time.monotonic()
        self._draw()
        w.deiconify()
        self._tick()

    def _draw(self):
        c = self.c
        c.delete('all')
        self._hits, self._toggles, self._sliders_ui = [], [], []
        self._focus, self._hov_idx = -1, -1

        # Clean two-zone matte surface (zero glow blobs!)
        self.rect(0, 0, RAIL_W, H, fill=RAIL, outline='')
        self.line(RAIL_W, 0, RAIL_W, H, fill=LINE, width=1)

        # Brand mark + model/privacy telemetry badge
        c.create_image(self._s(24), self._s(24), image=self._logo, anchor='nw')
        self.text(58, 22, 'TOLK', 19, INK, True)
        pro = getattr(self.app.ru, 'pro_available', False) and self._value('pro_model')
        sub = 'Pro v5 Q6 · 0 Б в сеть' if pro else 'Standard · 0 Б в сеть'
        self.dot(24, 62, 8, OK)
        self.text(38, 57, sub, 11.5, SOFT, mono=True)
        self.line(20, 86, RAIL_W - 20, 86, fill=LINE, width=1)

        # Smooth sliding active sidebar rail pill (stays behind tab labels/icons)
        hov_bgs: dict[str, int] = {}
        for i, (key, _title, _sub) in enumerate(PAGES):
            if key != self._page:
                y = 104 + i * 48
                hov_bgs[key] = self.box(14, y, RAIL_W - 28, 40, 10, CARD_HOV, None, state='hidden')
        self._nav_pill = self.box(14, self._nav_y, RAIL_W - 28, 40, 10, CARD2, LINE_HI)
        self._nav_bar = self.rect(14, self._nav_y + 9, 17, self._nav_y + 31, fill=SIG, outline='')

        for i, (key, title, _sub) in enumerate(PAGES):
            y = 104 + i * 48
            sel = (key == self._page)
            ic_id = self.icon_at(30, y + 20, key, INK if sel else SOFT, 16, anchor='w')
            tx_id = self.text(56, y + 20, title, 14.5, INK if sel else SOFT, sel, anchor='w')
            if not sel:
                bg_id = hov_bgs[key]
                def hov(st: bool, bid=bg_id, iid=ic_id, tid=tx_id, k=key):
                    c.itemconfigure(bid, state='normal' if st else 'hidden')
                    c.itemconfigure(iid, image=self._icon(k, INK if st else SOFT, 16))
                    c.itemconfigure(tid, fill=INK if st else SOFT)
                self._add_hit(14, y, RAIL_W - 28, 40, lambda k=key: self._go(k), hov)
            else:
                self._add_hit(14, y, RAIL_W - 28, 40, lambda k=key: self._go(k))

        # Zero-telemetry manual update card (strictly opt-in / on click)
        upd = self.app.updater.snapshot() if hasattr(self.app, 'updater') else {'version': '1.2.0', 'state': 'idle', 'latest_tag': '', 'message': ''}
        u_st, u_ver, u_tag, u_msg = upd['state'], upd['version'], upd['latest_tag'], upd['message']
        self._upd_key = (u_st, u_tag, u_msg)
        u_brd = '#4B2E24' if u_st == 'available' else ('#214A3B' if u_st == 'up_to_date' else LINE)
        self.box(14, 406, RAIL_W - 28, 74, 12, CARD, u_brd)
        u_dot_col = SIG if u_st in ('available', 'checking', 'downloading', 'verifying', 'launching') else (OK if u_st == 'up_to_date' else (DANGER if u_st == 'error' else DIM))
        u_txt_col = INK if u_st in ('available', 'downloading', 'verifying', 'launching') else (OK if u_st == 'up_to_date' else SOFT)
        u_title = u_msg if u_msg else f'v{u_ver} · 0 Б в сеть'
        self.dot(24, 419, 8, u_dot_col)
        self._upd_lbl = self.text(38, 423, u_title, 11, u_txt_col, u_st in ('available', 'up_to_date'), mono=True, anchor='w')
        if u_st == 'available':
            _, self._upd_btn_txt = self.button(22, 440, RAIL_W - 44, 30, f'Обновить ({u_tag})', self.app.install_update, 'primary', font_size=12)
        elif u_st in ('checking', 'downloading', 'verifying', 'launching'):
            _, self._upd_btn_txt = self.button(22, 440, RAIL_W - 44, 30, u_msg or 'Подождите...', lambda: None, 'secondary', font_size=11.5)
        else:
            _, self._upd_btn_txt = self.button(22, 440, RAIL_W - 44, 30, 'Проверить обновления', self.app.check_updates_manual, 'secondary', font_size=12)

        # Matte HiDPI scale control (auto DPI by default, +/- or click % to reset)
        self.text(18, H - 188, 'МАСШТАБ', 10.5, DIM, True, mono=True, anchor='w')
        self.button(106, H - 201, 26, 26, '−', lambda: self._step_scale(-1), 'secondary', font_size=13, mono=True)
        pct_lbl = f'{int(round(self._scale * 100))}%'
        self.button(134, H - 201, 48, 26, pct_lbl, self._reset_scale, 'secondary', font_size=11.5, mono=True)
        self.button(184, H - 201, 26, 26, '+', lambda: self._step_scale(1), 'secondary', font_size=13, mono=True)

        # Bottom quiet utility rail
        self.line(20, H - 156, RAIL_W - 20, H - 156, fill=LINE, width=1)
        self.button(14, H - 142, RAIL_W - 28, 36, 'Карточка PNG', self._share_card, 'ghost', 'card')
        self.button(14, H - 98, RAIL_W - 28, 36, 'Папка настроек', self._folder, 'ghost', 'folder')
        self.button(14, H - 54, RAIL_W - 28, 36, 'Выйти из Tolk', self.app.shutdown, 'danger', 'power')

        # Right content header bar
        _k, p_title, p_sub = next(p for p in PAGES if p[0] == self._page)
        self.text(CX, 20, p_title, 25, INK, True)
        self._page_sub = self.text(CX, 53, p_sub, 13, SOFT)
        self._last_saved_str = ''
        on = self._value('enabled')
        st_lbl = 'АКТИВЕН · AVX2' if on else 'НА ПАУЗЕ'
        self.box(W - 32 - 162, 26, 162, 32, 16, CARD, '#214A3B' if on else LINE)
        self.dot(W - 32 - 146, 38, 8, OK if on else DIM)
        self.text(W - 32 - 130, 42, st_lbl, 11.5, OK if on else SOFT, True, mono=True, anchor='w')
        self._add_hit(W - 32 - 162, 26, 162, 32, lambda: self._flip('enabled'))
        self.line(CX, 82, W - 32, 82, fill=LINE, width=1)
        getattr(self, '_p_' + self._page)()

    # ---------- Страница 1: Обзор ----------
    def _p_home(self):
        on = self._value('enabled')
        # Master status strip (matte card, crisp hairline ring, zero glow)
        self.box(CX, 98, CW, 92, 16, CARD, '#214A3B' if on else LINE)
        self._orb_ring = self.oval(CX + 26, 130, CX + 54, 158, outline=OK if on else LINE_HI, width=1)
        self.dot(CX + 32, 136, 16, OK if on else DIM)
        self.text(CX + 68, 117, 'Tolk активен и работает локально' if on else 'Tolk на паузе', 18.5, INK, True)
        self.text(CX + 68, 149, 'Быстрое включение / пауза в любой программе:', 12.5, SOFT)
        kx = CX + 374
        for cap, w_cap in (('Ctrl', 38), ('Alt', 32), ('M', 26)):
            self.box(kx, 146, w_cap, 22, 6, CARD2, LINE_HI)
            self.text(kx + w_cap / 2, 157, cap, 11.5, INK, True, mono=True, anchor='center')
            kx += w_cap + 6
        self.toggle(CX + CW - 64, 132, 'enabled', accent_col=OK)

        # 4 Swiss Metric Ledger Cards
        self._stats = {}
        metrics = [
            ('fixed', 'ОПЕЧАТОК', SIG),
            ('switched', 'РАСКЛАДОК', INK),
            ('completed', 'ФРАЗ ПО TAB', OK),
            ('guarded', 'ENTER GUARD', SIG),
        ]
        mw = (CW - 36) // 4
        for i, (key, title, col) in enumerate(metrics):
            x = CX + i * (mw + 12)
            self.box(x, 206, mw, 86, 14, CARD, LINE)
            self.dot(x + 16, 221, 7, col)
            self.text(x + 30, 217, title, 11, SOFT, True, mono=True)
            val_s = f"{int(self.app.stats.get(key, 0)):,}".replace(',', ' ')
            self._stats[key] = self.text(x + 16, 240, val_s, 30, INK, True, mono=True)

        # Live OP-1 Keycap Probability Telemetry Panel
        self.box(CX, 308, CW, 184, 16, CARD, LINE)
        self.text(CX + 20, 324, 'ПРОГНОЗ СЛЕДУЮЩЕЙ КЛАВИШИ', 11.5, SOFT, True, mono=True)
        self._lat_lbl = self.text(CX + CW - 20, 324, '0 Б в сеть · AVX2', 11.5, OK, True, mono=True, anchor='ne')
        self._bar = []
        col_w = (CW - 40) // 6
        for i in range(6):
            cx = CX + 20 + i * col_w + col_w // 2
            self.box(cx - 10, 366, 20, 72, 6, '#14100E', LINE)
            bar_id = self.rect(cx - 7, 435, cx + 7, 435, fill=SIG if i == 0 else '#C45335', outline='')
            pct_id = self.text(cx, 353, '', 11.5, INK if i == 0 else SOFT, True, mono=True, anchor='center')
            self.box(cx - 17, 446, 34, 32, 8, CARD2, LINE_HI if i == 0 else LINE)
            ch_id = self.text(cx, 462, '·', 14.5, INK, True, anchor='center')
            self._bar.append((bar_id, ch_id, pct_id, cx))

        # Live interactive sandbox input + footer controls
        self.box(CX, 508, CW, 52, 12, '#161210', LINE_HI)
        self.embed(CX + 18, 534, self._try, width=CW - 36, anchor='w')
        self.text(CX + 4, 570, 'Попробуйте здесь: ghbdtn · првиет · какдела · он не знае тгде · sk-proj-1234567890123456', 12.5, SOFT)
        self.button(CX + CW - 318, 602, 152, 36, 'Скрыть журнал' if self._log_on else 'Показать журнал', self._toggle_log)
        self.button(CX + CW - 156, 602, 156, 36, 'Сбросить контекст', self.app.reset_context_manual)
        self._log = self.text(CX + 4, 600, '', 11.5, SOFT, mono=True, width=410)

    # ---------- Страница 2: Исправления ----------
    def _p_fix(self):
        y = 98
        tw = (CW - 14) // 2  # 369px
        for grp_title, items in FIX_GROUPS:
            self.text(CX + 2, y, grp_title, 11.5, DIM, True, mono=True)
            y += 22
            for idx, (key, title, desc) in enumerate(items):
                col = idx % 2
                row = idx // 2
                self.tile(CX + col * (tw + 14), y + row * 74, tw, 64, key, title, desc)
            rows = (len(items) + 1) // 2
            y += rows * 74 + 14

    # ---------- Страница 3: Подсказки ----------
    def _p_hint(self):
        c = self.c
        tw = (CW - 14) // 2
        pro = getattr(self.app.ru, 'pro_available', False)
        pro_mb = getattr(self.app.ru, 'pro_size_mb', 0.0)
        sz = f'{pro_mb:.1f} МБ' if pro_mb else '17.7 МБ'
        pi = self.app.pro_installer.snapshot() if getattr(self.app, 'pro_installer', None) else {}
        pro_desc = (
            (f'BPE v5 Q6 · {sz} (активна)' if self._value('pro_model') else f'BPE v5 Q6 · {sz}')
            if pro else (pi.get('message') or 'Нажмите, чтобы установить (16.4 МБ с GitHub)')
        )
        tiles = [
            ('autocomplete', 'Автодополнение', 'Tab вставляет предложенное слово', OK),
            ('multi_word', 'Фразы на 2–3 слова', 'нейросеть предсказывает продолжение', SIG),
            ('pro_model', 'Модель Tolk Pro v5', pro_desc, OK),
            ('hud', 'Всплывающее окно HUD', 'показывает подсказку поверх окон', SIG),
        ]
        for i, (key, title, desc, col) in enumerate(tiles):
            self.tile(CX + (i % 2) * (tw + 14), 98 + (i // 2) * 76, tw, 66, key, title, desc, col)

        # Unified zero-flicker sliders panel
        self.box(CX, 266, CW, 246, 16, CARD, LINE)
        self.text(CX + 20, 282, 'ТАЙМИНГИ И ПОВЕДЕНИЕ', 11.5, DIM, True, mono=True)
        sx0, sw = CX + 220, 412
        for i, spec in enumerate(SLIDERS):
            key, title, lo, hi, _step, scale, unit = spec
            y = 326 + i * 50
            val = self.app.cfg.get(key, lo * scale) / scale
            frac = min(1.0, max(0.0, (val - lo) / (hi - lo)))
            kx = sx0 + frac * sw
            self.text(CX + 20, y, title, 13.5, INK, True, anchor='w')
            self.box(sx0, y - 3, sw, 6, 3, '#2D241F', None)
            fill_id = self.rect(sx0, y - 3, max(sx0 + 4, kx), y + 3, fill=SIG, outline='')
            knob_id = self.box(kx - 9, y - 9, 18, 18, 9, INK, '#120F0D')
            val_id = self.text(CX + CW - 20, y, f'{val:g} {unit}', 13.5, SOFT, True, mono=True, anchor='e')
            self._sliders_ui.append({
                'spec': spec, 'y': y, 'x0': sx0, 'w': sw,
                'fill': fill_id, 'knob': knob_id, 'val': val_id,
            })

        # Bottom segmented position control + preview button
        self.text(CX + 2, 530, 'ПОЗИЦИЯ ОКНА ПОДСКАЗКИ', 11.5, DIM, True, mono=True)
        seg_w = 432
        self.box(CX, 552, seg_w, 40, 12, '#161210', LINE)
        pos = self.app.cfg.get('hud_position', 'caret')
        opts = [('caret', 'У курсора'), ('top_center', 'Сверху'), ('bottom_right', 'Справа внизу')]
        bw = (seg_w - 8) // 3
        for i, (val, title) in enumerate(opts):
            bx = CX + 4 + i * bw
            sel = (pos == val)
            if sel:
                self.box(bx, 556, bw, 32, 9, CARD2, LINE_HI)
                self.text(bx + bw / 2, 572, title, 12.5, INK, True, anchor='center')
                self._add_hit(bx, 556, bw, 32, lambda v=val: self._set('hud_position', v))
            else:
                bg_id = self.box(bx, 556, bw, 32, 9, '#161210', None)
                tx_id = self.text(bx + bw / 2, 572, title, 12.5, SOFT, False, anchor='center')
                def hov(st: bool, bid=bg_id, tid=tx_id):
                    c.itemconfigure(bid, image=self._shape(bw, 32, 9, CARD_HOV if st else '#161210', None))
                    c.itemconfigure(tid, fill=INK if st else SOFT)
                self._add_hit(bx, 556, bw, 32, lambda v=val: self._set('hud_position', v), hov)
        self.button(CX + CW - 172, 552, 172, 40, 'Показать пример', self.app.preview_hud, 'primary')

    # ---------- Страница 4: Словарь ----------
    def _p_dict(self):
        tw = (CW - 14) // 2
        self.tile(CX, 98, tw, 66, 'personal_memory', 'Личная память', 'хранится только на этом ПК', OK)
        self.tile(CX + tw + 14, 98, tw, 66, 'autostart', 'Автозапуск с Windows', 'тихий старт в трее при входе', SIG)
        self.tile(CX, 176, tw, 62, 'auto_check_updates', 'Автообновления GitHub', 'выкл по умолчанию · 0 байт в сеть', OK)
        self.tile(CX + tw + 14, 176, tw, 62, 'debug_log_to_disk', 'Лог на диск (debug.log)', 'выкл по умолчанию · только в RAM', SIG)

        words = self.app.ru.get_user_words()
        self.text(CX + 2, 256, f'ИСКЛЮЧЕНИЯ ИЗ АВТОФИКСА ({len(words)})', 11.5, DIM, True, mono=True)
        self.box(CX, 278, CW - 146, 44, 12, '#161210', LINE_HI)
        self.embed(CX + 16, 300, self._word, width=CW - 178, anchor='w')
        self.button(CX + CW - 134, 278, 134, 44, '+ Добавить', self._add, 'primary')

        # Bounded matte word chips tray
        self.box(CX, 336, CW, 256, 16, CARD, LINE)
        x, y = CX + 18, 354
        for word in words[-42:]:
            w = max(78, 46 + int(len(word) * 8.5))
            if x + w > CX + CW - 18:
                x, y = CX + 18, y + 40
            if y + 32 > 580:
                break
            self.button(x, y, w, 32, f'{word}  ×', lambda s=word: self._remove(s))
            x += w + 8
        if not words:
            self.text(CX + 20, 358, 'Пока пусто. Добавьте имя, бренд или сленговое слово выше — Tolk не будет его исправлять.', 13.5, SOFT, width=CW - 40)
        self.button(CX + CW - 216, 608, 216, 38, 'Очистить личную память', self._clear, 'danger')

    # ---------- Страница 5: Подсветка ----------
    def _p_rgb(self):
        self.tile(CX, 98, CW, 66, 'rgb_enabled', 'Живая поклавишная подсветка', 'AJAZZ AK980 (USB / 2.4G напрямую без OpenRGB) или OpenRGB SDK', OK)
        self.box(CX, 182, CW, 246, 16, '#14100E', LINE)
        self.embed(CX + CW // 2, 305, self._kb)

        # Clean hardware status bar + controls
        self.box(CX, 444, CW, 56, 14, CARD, LINE)
        self._rgb_dot = self.dot(CX + 18, 468, 8, DIM)
        self._status = self.text(CX + 38, 472, 'Поиск клавиатуры...', 13.5, SOFT, anchor='w', width=CW - 56)
        self.button(CX, 518, 168, 40, 'Проверить цвета', self._demo, 'primary')
        self.button(CX + 180, 518, 168, 40, 'Переподключить',
                    lambda: threading.Thread(target=self.app.rgb.connect_once, daemon=True).start())
        self.text(CX, 578, 'По USB (0C45:8009): ~15–20 мс (RAM). По 2.4G (0C45:FEFE): ~40–55 мс (RAM diff, без износа Flash). При выходе возвращается ваш режим.', 12.5, DIM, width=CW)

    # ---------- Действия и интерактивность ----------
    def _value(self, key: str) -> bool:
        if key == 'autostart':
            return self.app.is_autostart_enabled()
        if key == 'pro_model' and not getattr(self.app.ru, 'pro_available', False):
            if hasattr(self.app, 'install_pro_model'):
                self.app.install_pro_model()
                self._draw()
            return False
        default = False if key in ('auto_check_updates', 'debug_log_to_disk') else True
        return bool(self.app.cfg.get(key, default))

    def _set(self, key: str, val):
        self.app.update_setting(key, val)
        self._draw()

    def _flip(self, key: str):
        if key == 'pro_model' and not getattr(self.app.ru, 'pro_available', False):
            if hasattr(self.app, 'install_pro_model'):
                self.app.install_pro_model()
                self._draw()
            return
        if key == 'autostart':
            self.app.set_autostart(not self._value(key))
            return
        self.app.update_setting(key, not self._value(key))
        # Redraw only if header/global status badge changes; otherwise let toggle animate smoothly in-place!
        if key in ('enabled', 'pro_model'):
            self._draw()

    def _find_hit(self, x: float, y: float) -> int:
        for idx in range(len(self._hits) - 1, -1, -1):
            x1, y1, x2, y2, _fn, _hov = self._hits[idx]
            if x1 <= x <= x2 and y1 <= y <= y2:
                return idx
        return -1

    def _hover(self, e):
        lx, ly = e.x / self._scale, e.y / self._scale
        idx = self._find_hit(lx, ly)
        if idx != self._hov_idx:
            if 0 <= self._hov_idx < len(self._hits) and self._hits[self._hov_idx][5]:
                self._hits[self._hov_idx][5](False)
            self._hov_idx = idx
            if 0 <= idx < len(self._hits) and self._hits[idx][5]:
                self._hits[idx][5](True)
        over_slider = any(
            s['x0'] - 14 <= lx <= s['x0'] + s['w'] + 14 and abs(ly - s['y']) <= 16
            for s in self._sliders_ui
        )
        self.c.configure(cursor='hand2' if (idx >= 0 or over_slider) else '')

    def _leave(self, _e):
        if 0 <= self._hov_idx < len(self._hits) and self._hits[self._hov_idx][5]:
            self._hits[self._hov_idx][5](False)
        self._hov_idx = -1
        self.c.configure(cursor='')

    def _go(self, page: str):
        if page == self._page:
            return
        self._page = page
        self._draw()

    def _click(self, e):
        self.c.focus_set()
        lx, ly = e.x / self._scale, e.y / self._scale
        for s in self._sliders_ui:
            if s['x0'] - 14 <= lx <= s['x0'] + s['w'] + 14 and abs(ly - s['y']) <= 16:
                self._drag = s
                return self._slide(e)
        idx = self._find_hit(lx, ly)
        if idx >= 0:
            self._hits[idx][4]()

    def _slide(self, e):
        if not self._drag:
            return
        s = self._drag
        key, _t, lo, hi, step, scale, unit = s['spec']
        lx = e.x / self._scale
        frac = min(1.0, max(0.0, (lx - s['x0']) / s['w']))
        v = lo + round(frac * (hi - lo) / step) * step
        v = min(hi, max(lo, round(v, 4)))
        self.app.cfg[key] = round(v * scale, 2) if scale < 1 or key == 'guard_hold_sec' else int(round(v * scale))
        kx = s['x0'] + ((v - lo) / (hi - lo)) * s['w']
        self.c.coords(s['fill'], self._s(s['x0']), self._s(s['y'] - 3), self._s(max(s['x0'] + 4, kx)), self._s(s['y'] + 3))
        self.c.coords(s['knob'], self._s(kx - 9), self._s(s['y'] - 9))
        self.c.itemconfigure(s['val'], text=f'{v:g} {unit}')

    def _release(self, _e):
        if self._drag:
            key = self._drag['spec'][0]
            self.app.update_setting(key, self.app.cfg[key])
            self._drag = None

    def _next_focus(self, _e):
        if not self._hits:
            return 'break'
        self.c.focus_set()
        self._focus = (self._focus + 1) % len(self._hits)
        x1, y1, x2, y2, _fn, _hov = self._hits[self._focus]
        self.c.delete('ring')
        self.rect(x1, y1, x2, y2, outline=INK, width=1, tags='ring')
        return 'break'

    def _activate(self, e):
        if e.widget not in (self._try, self._word) and 0 <= self._focus < len(self._hits):
            self._hits[self._focus][4]()

    def _toggle_log(self):
        self._log_on = not self._log_on
        self._draw()

    def _add(self):
        if getattr(self._word, '_ph_on', False):
            return
        word = self._word.get().strip()
        if word:
            self.app.ru.learn_word(word)
            self._word.delete(0, 'end')
            self._draw()

    def _remove(self, word: str):
        self.app.ru.remove_user_word(word)
        self._draw()

    def _clear(self):
        self.app.memory.clear()
        self._draw()

    def _folder(self):
        os.startfile(str(getattr(self.app, 'data_dir', self.app.base_dir)))

    def _share_card(self):
        from stats_card import estimate_saved, format_saved_time, render_stats_card
        out_dir = Path(getattr(self.app, 'data_dir', self.app.base_dir)) / 'cards'
        fname = f"tolk-stats-{datetime.now().strftime('%Y%m%d-%H%M%S')}.png"
        label = 'Tolk Pro v5 · Rust AVX2' if getattr(self.app.ru, 'pro_available', False) and self._value('pro_model') else 'Tolk Standard · Rust AVX2'
        saved = render_stats_card(self.app.stats, out_dir / fname, model_label=label)
        if hasattr(self.app, 'recent_events'):
            self.app.recent_events.append(f'Карточка сохранена: {saved.name}')
            self._log_on = True
            if self._page == 'home':
                self._draw()
        try:
            os.startfile(str(saved))
        except Exception:
            pass

    def _demo(self):
        self.app.rgb.set_next_predictions([('а', 64), ('о', 21), ('е', 11)], lang='ru', offering_tab=True)
        self.app.rgb.pulse_guard(1.8)

    # ---------- 60fps dt-анимация ----------
    def _tick(self):
        if not self._win or not self._win.winfo_exists():
            return
        now = time.monotonic()
        dt = min(0.05, max(0.004, now - self._last_t))
        self._last_t = now
        if self._win.state() == 'normal':
            # 1. Smooth sliding sidebar active indicator pill
            target_idx = next((i for i, p in enumerate(PAGES) if p[0] == self._page), 0)
            target_y = 104.0 + target_idx * 48.0
            if abs(self._nav_y - target_y) > 0.2:
                self._nav_y += (target_y - self._nav_y) * (1.0 - math.exp(-18.0 * dt))
                if abs(self._nav_y - target_y) <= 0.2:
                    self._nav_y = target_y
                self.c.coords(self._nav_pill, self._s(14), self._s(self._nav_y))
                self.c.coords(self._nav_bar, self._s(14), self._s(self._nav_y + 9), self._s(17), self._s(self._nav_y + 31))

            # 2. Spring-sliding toggle switches (in-place, zero full redraw!)
            for tg in self._toggles:
                key = tg['key']
                on_now = self._value(key)
                tgt = 1.0 if on_now else 0.0
                cur = self._tog_anim.get(key, tgt)
                if abs(cur - tgt) > 0.004:
                    cur += (tgt - cur) * (1.0 - math.exp(-19.0 * dt))
                    if abs(cur - tgt) <= 0.004:
                        cur = tgt
                    self._tog_anim[key] = cur
                    col = _lerp_hex('#312822', tg['col'], cur)
                    self.c.itemconfigure(tg['tr'], image=self._shape(44, 24, 12, col, None))
                    self.c.coords(tg['kn'], self._s(tg['x'] + 3 + cur * 20.0), self._s(tg['y'] + 3))
                    if tg.get('tile') and cur == tgt:
                        bg_id, tw, th = tg['tile']
                        brd = '#4B2E24' if (on_now and tg['col'] == SIG) else ('#214A3B' if (on_now and tg['col'] == OK) else LINE)
                        self.c.itemconfigure(bg_id, image=self._shape(tw, th, 14, CARD, brd))

            # 2b. Live updater status watcher (zero redraws unless state changes)
            if hasattr(self.app, 'updater'):
                upd = self.app.updater.snapshot()
                ukey = (upd['state'], upd['latest_tag'], upd['message'])
                if ukey != self._upd_key:
                    old_st = self._upd_key[0] if self._upd_key else None
                    old_tag = self._upd_key[1] if self._upd_key else None
                    self._upd_key = ukey
                    if upd['state'] != old_st or upd['latest_tag'] != old_tag:
                        self._draw()
                        self._win.after(16, self._tick)
                        return
                    if getattr(self, '_upd_lbl', None):
                        self.c.itemconfigure(self._upd_lbl, text=upd['message'])
                    if getattr(self, '_upd_btn_txt', None):
                        self.c.itemconfigure(self._upd_btn_txt, text=upd['message'])

            # 3. Page-specific live updates
            if self._page == 'home':
                on = self._value('enabled')
                p = (now * 0.55) % 1.0 if on else 0.0
                r = 10.0 + p * 12.0
                self.c.coords(self._orb_ring, self._s(CX + 40 - r), self._s(144 - r), self._s(CX + 40 + r), self._s(144 + r))
                self.c.itemconfigure(self._orb_ring, outline=_lerp_hex(OK, CARD, p) if on else LINE)
                for key, item in self._stats.items():
                    self.c.itemconfigure(item, text=f"{int(self.app.stats.get(key, 0)):,}".replace(',', ' '))
                sec, _keys = estimate_saved(self.app.stats)
                saved_s = f'Статус, статистика и песочница  ·  сэкономлено ~{format_saved_time(sec)}' if sec > 0 else 'Статус, статистика и живая песочница'
                if saved_s != getattr(self, '_last_saved_str', '') and getattr(self, '_page_sub', None):
                    self._last_saved_str = saved_s
                    self.c.itemconfigure(self._page_sub, text=saved_s)
                ms = getattr(self.app.ru, 'last_infer_ms', 0.0)
                if ms > 0:
                    self.c.itemconfigure(self._lat_lbl, text=f'{ms:.2f} мс · 0 Б в сеть')
                top = getattr(self.app.ru, 'last_top_next', [])[:6]
                for i, (bar_id, ch_id, pct_id, cx) in enumerate(self._bar):
                    s, pct = top[i] if i < len(top) else ('·', 0)
                    self._bars[i] += (pct - self._bars[i]) * (1.0 - math.exp(-12.0 * dt))
                    bh = max(0.0, min(66.0, self._bars[i] * 0.66))
                    self.c.coords(bar_id, self._s(cx - 7), self._s(435 - bh), self._s(cx + 7), self._s(435))
                    self.c.itemconfigure(bar_id, state='normal' if bh > 1.0 else 'hidden')
                    self.c.itemconfigure(ch_id, text='␣' if s == ' ' else s)
                    self.c.itemconfigure(pct_id, text=f'{pct}%' if pct else '')
                self.c.itemconfigure(
                    self._log,
                    text='\n'.join(s[:54] + ('…' if len(s) > 54 else '') for s in self.app.recent_events[-2:]) if self._log_on else '',
                )
            elif self._page == 'rgb':
                snap = self.app.rgb.snapshot()
                self._kb.update_colors(snap['colors'], snap['labels'])
                st = snap.get('status', '')
                self.c.itemconfigure(self._status, text=st)
                connected = 'подключено' in st.lower()
                self.c.itemconfigure(self._rgb_dot, image=self._shape(8, 8, 4, OK if connected else SIG, None))
        self._win.after(16, self._tick)
