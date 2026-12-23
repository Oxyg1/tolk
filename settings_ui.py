"""Tolk settings window, custom drawn with Pillow. Same API: SettingsWindow(app).open(root)."""
import ctypes, math, os, threading, time
import tkinter as tk
from PIL import Image, ImageDraw, ImageFilter, ImageTk
from rgb_keyboard_ui import VirtualRGBKeyboard

BG, CARD, CARD2, LINE = '#100c0a', '#1d1714', '#29201b', '#3a2e27'
INK, SOFT, SIG, OK = '#f6f0e8', '#a89b90', '#ff5a2f', '#4ade80'
W, H = 980, 680
PAGES = [('home', 'Обзор'), ('fix', 'Исправления'), ('hint', 'Подсказки'), ('dict', 'Словарь'), ('rgb', 'Подсветка')]
FIX = [('autofix', 'Опечатки', 'Backspace отменяет'), ('layout_switch', 'Раскладка', 'ghbdtn → привет'),
       ('grammar_fix', 'Грамматика', 'что-то, по-моему'), ('eyo_fikator', 'Буква «ё»', '«всё» и «все»'),
       ('guard', 'Защита Enter', 'PIN, пароли, ключи'), ('tone_guard', 'Фильтр грубости', 'придержит резкое'),
       ('app_guard', 'Пауза в коде', 'терминалы и пароли'), ('ru_enabled', 'Русский', 'русские нейросети'),
       ('en_enabled', 'English', 'английская нейросеть')]
SLIDERS = [('pause_ms', 'Пауза до подсказки', 150, 900, 25, 1, 'мс'),
           ('hud_ttl_ms', 'Окно видно', 1.5, 8, .5, 1000, 'с'),
           ('hud_alpha', 'Непрозрачность', 65, 100, 5, .01, '%'),
           ('guard_hold_sec', 'Второй Enter', 1, 8, .5, 1, 'с')]


def font(size, bold=False):
    return ('Segoe UI Semibold' if bold else 'Segoe UI', -size)


class SettingsWindow:
    def __init__(self, app):
        self.app, self._win, self._img = app, None, {}

    # ---------- сглаженные фигуры ----------
    def _shape(self, w, h, r, fill, outline=None):
        key = (w, h, r, fill, outline)
        if key not in self._img:
            im = Image.new('RGBA', (w * 3, h * 3))
            ImageDraw.Draw(im).rounded_rectangle([0, 0, w * 3 - 1, h * 3 - 1], r * 3, fill, outline, 3)
            self._img[key] = ImageTk.PhotoImage(im.resize((w, h), Image.LANCZOS), master=self._win)
        return self._img[key]

    def box(self, x, y, w, h, r=18, fill=CARD, outline=None, **kw):
        return self.c.create_image(x, y, image=self._shape(w, h, r, fill, outline), anchor='nw', **kw)

    def text(self, x, y, s, size=13, color=INK, bold=False, anchor='nw', **kw):
        return self.c.create_text(x, y, text=s, fill=color, font=font(size, bold), anchor=anchor, **kw)

    def hit(self, x, y, w, h, fn):
        self._hits.append((x, y, x + w, y + h, fn))

    def button(self, x, y, w, label, fn, accent=False):
        self.box(x, y, w, 38, 19, SIG if accent else CARD2)
        self.text(x + w / 2, y + 19, label, 13, BG if accent else INK, True, 'center')
        self.hit(x, y, w, 38, fn)

    def toggle(self, x, y, key, fn=None):
        on = self._value(key)
        self.box(x, y, 50, 28, 14, SIG if on else LINE)
        self.box(x + (25 if on else 3), y + 3, 22, 22, 11, INK)
        self.hit(x - 6, y - 6, 62, 40, fn or (lambda: self._flip(key)))

    def tile(self, x, y, w, key, title, desc):
        self.box(x, y, w, 76, 18, CARD, '#5a2d1e' if self._value(key) else None)
        self.text(x + 18, y + 18, title, 15, INK, True)
        self.text(x + 18, y + 43, desc, 12, SOFT)
        self.toggle(x + w - 68, y + 24, key)

    # ---------- окно ----------
    def open(self, root):
        if self._win and self._win.winfo_exists():
            self._win.deiconify()
            self._win.lift()
            self._win.focus_force()
            return
        w = self._win = tk.Toplevel(root)
        self._img = {}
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
            on = ctypes.c_int(1)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(ctypes.windll.user32.GetParent(w.winfo_id()), 20, ctypes.byref(on), 4)
        except Exception:
            pass
        c = self.c = tk.Canvas(w, width=W, height=H, bg=BG, highlightthickness=0)
        c.pack()
        self._bg = self._background()
        self._try = tk.Entry(c, font=font(18), bg=CARD, fg=INK, insertbackground=SIG, relief='flat', highlightthickness=0)
        self._word = tk.Entry(c, font=font(15), bg=CARD, fg=INK, insertbackground=SIG, relief='flat', highlightthickness=0)
        self._word.bind('<Return>', lambda _e: self._add())
        self._kb = VirtualRGBKeyboard(c)
        c.bind('<Button-1>', self._click)
        c.bind('<Motion>', self._hover)
        c.bind('<B1-Motion>', self._slide)
        c.bind('<ButtonRelease-1>', self._release)
        w.bind('<Tab>', self._next_focus)
        w.bind('<space>', self._activate)
        w.bind('<Escape>', lambda _e: w.withdraw())
        self._page, self._drag, self._focus, self._log_on = 'home', None, -1, False
        self._bars = [0.0] * 6
        self._draw()
        self._tick()

    def _background(self):
        im = Image.new('RGB', (W, H), BG)
        d = ImageDraw.Draw(im)
        d.ellipse([560, -300, 1180, 230], fill='#4a1d10')
        d.ellipse([-260, 480, 260, 940], fill='#2b160f')
        return ImageTk.PhotoImage(im.filter(ImageFilter.GaussianBlur(120)), master=self._win)

    def _draw(self):
        c = self.c
        c.delete('all')
        self._hits, self._focus = [], -1
        c.create_image(0, 0, image=self._bg, anchor='nw')
        self.text(30, 26, 'Tolk', 30, INK, True)
        c.create_oval(94, 52, 102, 60, fill=SIG, outline='')
        for i, (key, title) in enumerate(PAGES):
            y, sel = 100 + i * 50, key == self._page
            if sel:
                self.box(16, y, 178, 42, 21, SIG)
            self.text(38, y + 21, title, 14, BG if sel else SOFT, True, 'w')
            self.hit(16, y, 178, 42, lambda k=key: self._go(k))
        self.button(16, H - 156, 178, 'Карточка PNG', self._share_card, True)
        self.button(16, H - 108, 178, 'Папка настроек', self._folder)
        self.button(16, H - 60, 178, 'Выйти из Tolk', self.app.shutdown)
        self.text(228, 26, dict(PAGES)[self._page], 28, INK, True)
        getattr(self, '_p_' + self._page)()

    def _p_home(self):
        on = self._value('enabled')
        self.box(228, 82, 724, 130, 28, CARD)
        self._orb = [self.c.create_oval(0, 0, 0, 0, outline=OK if on else LINE, width=2) for _ in range(3)]
        self.c.create_oval(278, 133, 306, 161, fill=OK if on else SOFT, outline='')
        self.text(350, 112, 'Tolk работает' if on else 'Tolk на паузе', 30, INK, True)
        self.text(352, 160, 'Ctrl+Alt+M включает и выключает из любой программы', 13, SOFT)
        self.toggle(874, 133, 'enabled')
        self._stats = {}
        for i, (key, title) in enumerate([('fixed', 'опечаток'), ('switched', 'раскладок'),
                                          ('completed', 'дополнений'), ('guarded', 'удержано')]):
            x = 228 + i * 183
            self.box(x, 226, 175, 90, 22)
            self._stats[key] = self.text(x + 20, 236, self.app.stats.get(key, 0), 36, SIG, True)
            self.text(x + 20, 284, title, 13, SOFT)
        self.box(228, 330, 724, 190, 28)
        self.text(252, 348, 'Какую букву ждёт нейросеть', 15, INK, True)
        self._bar = []
        for i in range(6):
            x = 262 + i * 112
            self._bar.append((self.c.create_line(x + 30, 480, x + 30, 480, width=44, capstyle='round', fill=SIG),
                              self.text(x + 30, 505, '', 16, INK, True, 'center'),
                              self.text(x + 30, 390, '', 12, SOFT, False, 'center')))
        self.box(228, 534, 724, 58, 29, CARD, LINE)
        self.c.create_window(256, 563, window=self._try, width=668, anchor='w')
        self.text(252, 600, 'Проверьте здесь: ghbdtn, првиет, какдела', 12, SOFT)
        self.button(622, 626, 160, 'Скрыть журнал' if self._log_on else 'Показать журнал', self._toggle_log)
        self.button(792, 626, 160, 'Сбросить контекст', self.app.reset_context_manual)
        self._log = self.text(252, 624, '', 11, SOFT, width=356)

    def _p_fix(self):
        for i, item in enumerate(FIX):
            self.tile(228 + i % 2 * 366, 86 + i // 2 * 88, 358, *item)

    def _p_hint(self):
        pro = getattr(self.app.ru, 'pro_available', False)
        pro_mb = getattr(self.app.ru, 'pro_size_mb', 0.0)
        sz = f'{pro_mb:.1f} МБ' if pro_mb else '23 МБ'
        pro_desc = (f'BPE Pro · {sz} (активна)' if self._value('pro_model') else f'BPE Pro · {sz}') if pro else 'файл не найден'
        for i, item in enumerate([('autocomplete', 'Автодополнение', 'Tab принимает'),
                                  ('multi_word', 'Фразы', 'несколько слов вперёд'),
                                  ('pro_model', 'Модель Pro', pro_desc),
                                  ('hud', 'Всплывающее окно', 'поверх программ')]):
            self.tile(228 + i % 2 * 366, 86 + i // 2 * 88, 358, *item)
        self.box(228, 270, 724, 260, 28)
        for i, (key, title, lo, hi, _step, scale, unit) in enumerate(SLIDERS):
            y = 306 + i * 60
            val = self.app.cfg.get(key, lo * scale) / scale
            k = 440 + 400 * min(1, max(0, (val - lo) / (hi - lo)))
            self.text(252, y, title, 14, INK, True, 'w')
            self.box(440, y - 3, 400, 6, 3, LINE)
            self.box(440, y - 3, max(6, int(k - 440)), 6, 3, SIG)
            self.box(int(k) - 11, y - 11, 22, 22, 11, INK)
            self.text(928, y, f'{val:g} {unit}', 14, SOFT, False, 'e')
        pos = self.app.cfg.get('hud_position', 'caret')
        for i, (val, title) in enumerate([('caret', 'У курсора'), ('top_center', 'Сверху'), ('bottom_right', 'Справа внизу')]):
            self.button(228 + i * 150, 548, 140, title, lambda v=val: self._set('hud_position', v), pos == val)
        self.button(792, 548, 160, 'Показать пример', self.app.preview_hud)

    def _p_dict(self):
        self.tile(228, 86, 358, 'personal_memory', 'Личная память', 'только на этом компьютере')
        self.tile(594, 86, 358, 'autostart', 'Автозапуск', 'вместе с Windows')
        self.text(228, 190, 'Слова, которые Tolk не исправляет', 15, INK, True)
        self.box(228, 222, 574, 48, 24, CARD, LINE)
        self.c.create_window(252, 246, window=self._word, width=524, anchor='w')
        self.button(814, 227, 138, 'Добавить', self._add, True)
        words = self.app.ru.get_user_words()
        x, y = 228, 292
        for word in words[-30:]:
            w = 46 + len(word) * 9
            if x + w > 952:
                x, y = 228, y + 46
            if y + 38 > 604:
                break
            self.button(x, y, w, f'{word}  ×', lambda s=word: self._remove(s))
            x += w + 8
        if not words:
            self.text(228, 298, 'Пока пусто. Добавьте имя или словечко выше.', 13, SOFT)
        self.button(732, 620, 220, 'Очистить личную память', self._clear)

    def _p_rgb(self):
        self.tile(228, 86, 724, 'rgb_enabled', 'RGB-подсветка клавиатуры', 'AJAZZ AK980 (USB / 2.4G напрямую) или OpenRGB')
        self.box(228, 182, 724, 240, 28)
        self.c.create_window(590, 302, window=self._kb)
        self._status = self.text(228, 440, '', 13, SOFT, width=720)
        self.button(228, 474, 160, 'Проверить цвета', self._demo, True)
        self.button(398, 474, 160, 'Подключить',
                    lambda: threading.Thread(target=self.app.rgb.connect_once, daemon=True).start())

    # ---------- действия ----------
    def _value(self, key):
        if key == 'autostart':
            return self.app.is_autostart_enabled()
        if key == 'pro_model' and not getattr(self.app.ru, 'pro_available', False):
            return False
        return bool(self.app.cfg.get(key, True))

    def _set(self, key, val):
        self.app.update_setting(key, val)
        self._draw()

    def _flip(self, key):
        if key == 'pro_model' and not getattr(self.app.ru, 'pro_available', False):
            return
        if key == 'autostart':
            self.app.set_autostart(not self._value(key))
            self._draw()
        else:
            self._set(key, not self._value(key))

    def _hover(self, e):
        over = any(x1 <= e.x <= x2 and y1 <= e.y <= y2 for x1, y1, x2, y2, _ in self._hits)
        if not over and self._page == 'hint' and 425 < e.x < 855:
            over = any(abs(e.y - (306 + i * 60)) < 18 for i in range(len(SLIDERS)))
        self.c.configure(cursor='hand2' if over else '')

    def _go(self, page):
        self._page = page
        self._draw()

    def _click(self, e):
        self.c.focus_set()
        if self._page == 'hint' and 425 < e.x < 855:
            for i, s in enumerate(SLIDERS):
                if abs(e.y - (306 + i * 60)) < 18:
                    self._drag = s
                    return self._slide(e)
        for x1, y1, x2, y2, fn in reversed(self._hits):
            if x1 <= e.x <= x2 and y1 <= e.y <= y2:
                return fn()

    def _slide(self, e):
        if self._drag:
            key, _t, lo, hi, step, scale, _u = self._drag
            v = lo + round(min(1, max(0, (e.x - 440) / 400)) * (hi - lo) / step) * step
            self.app.cfg[key] = round(v * scale, 2) if scale < 1 or key == 'guard_hold_sec' else int(v * scale)
            self._draw()

    def _release(self, _e):
        if self._drag:
            self.app.update_setting(self._drag[0], self.app.cfg[self._drag[0]])
            self._drag = None

    def _next_focus(self, _e):
        self.c.focus_set()
        self._focus = (self._focus + 1) % len(self._hits)
        x1, y1, x2, y2, _fn = self._hits[self._focus]
        self.c.delete('ring')
        self.c.create_rectangle(x1, y1, x2, y2, outline=INK, width=2, tags='ring')
        return 'break'

    def _activate(self, e):
        if e.widget not in (self._try, self._word) and 0 <= self._focus < len(self._hits):
            self._hits[self._focus][4]()

    def _toggle_log(self):
        self._log_on = not self._log_on
        self._draw()

    def _add(self):
        word = self._word.get().strip()
        if word:
            self.app.ru.learn_word(word)
            self._word.delete(0, 'end')
            self._draw()

    def _remove(self, word):
        self.app.ru.remove_user_word(word)
        self._draw()

    def _clear(self):
        self.app.memory.clear()
        self._draw()

    def _folder(self):
        os.startfile(str(getattr(self.app, 'data_dir', self.app.base_dir)))

    def _share_card(self):
        from datetime import datetime
        from pathlib import Path
        from stats_card import render_stats_card
        out_dir = Path(getattr(self.app, 'data_dir', self.app.base_dir)) / 'cards'
        fname = f"tolk-stats-{datetime.now().strftime('%Y%m%d-%H%M%S')}.png"
        label = 'Tolk Pro · Rust AVX2' if getattr(self.app.ru, 'pro_available', False) and self._value('pro_model') else 'Tolk Standard · Rust AVX2'
        saved = render_stats_card(self.app.stats, out_dir / fname, model_label=label)
        if hasattr(self.app, 'recent_events'):
            self.app.recent_events.append(f'Карточка сохранена: {saved.name}')
            self._log_on = True
        try:
            os.startfile(str(saved))
        except Exception:
            pass

    def _demo(self):
        self.app.rgb.set_next_predictions([('а', 64), ('о', 21), ('е', 11)], lang='ru', offering_tab=True)
        self.app.rgb.pulse_guard(1.8)

    # ---------- анимация ----------
    def _tick(self):
        if not self._win or not self._win.winfo_exists():
            return
        if self._win.state() == 'normal':
            if self._page == 'home':
                for i, ring in enumerate(self._orb):
                    p = (time.monotonic() / 2.4 + i / 3) % 1 if self._value('enabled') else i / 3
                    r = 16 + p * 30
                    self.c.itemconfigure(ring, width=max(.3, 2.5 * (1 - p)))
                    self.c.coords(ring, 292 - r, 147 - r, 292 + r, 147 + r)
                for key, item in self._stats.items():
                    self.c.itemconfigure(item, text=self.app.stats.get(key, 0))
                top = getattr(self.app.ru, 'last_top_next', [])[:6]
                for i, (line, ch, pct) in enumerate(self._bar):
                    s, p = top[i] if i < len(top) else ('·', 0)
                    self._bars[i] += (p - self._bars[i]) * .2
                    y = 462 - self._bars[i] * .7
                    self.c.coords(line, 292 + i * 112, 462, 292 + i * 112, y)
                    self.c.itemconfigure(line, state='normal' if p else 'hidden')
                    self.c.itemconfigure(ch, text='␣' if s == ' ' else s)
                    self.c.itemconfigure(pct, text=f'{p}%' if p else '')
                    self.c.coords(pct, 292 + i * 112, y - 36)
                self.c.itemconfigure(
                    self._log,
                    text='\n'.join(s[:46] + ('…' if len(s) > 46 else '') for s in self.app.recent_events[-2:]) if self._log_on else '',
                )
            elif self._page == 'rgb':
                snap = self.app.rgb.snapshot()
                self._kb.update_colors(snap['colors'], snap['labels'])
                self.c.itemconfigure(self._status, text=snap['status'])
        self._win.after(33, self._tick)
