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
    ('dict', 'Словарь', 'Личные исключения и автозапуск Windows'),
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
    s = size * 3
    im = Image.new('RGBA', (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([2 * 3, 2 * 3, 22 * 3, 8 * 3], 5, fill=INK)
    d.rounded_rectangle([9 * 3, 10 * 3, 15 * 3, 22 * 3], 5, fill=INK)
    d.ellipse([17 * 3, 17 * 3, 22 * 3, 22 * 3], fill=SIG)
    return ImageTk.PhotoImage(im.resize((size, size), Image.Resampling.LANCZOS), master=master)


def _render_icon(master, name: str, color: str, size: int = 16):
    s = size * 3
    im = Image.new('RGBA', (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    w = 5
    if name == 'home':
        for rx, ry in ((4, 4), (26, 4), (4, 26), (26, 26)):
            d.rounded_rectangle([rx, ry, rx + 17, ry + 17], 4, outline=color, width=w)
    elif name == 'fix':
        for y, cx in ((11, 18), (24, 33), (37, 21)):
            d.line([(5, y), (43, y)], fill=color, width=4)
            d.ellipse([cx - 5, y - 5, cx + 5, y + 5], fill=color)
    elif name == 'hint':
        d.rounded_rectangle([5, 11, 43, 37], 8, outline=color, width=w)
        d.line([(13, 24), (29, 24)], fill=color, width=w)
        d.line([(23, 18), (30, 24), (23, 30)], fill=color, width=4)
    elif name == 'dict':
        d.rounded_rectangle([8, 5, 40, 43], 6, outline=color, width=w)
        d.line([(16, 16), (32, 16)], fill=color, width=4)
        d.line([(16, 25), (32, 25)], fill=color, width=4)
        d.line([(16, 34), (25, 34)], fill=color, width=4)
    elif name == 'rgb':
        d.rounded_rectangle([4, 10, 44, 38], 7, outline=color, width=w)
        for rx in (11, 20, 29):
            d.rectangle([rx, 17, rx + 6, 23], fill=color)
        d.rectangle([14, 28, 34, 32], fill=color)
    elif name == 'card':
        d.rounded_rectangle([4, 9, 44, 39], 7, outline=color, width=w)
        d.ellipse([11, 16, 18, 23], fill=color)
        d.line([(11, 33), (22, 23), (30, 29), (38, 20)], fill=color, width=4)
    elif name == 'folder':
        d.polygon([(5, 11), (19, 11), (23, 16), (43, 16), (43, 38), (5, 38)], outline=color, width=w)
    elif name == 'power':
        d.arc([9, 11, 39, 41], -55, 235, fill=color, width=w)
        d.line([(24, 6), (24, 22)], fill=color, width=w)
    return ImageTk.PhotoImage(im.resize((size, size), Image.Resampling.LANCZOS), master=master)


class SettingsWindow:
    def __init__(self, app):
        self.app = app
        self._win = None
        self._img: dict = {}
        self._icons: dict = {}

    def _shape(self, w: int, h: int, r: int, fill: str, outline: str | None = None, width: int = 1):
        key = (w, h, r, fill, outline, width)
        if key not in self._img:
            s = 3
            im = Image.new('RGBA', (w * s, h * s), (0, 0, 0, 0))
            ImageDraw.Draw(im).rounded_rectangle(
                [0, 0, w * s - 1, h * s - 1], r * s, fill=fill, outline=outline, width=width * s if outline else 0
            )
            self._img[key] = ImageTk.PhotoImage(im.resize((w, h), Image.Resampling.LANCZOS), master=self._win)
        return self._img[key]

    def _icon(self, name: str, color: str, size: int = 16):
        k = (name, color, size)
        if k not in self._icons:
            self._icons[k] = _render_icon(self._win, name, color, size)
        return self._icons[k]

    def box(self, x, y, w, h, r=14, fill=CARD, outline=LINE, width=1, **kw):
        return self.c.create_image(x, y, image=self._shape(w, h, r, fill, outline, width), anchor='nw', **kw)

    def text(self, x, y, s, size=13, color=INK, bold=False, mono=False, anchor='nw', **kw):
        return self.c.create_text(x, y, text=s, fill=color, font=ui_font(size, bold, mono), anchor=anchor, **kw)

    def dot(self, x, y, d, color):
        return self.box(x, y, d, d, d // 2, color, None)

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

    def button(self, x, y, w, h, label, fn, variant='secondary', icon=None):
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
        r = 10
        img_id = self.box(x, y, w, h, r, bg0, brd0)
        ic_id = None
        if icon:
            ic_id = self.c.create_image(x + 14, y + h // 2, image=self._icon(icon, fg0, 15), anchor='w')
            txt_id = self.text(x + 38, y + h // 2, label, 13, fg0, True, anchor='w')
        else:
            txt_id = self.text(x + w / 2, y + h / 2, label, 13, fg0, True, anchor='center')

        def hov(state: bool):
            self.c.itemconfigure(img_id, image=self._shape(w, h, r, bg1 if state else bg0, brd1 if state else brd0))
            self.c.itemconfigure(txt_id, fill=fg1 if state else fg0)
            if ic_id:
                self.c.itemconfigure(ic_id, image=self._icon(icon, fg1 if state else fg0, 15))

        self._add_hit(x, y, w, h, fn, hov)
        return img_id, txt_id

    def toggle(self, x, y, key, accent_col=SIG, fn=None):
        on = self._value(key)
        p = self._tog_anim.get(key, 1.0 if on else 0.0)
        self._tog_anim[key] = p
        tr_col = _lerp_hex('#312822', accent_col, p)
        tr_id = self.box(x, y, 44, 24, 12, tr_col, None)
        kx = x + 3 + p * 20.0
        kn_id = self.box(int(round(kx)), y + 3, 18, 18, 9, INK, None)
        self._toggles.append({'key': key, 'x': x, 'y': y, 'tr': tr_id, 'kn': kn_id, 'col': accent_col})
        self._add_hit(x - 6, y - 6, 56, 36, fn or (lambda k=key: self._flip(k)))

    def tile(self, x, y, w, h, key, title, desc, accent_col=SIG):
        on = self._value(key)
        brd = '#4B2E24' if (on and accent_col == SIG) else ('#214A3B' if (on and accent_col == OK) else LINE)
        bg_id = self.box(x, y, w, h, 14, CARD, brd)
        self.text(x + 16, y + 14, title, 14, INK, True)
        self.text(x + 16, y + 37, desc, 12, SOFT)
        self.toggle(x + w - 60, y + (h - 24) // 2, key, accent_col)

        def hov(state: bool):
            now_on = self._value(key)
            b_idle = '#4B2E24' if (now_on and accent_col == SIG) else ('#214A3B' if (now_on and accent_col == OK) else LINE)
            self.c.itemconfigure(bg_id, image=self._shape(w, h, 14, CARD_HOV if state else CARD, LINE_HI if state else b_idle))

        self._add_hit(x, y, w - 68, h, lambda k=key: self._flip(k), hov)

    def open(self, root):
        if self._win and self._win.winfo_exists():
            self._win.deiconify()
            self._win.lift()
            self._win.focus_force()
            return
        w = self._win = tk.Toplevel(root)
        self._img, self._icons = {}, {}
        w.title('Tolk')
        w.geometry(f'{W}x{H}')
        w.resizable(False, False)
        w.protocol('WM_DELETE_WINDOW', w.withdraw)
        try:
            w.iconbitmap(str(self.app.icon_path))
        except Exception:
            pass
        try:
            w.update_idletasks()
            hwnd = ctypes.windll.user32.GetParent(w.winfo_id())
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(ctypes.c_int(1)), 4)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(ctypes.c_int(2)), 4)
        except Exception:
            pass
        c = self.c = tk.Canvas(w, width=W, height=H, bg=BG, highlightthickness=0)
        c.pack()
        self._logo = _render_logo(w, 24)
        self._try = tk.Entry(c, font=ui_font(15), bg='#161210', fg=INK, insertbackground=SIG, relief='flat', highlightthickness=0)
        self._bind_placeholder(self._try, 'Попробуйте напечатать здесь: ghbdtn, првиет, какдела...')
        self._word = tk.Entry(c, font=ui_font(14), bg='#161210', fg=INK, insertbackground=SIG, relief='flat', highlightthickness=0)
        self._bind_placeholder(self._word, 'Например: нейрослоп, лендинг, вайбкодинг...')
        self._word.bind('<Return>', lambda _e: self._add())
        self._kb = VirtualRGBKeyboard(c, width=704, height=212)
        c.bind('<Button-1>', self._click)
        c.bind('<Motion>', self._hover)
        c.bind('<Leave>', self._leave)
        c.bind('<B1-Motion>', self._slide)
        c.bind('<ButtonRelease-1>', self._release)
        w.bind('<Tab>', self._next_focus)
        w.bind('<space>', self._activate)
        w.bind('<Escape>', lambda _e: w.withdraw())

        self._page = 'home'
        self._drag = None
        self._focus = -1
        self._hov_idx = -1
        self._log_on = False
        self._bars = [0.0] * 6
        self._tog_anim: dict[str, float] = {}
        self._nav_y = 104.0
        self._last_t = time.monotonic()
        self._draw()
        self._tick()

    def _draw(self):
        c = self.c
        c.delete('all')
        self._hits, self._toggles, self._sliders_ui = [], [], []
        self._focus, self._hov_idx = -1, -1

        # Clean two-zone matte surface (zero glow blobs!)
        c.create_rectangle(0, 0, RAIL_W, H, fill=RAIL, outline='')
        c.create_line(RAIL_W, 0, RAIL_W, H, fill=LINE, width=1)

        # Brand mark + model/privacy telemetry badge
        c.create_image(24, 24, image=self._logo, anchor='nw')
        self.text(58, 22, 'TOLK', 19, INK, True)
        pro = getattr(self.app.ru, 'pro_available', False) and self._value('pro_model')
        sub = 'Pro v5 Q6 · 0 Б в сеть' if pro else 'Standard · 0 Б в сеть'
        self.dot(24, 62, 8, OK)
        self.text(38, 58, sub, 11, SOFT, mono=True)
        c.create_line(20, 86, RAIL_W - 20, 86, fill=LINE, width=1)

        # Smooth sliding active sidebar rail pill
        self._nav_pill = self.box(14, int(round(self._nav_y)), RAIL_W - 28, 40, 10, CARD2, LINE_HI)
        self._nav_bar = c.create_rectangle(14, int(round(self._nav_y)) + 9, 17, int(round(self._nav_y)) + 31, fill=SIG, outline='')

        for i, (key, title, _sub) in enumerate(PAGES):
            y = 104 + i * 48
            sel = (key == self._page)
            bg_id = self.box(14, y, RAIL_W - 28, 40, 10, RAIL, None) if not sel else None
            ic_id = c.create_image(30, y + 20, image=self._icon(key, INK if sel else SOFT, 16), anchor='w')
            tx_id = self.text(56, y + 20, title, 14, INK if sel else SOFT, sel, anchor='w')
            if not sel and bg_id:
                def hov(st: bool, bid=bg_id, iid=ic_id, tid=tx_id, k=key):
                    c.itemconfigure(bid, image=self._shape(RAIL_W - 28, 40, 10, CARD_HOV if st else RAIL, None))
                    c.itemconfigure(iid, image=self._icon(k, INK if st else SOFT, 16))
                    c.itemconfigure(tid, fill=INK if st else SOFT)
                self._add_hit(14, y, RAIL_W - 28, 40, lambda k=key: self._go(k), hov)
            else:
                self._add_hit(14, y, RAIL_W - 28, 40, lambda k=key: self._go(k))
        c.tag_raise(self._nav_pill)
        c.tag_raise(self._nav_bar)
        # Re-raise active nav label/icon above sliding pill
        for i, (key, title, _sub) in enumerate(PAGES):
            if key == self._page:
                y = 104 + i * 48
                c.create_image(30, y + 20, image=self._icon(key, INK, 16), anchor='w')
                self.text(56, y + 20, title, 14, INK, True, anchor='w')

        # Bottom quiet utility rail
        c.create_line(20, H - 156, RAIL_W - 20, H - 156, fill=LINE, width=1)
        self.button(14, H - 142, RAIL_W - 28, 36, 'Карточка PNG', self._share_card, 'ghost', 'card')
        self.button(14, H - 98, RAIL_W - 28, 36, 'Папка настроек', self._folder, 'ghost', 'folder')
        self.button(14, H - 54, RAIL_W - 28, 36, 'Выйти из Tolk', self.app.shutdown, 'danger', 'power')

        # Right content header bar
        _k, p_title, p_sub = next(p for p in PAGES if p[0] == self._page)
        self.text(CX, 22, p_title, 24, INK, True)
        self.text(CX, 54, p_sub, 12, SOFT)
        on = self._value('enabled')
        st_lbl = 'АКТИВЕН · AVX2' if on else 'НА ПАУЗЕ'
        self.box(W - 32 - 150, 26, 150, 32, 16, CARD, '#214A3B' if on else LINE)
        self.dot(W - 32 - 134, 38, 8, OK if on else DIM)
        self.text(W - 32 - 118, 42, st_lbl, 11, OK if on else SOFT, True, mono=True, anchor='w')
        self._add_hit(W - 32 - 150, 26, 150, 32, lambda: self._flip('enabled'))
        c.create_line(CX, 82, W - 32, 82, fill=LINE, width=1)
        getattr(self, '_p_' + self._page)()

    # ---------- Страница 1: Обзор ----------
    def _p_home(self):
        c = self.c
        on = self._value('enabled')
        # Master status strip (matte card, crisp hairline ring, zero glow)
        self.box(CX, 98, CW, 92, 16, CARD, '#214A3B' if on else LINE)
        self._orb_ring = c.create_oval(CX + 26, 130, CX + 54, 158, outline=OK if on else LINE_HI, width=1)
        self.dot(CX + 32, 136, 16, OK if on else DIM)
        self.text(CX + 68, 118, 'Tolk активен и работает локально' if on else 'Tolk на паузе', 18, INK, True)
        self.text(CX + 68, 149, 'Быстрое включение / пауза в любой программе:', 12, SOFT)
        kx = CX + 344
        for cap, w_cap in (('Ctrl', 36), ('Alt', 30), ('M', 24)):
            self.box(kx, 146, w_cap, 22, 6, CARD2, LINE_HI)
            self.text(kx + w_cap / 2, 157, cap, 11, INK, True, mono=True, anchor='center')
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
        mw = (CW - 36) // 4  # 179px each
        for i, (key, title, col) in enumerate(metrics):
            x = CX + i * (mw + 12)
            self.box(x, 206, mw, 86, 14, CARD, LINE)
            self.dot(x + 16, 221, 7, col)
            self.text(x + 30, 217, title, 10, SOFT, True, mono=True)
            val_s = f"{int(self.app.stats.get(key, 0)):,}".replace(',', ' ')
            self._stats[key] = self.text(x + 16, 240, val_s, 30, INK, True, mono=True)

        # Live OP-1 Keycap Probability Telemetry Panel
        self.box(CX, 308, CW, 184, 16, CARD, LINE)
        self.text(CX + 20, 324, 'ПРОГНОЗ СЛЕДУЮЩЕЙ КЛАВИШИ', 11, SOFT, True, mono=True)
        self._lat_lbl = self.text(CX + CW - 20, 324, '0 Б в сеть · AVX2', 11, OK, True, mono=True, anchor='ne')
        self._bar = []
        col_w = (CW - 40) // 6  # 118px slot
        for i in range(6):
            cx = CX + 20 + i * col_w + col_w // 2
            # Vertical matte meter track (height 72px: y=366..438)
            self.box(cx - 10, 366, 20, 72, 6, '#14100E', LINE)
            bar_id = c.create_rectangle(cx - 7, 435, cx + 7, 435, fill=SIG if i == 0 else '#C45335', outline='')
            pct_id = self.text(cx, 353, '', 11, INK if i == 0 else SOFT, True, mono=True, anchor='center')
            # Sculpted mini keycap beneath track
            self.box(cx - 17, 446, 34, 32, 8, CARD2, LINE_HI if i == 0 else LINE)
            ch_id = self.text(cx, 462, '·', 14, INK, True, anchor='center')
            self._bar.append((bar_id, ch_id, pct_id, cx))

        # Live interactive sandbox input + footer controls
        self.box(CX, 508, CW, 52, 12, '#161210', LINE_HI)
        c.create_window(CX + 18, 534, window=self._try, width=CW - 36, anchor='w')
        self.text(CX + 4, 570, 'Попробуйте здесь: ghbdtn · првиет · какдела · он не знае тгде · sk-proj-1234567890123456', 12, SOFT)
        self.button(CX + CW - 318, 602, 152, 36, 'Скрыть журнал' if self._log_on else 'Показать журнал', self._toggle_log)
        self.button(CX + CW - 156, 602, 156, 36, 'Сбросить контекст', self.app.reset_context_manual)
        self._log = self.text(CX + 4, 600, '', 11, SOFT, mono=True, width=410)

    # ---------- Страница 2: Исправления ----------
    def _p_fix(self):
        y = 98
        tw = (CW - 14) // 2  # 369px
        for grp_title, items in FIX_GROUPS:
            self.text(CX + 2, y, grp_title, 11, DIM, True, mono=True)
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
        pro_desc = (f'BPE v5 Q6 · {sz} (активна)' if self._value('pro_model') else f'BPE v5 Q6 · {sz}') if pro else 'файл ru_phrase_pro.bin не найден'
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
        self.text(CX + 20, 282, 'ТАЙМИНГИ И ПОВЕДЕНИЕ', 11, DIM, True, mono=True)
        sx0, sw = CX + 220, 412
        for i, spec in enumerate(SLIDERS):
            key, title, lo, hi, _step, scale, unit = spec
            y = 326 + i * 50
            val = self.app.cfg.get(key, lo * scale) / scale
            frac = min(1.0, max(0.0, (val - lo) / (hi - lo)))
            kx = sx0 + frac * sw
            self.text(CX + 20, y, title, 13, INK, True, anchor='w')
            self.box(sx0, y - 3, sw, 6, 3, '#2D241F', None)
            fill_id = c.create_rectangle(sx0, y - 3, max(sx0 + 4, int(round(kx))), y + 3, fill=SIG, outline='')
            knob_id = self.box(int(round(kx)) - 9, y - 9, 18, 18, 9, INK, '#120F0D')
            val_id = self.text(CX + CW - 20, y, f'{val:g} {unit}', 13, SOFT, True, mono=True, anchor='e')
            self._sliders_ui.append({
                'spec': spec, 'y': y, 'x0': sx0, 'w': sw,
                'fill': fill_id, 'knob': knob_id, 'val': val_id,
            })

        # Bottom segmented position control + preview button
        self.text(CX + 2, 530, 'ПОЗИЦИЯ ОКНА ПОДСКАЗКИ', 11, DIM, True, mono=True)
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
                self.text(bx + bw / 2, 572, title, 12, INK, True, anchor='center')
                self._add_hit(bx, 556, bw, 32, lambda v=val: self._set('hud_position', v))
            else:
                bg_id = self.box(bx, 556, bw, 32, 9, '#161210', None)
                tx_id = self.text(bx + bw / 2, 572, title, 12, SOFT, False, anchor='center')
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

        words = self.app.ru.get_user_words()
        self.text(CX + 2, 184, f'ИСКЛЮЧЕНИЯ ИЗ АВТОФИКСА ({len(words)})', 11, DIM, True, mono=True)
        self.box(CX, 208, CW - 146, 44, 12, '#161210', LINE_HI)
        self.c.create_window(CX + 16, 230, window=self._word, width=CW - 178, anchor='w')
        self.button(CX + CW - 134, 208, 134, 44, '+ Добавить', self._add, 'primary')

        # Bounded matte word chips tray
        self.box(CX, 268, CW, 322, 16, CARD, LINE)
        x, y = CX + 18, 286
        for word in words[-42:]:
            w = max(72, 38 + len(word) * 8)
            if x + w > CX + CW - 18:
                x, y = CX + 18, y + 40
            if y + 32 > 578:
                break
            self.button(x, y, w, 32, f'{word}  ×', lambda s=word: self._remove(s))
            x += w + 8
        if not words:
            self.text(CX + 20, 290, 'Пока пусто. Добавьте имя, бренд или сленговое слово выше — Tolk не будет его исправлять.', 13, SOFT)
        self.button(CX + CW - 216, 608, 216, 38, 'Очистить личную память', self._clear, 'danger')

    # ---------- Страница 5: Подсветка ----------
    def _p_rgb(self):
        self.tile(CX, 98, CW, 66, 'rgb_enabled', 'Живая поклавишная подсветка', 'AJAZZ AK980 (USB / 2.4G напрямую без OpenRGB) или OpenRGB SDK', OK)
        self.box(CX, 182, CW, 246, 16, '#14100E', LINE)
        self.c.create_window(CX + CW // 2, 305, window=self._kb)

        # Clean hardware status bar + controls
        self.box(CX, 444, CW, 56, 14, CARD, LINE)
        self._rgb_dot = self.c.create_oval(CX + 18, 468, CX + 26, 476, fill=DIM, outline='')
        self._status = self.text(CX + 38, 472, 'Поиск клавиатуры...', 13, SOFT, anchor='w', width=CW - 56)
        self.button(CX, 518, 168, 40, 'Проверить цвета', self._demo, 'primary')
        self.button(CX + 180, 518, 168, 40, 'Переподключить',
                    lambda: threading.Thread(target=self.app.rgb.connect_once, daemon=True).start())
        self.text(CX, 578, 'По USB (0C45:8009): ~25–30 мс в реальном времени (RAM). По 2.4G (0C45:FEFE): ~165 мс. При выходе возвращается ваш режим.', 12, DIM, width=CW)

    # ---------- Действия и интерактивность ----------
    def _value(self, key: str) -> bool:
        if key == 'autostart':
            return self.app.is_autostart_enabled()
        if key == 'pro_model' and not getattr(self.app.ru, 'pro_available', False):
            return False
        return bool(self.app.cfg.get(key, True))

    def _set(self, key: str, val):
        self.app.update_setting(key, val)
        self._draw()

    def _flip(self, key: str):
        if key == 'pro_model' and not getattr(self.app.ru, 'pro_available', False):
            return
        if key == 'autostart':
            self.app.set_autostart(not self._value(key))
            return
        self.app.update_setting(key, not self._value(key))
        # Redraw only if header/global status badge changes; otherwise let toggle animate smoothly in-place!
        if key in ('enabled', 'pro_model'):
            self._draw()

    def _find_hit(self, x: int, y: int) -> int:
        for idx in range(len(self._hits) - 1, -1, -1):
            x1, y1, x2, y2, _fn, _hov = self._hits[idx]
            if x1 <= x <= x2 and y1 <= y <= y2:
                return idx
        return -1

    def _hover(self, e):
        idx = self._find_hit(e.x, e.y)
        if idx != self._hov_idx:
            if 0 <= self._hov_idx < len(self._hits) and self._hits[self._hov_idx][5]:
                self._hits[self._hov_idx][5](False)
            self._hov_idx = idx
            if 0 <= idx < len(self._hits) and self._hits[idx][5]:
                self._hits[idx][5](True)
        over_slider = any(
            s['x0'] - 14 <= e.x <= s['x0'] + s['w'] + 14 and abs(e.y - s['y']) <= 16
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
        for s in self._sliders_ui:
            if s['x0'] - 14 <= e.x <= s['x0'] + s['w'] + 14 and abs(e.y - s['y']) <= 16:
                self._drag = s
                return self._slide(e)
        idx = self._find_hit(e.x, e.y)
        if idx >= 0:
            self._hits[idx][4]()

    def _slide(self, e):
        if not self._drag:
            return
        s = self._drag
        key, _t, lo, hi, step, scale, unit = s['spec']
        frac = min(1.0, max(0.0, (e.x - s['x0']) / s['w']))
        v = lo + round(frac * (hi - lo) / step) * step
        v = min(hi, max(lo, round(v, 4)))
        self.app.cfg[key] = round(v * scale, 2) if scale < 1 or key == 'guard_hold_sec' else int(round(v * scale))
        kx = s['x0'] + ((v - lo) / (hi - lo)) * s['w']
        self.c.coords(s['fill'], s['x0'], s['y'] - 3, max(s['x0'] + 4, int(round(kx))), s['y'] + 3)
        self.c.coords(s['knob'], int(round(kx)) - 9, s['y'] - 9)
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
        self.c.create_rectangle(x1, y1, x2, y2, outline=INK, width=1, tags='ring')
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
        from stats_card import render_stats_card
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
                ry = int(round(self._nav_y))
                self.c.coords(self._nav_pill, 14, ry)
                self.c.coords(self._nav_bar, 14, ry + 9, 17, ry + 31)

            # 2. Spring-sliding toggle switches (in-place, zero full redraw!)
            for tg in self._toggles:
                key = tg['key']
                tgt = 1.0 if self._value(key) else 0.0
                cur = self._tog_anim.get(key, tgt)
                if abs(cur - tgt) > 0.004:
                    cur += (tgt - cur) * (1.0 - math.exp(-19.0 * dt))
                    if abs(cur - tgt) <= 0.004:
                        cur = tgt
                    self._tog_anim[key] = cur
                    col = _lerp_hex('#312822', tg['col'], cur)
                    self.c.itemconfigure(tg['tr'], image=self._shape(44, 24, 12, col, None))
                    self.c.coords(tg['kn'], int(round(tg['x'] + 3 + cur * 20.0)), tg['y'] + 3)

            # 3. Page-specific live updates
            if self._page == 'home':
                on = self._value('enabled')
                p = (now * 0.55) % 1.0 if on else 0.0
                r = 10.0 + p * 12.0
                self.c.coords(self._orb_ring, CX + 40 - r, 144 - r, CX + 40 + r, 144 + r)
                self.c.itemconfigure(self._orb_ring, outline=_lerp_hex(OK, CARD, p) if on else LINE)
                for key, item in self._stats.items():
                    self.c.itemconfigure(item, text=f"{int(self.app.stats.get(key, 0)):,}".replace(',', ' '))
                ms = getattr(self.app.ru, 'last_infer_ms', 0.0)
                if ms > 0:
                    self.c.itemconfigure(self._lat_lbl, text=f'{ms:.2f} мс · 0 Б в сеть')
                top = getattr(self.app.ru, 'last_top_next', [])[:6]
                for i, (bar_id, ch_id, pct_id, cx) in enumerate(self._bar):
                    s, pct = top[i] if i < len(top) else ('·', 0)
                    self._bars[i] += (pct - self._bars[i]) * (1.0 - math.exp(-12.0 * dt))
                    bh = max(0.0, min(66.0, self._bars[i] * 0.66))
                    self.c.coords(bar_id, cx - 7, 435 - bh, cx + 7, 435)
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
                self.c.itemconfigure(self._rgb_dot, fill=OK if connected else SIG)
        self._win.after(16, self._tick)
