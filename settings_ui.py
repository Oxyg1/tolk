import ctypes
import os
import tkinter as tk
import webbrowser

from rgb_keyboard_ui import VirtualRGBKeyboard

GROUND = '#17110e'
CARD = '#211915'
CARD_ALT = '#2a201b'
BORDER = '#382c26'
INK = '#efe9e0'
SOFT = '#a69b91'
DIM = '#726860'
SIGNAL = '#f4562f'
SIGNAL_HOVER = '#ff6a45'
OK_GREEN = '#4ade80'


def _apply_dark_titlebar(win: tk.Toplevel) -> None:
    try:
        win.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(win.winfo_id()) or win.winfo_id()
        val = ctypes.c_int(1)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(val), ctypes.sizeof(val))
    except Exception:
        pass


class ToggleSwitch(tk.Canvas):
    def __init__(self, parent, value: bool, command, bg=CARD):
        super().__init__(parent, width=44, height=24, bg=bg, highlightthickness=0, cursor='hand2')
        self._val = bool(value)
        self._cmd = command
        self.bind('<Button-1>', self._click)
        self._draw()

    def set(self, value: bool) -> None:
        self._val = bool(value)
        self._draw()

    def _click(self, _evt=None) -> None:
        self._val = not self._val
        self._draw()
        if self._cmd:
            self._cmd(self._val)

    def _draw(self) -> None:
        self.delete('all')
        track = SIGNAL if self._val else '#3d312b'
        self.create_oval(2, 2, 22, 22, fill=track, outline='')
        self.create_oval(22, 2, 42, 22, fill=track, outline='')
        self.create_rectangle(12, 2, 32, 22, fill=track, outline='')
        kx = 24 if self._val else 5
        self.create_oval(kx, 5, kx + 15, 20, fill=INK, outline='')


def _btn(parent, text: str, command, accent=False, danger=False, padx=12, pady=5) -> tk.Button:
    bg = SIGNAL if accent else ('#3b1c17' if danger else CARD_ALT)
    fg = '#ffffff' if accent else ('#ff8a70' if danger else INK)
    abg = SIGNAL_HOVER if accent else ('#4f251e' if danger else '#362a24')
    return tk.Button(
        parent, text=text, command=command, bg=bg, fg=fg,
        activebackground=abg, activeforeground=fg,
        relief='flat', bd=0, padx=padx, pady=pady,
        font=('Segoe UI', 9, 'bold' if accent else 'normal'), cursor='hand2',
    )


def _card(parent) -> tk.Frame:
    outer = tk.Frame(parent, bg=BORDER, padx=1, pady=1)
    outer.pack(fill='x', pady=(0, 10))
    inner = tk.Frame(outer, bg=CARD, padx=14, pady=12)
    inner.pack(fill='x')
    return inner


def _toggle_row(parent, title: str, desc: str, value: bool, on_change) -> ToggleSwitch:
    row = tk.Frame(parent, bg=CARD)
    row.pack(fill='x', pady=4)
    left = tk.Frame(row, bg=CARD)
    left.pack(side='left', fill='x', expand=True, padx=(0, 12))
    tk.Label(left, text=title, fg=INK, bg=CARD, font=('Segoe UI', 10, 'bold'), anchor='w').pack(fill='x')
    if desc:
        tk.Label(left, text=desc, fg=SOFT, bg=CARD, font=('Segoe UI', 8), anchor='w').pack(fill='x')
    sw = ToggleSwitch(row, value, on_change, bg=CARD)
    sw.pack(side='right', pady=2)
    return sw


def _slider_row(parent, title: str, lo: float, hi: float, step: float, val: float, fmt, on_change):
    row = tk.Frame(parent, bg=CARD)
    row.pack(fill='x', pady=(6, 2))
    top = tk.Frame(row, bg=CARD)
    top.pack(fill='x')
    tk.Label(top, text=title, fg=SOFT, bg=CARD, font=('Segoe UI', 9), anchor='w').pack(side='left')
    val_lbl = tk.Label(top, text=fmt(val), fg=INK, bg=CARD, font=('Consolas', 9, 'bold'))
    val_lbl.pack(side='right')

    def _on_move(raw):
        v = float(raw)
        val_lbl.configure(text=fmt(v))
        on_change(v)

    sc = tk.Scale(
        row, from_=lo, to=hi, resolution=step, orient='horizontal',
        showvalue=False, command=_on_move, bg=CARD, troughcolor='#362a24',
        activebackground=SIGNAL, highlightthickness=0, bd=0, sliderrelief='flat',
        sliderlength=16, width=10,
    )
    sc.set(val)
    sc.pack(fill='x', pady=(2, 0))
    return sc


class SettingsWindow:
    def __init__(self, app):
        self.app = app
        self._win: tk.Toplevel | None = None
        self._tab_frames: dict[str, tk.Frame] = {}
        self._tab_btns: dict[str, tuple[tk.Button, tk.Frame]] = {}
        self._active_tab = 'general'
        self._switches: dict[str, ToggleSwitch] = {}
        self._status_lbl = None
        self._word_list = None
        self._word_entry = None
        self._stat_labels = {}
        self._log_box = None

    def open(self, root: tk.Tk) -> None:
        if self._win and self._win.winfo_exists():
            self._sync_ui()
            self._win.deiconify()
            self._win.lift()
            self._win.focus_force()
            return
        self._build(root)

    def _build(self, root: tk.Tk) -> None:
        win = tk.Toplevel(root)
        self._win = win
        win.title('makes-sense keyboard')
        win.configure(bg=GROUND)
        win.resizable(False, False)
        win.protocol('WM_DELETE_WINDOW', win.withdraw)

        ico = self.app.icon_path
        if ico.exists():
            try:
                win.iconbitmap(str(ico))
            except Exception:
                pass

        # Header
        hdr = tk.Frame(win, bg=GROUND, padx=18, pady=14)
        hdr.pack(fill='x')
        logo = tk.Canvas(hdr, width=28, height=28, bg=GROUND, highlightthickness=0)
        logo.pack(side='left', padx=(0, 10))
        logo.create_rectangle(2, 2, 26, 9, fill=INK, outline='')
        logo.create_rectangle(10, 12, 17, 26, fill=INK, outline='')
        logo.create_oval(19, 19, 26, 26, fill=SIGNAL, outline='')

        title_col = tk.Frame(hdr, bg=GROUND)
        title_col.pack(side='left', fill='x', expand=True)
        app_title = getattr(self.app, 'app_name', 'Tolk')
        win.title(f'{app_title} — нейро-клавиатура')
        tk.Label(title_col, text=f'{app_title}.', fg=INK, bg=GROUND, font=('Segoe UI', 14, 'bold'), anchor='w').pack(fill='x')
        core_s = f'{self.app.ru.lm.size_kb/1024:.1f} MB' if (self.app.ru.lm and self.app.ru.lm.ready and self.app.ru.lm.size_kb >= 1000) else 'OFF'
        phr_s = f' + {self.app.ru.phrase_lm.size_kb/1024:.1f} MB Phrase' if (self.app.ru.phrase_lm and self.app.ru.phrase_lm.ready) else ''
        en_s = f'{self.app.ru.en_lm.size_kb:.0f} KB EnCore' if (getattr(self.app.ru, 'en_lm', None) and self.app.ru.en_lm.ready) else 'EN'
        tk.Label(title_col, text=f'RU: {core_s} Core{phr_s}  ·  EN: {en_s}  ·  100% Rust SIMD', fg=SOFT, bg=GROUND, font=('Consolas', 8), anchor='w').pack(fill='x')

        self._status_lbl = tk.Label(hdr, text='', bg=CARD_ALT, fg=OK_GREEN, font=('Consolas', 8, 'bold'), padx=10, pady=4)
        self._status_lbl.pack(side='right')

        # Tabs strip
        tab_bar = tk.Frame(win, bg=GROUND, padx=18)
        tab_bar.pack(fill='x')
        for key, label in [('general', 'Основные'), ('ai', 'ИИ и язык'), ('hud', 'Интерфейс'), ('rgb', 'RGB'), ('dict', 'Словарь'), ('test', 'Тест и лог')]:
            wrap = tk.Frame(tab_bar, bg=GROUND)
            wrap.pack(side='left', padx=(0, 14))
            b = tk.Button(
                wrap, text=label, command=lambda k=key: self._select_tab(k),
                bg=GROUND, fg=SOFT, activebackground=GROUND, activeforeground=INK,
                relief='flat', bd=0, padx=2, pady=6, font=('Segoe UI', 9, 'bold'), cursor='hand2',
            )
            b.pack()
            line = tk.Frame(wrap, bg=GROUND, height=2)
            line.pack(fill='x')
            self._tab_btns[key] = (b, line)

        tk.Frame(win, bg=BORDER, height=1).pack(fill='x')

        body = tk.Frame(win, bg=GROUND, padx=18, pady=14)
        body.pack(fill='both', expand=True)
        self._build_general(body)
        self._build_ai(body)
        self._build_hud(body)
        self._build_rgb(body)
        self._build_dict(body)
        self._build_test(body)
        self._build_footer(win)

        max_w, max_h = 580, 560
        for k in ('general', 'ai', 'hud', 'rgb', 'dict', 'test'):
            self._select_tab(k)
            win.update_idletasks()
            max_w = max(max_w, win.winfo_reqwidth())
            max_h = max(max_h, win.winfo_reqheight())
        self._select_tab('general')
        self._sync_ui()
        sw, sh = win.winfo_screenwidth(), win.winfo_screenheight()
        w = min(max_w + 16, sw - 80)
        h = min(max_h + 12, sh - 100)
        win.geometry(f'{w}x{h}+{(sw - w) // 2}+{(sh - h) // 2}')
        _apply_dark_titlebar(win)
        self._schedule_refresh()


    def _set_cfg(self, key: str, val) -> None:
        self.app.update_setting(key, val)
        self._sync_header()

    def _build_general(self, parent) -> None:
        f = tk.Frame(parent, bg=GROUND)
        self._tab_frames['general'] = f
        c = self.app.cfg

        c1 = _card(f)
        self._switches['enabled'] = _toggle_row(
            c1, 'Ассистент включён', 'Глобальная пауза в любой программе: Ctrl+Alt+M',
            c['enabled'], lambda v: self._set_cfg('enabled', v),
        )

        c2 = _card(f)
        self._switches['autocomplete'] = _toggle_row(
            c2, 'Автодополнение (Tab)', 'Дописывает слова и целые следующие слова после паузы',
            c['autocomplete'], lambda v: self._set_cfg('autocomplete', v),
        )
        _slider_row(
            c2, 'Задержка перед подсказкой', 150, 900, 25, c.get('pause_ms', 320),
            lambda v: f'{int(v)} мс', lambda v: self._set_cfg('pause_ms', int(v)),
        )
        tk.Frame(c2, bg=BORDER, height=1).pack(fill='x', pady=6)
        self._switches['autofix'] = _toggle_row(
            c2, 'Автоисправление опечаток (Space)', '1–2 ошибки, слитные пробелы, -тся/-ться | Backspace — отмена',
            c['autofix'], lambda v: self._set_cfg('autofix', v),
        )
        self._switches['layout_switch'] = _toggle_row(
            c2, 'Нейро-раскладка (ghbdtn → привет)', 'EN↔RU на лету | Целая строка / выделение: Ctrl+Shift+L или Pause',
            c.get('layout_switch', True), lambda v: self._set_cfg('layout_switch', v),
        )
        tk.Frame(c2, bg=BORDER, height=1).pack(fill='x', pady=6)
        self._switches['guard'] = _toggle_row(
            c2, 'Защита Enter (PIN / пароли / секреты)', 'Удерживает отправку секрета; повторный Enter отправит всё равно',
            c['guard'], lambda v: self._set_cfg('guard', v),
        )
        self._switches['tone_guard'] = _toggle_row(
            c2, 'Фильтр грубости в Enter Guard (RU)', 'Отдельно от секретов — можно отключить для неформальных чатов',
            c.get('tone_guard', True), lambda v: self._set_cfg('tone_guard', v),
        )
        self._switches['app_guard'] = _toggle_row(
            c2, 'Авто-пауза в IDE, терминалах и паролях', 'Не мешает в VS Code, PowerShell, cmd, PyCharm и полях пароля',
            c.get('app_guard', True), lambda v: self._set_cfg('app_guard', v),
        )

    def _build_ai(self, parent) -> None:
        f = tk.Frame(parent, bg=GROUND)
        self._tab_frames['ai'] = f
        c = self.app.cfg

        c1 = _card(f)
        pro_ready = getattr(self.app.ru, 'pro_available', False)
        pro_desc = (
            'Отдельная 8-слойная 24K-BPE модель (~24 МБ, 0% <UNK>, корпус ~800 МБ). Выкл. = лёгкая Standard v3'
            if pro_ready else
            'Не установлена (положи отдельный файл ru_phrase_pro.bin в папку engine/)'
        )
        self._switches['pro_model'] = _toggle_row(
            c1, 'Модель Tolk Pro (BPE v4 · 23.4M)', pro_desc,
            bool(c.get('pro_model', True)) and pro_ready, lambda v: self._set_cfg('pro_model', v),
        )
        tk.Frame(c1, bg=BORDER, height=1).pack(fill='x', pady=6)
        self._switches['multi_word'] = _toggle_row(
            c1, 'Предсказание фраз (2–3 слова вперёд)', 'Дописывает целые фразы по Tab после пробела',
            c.get('multi_word', True), lambda v: self._set_cfg('multi_word', v),
        )
        self._switches['eyo_fikator'] = _toggle_row(
            c1, 'Умный ё-фикатор (еще → ещё, все ↔ всё)', 'Различает «всё хорошо» и «все люди» по контексту',
            c.get('eyo_fikator', True), lambda v: self._set_cfg('eyo_fikator', v),
        )
        self._switches['grammar_fix'] = _toggle_row(
            c1, 'Русская грамматика и дефисы', 'одеть/надеть, компания/кампания, что-то, как-то, по-моему, не был',
            c.get('grammar_fix', True), lambda v: self._set_cfg('grammar_fix', v),
        )

        c2 = _card(f)
        self._switches['ru_enabled'] = _toggle_row(
            c2, 'Русский ИИ (RU · Rust SIMD)', 'RuCore v3 (3.5M) + RuPhrase v3/Pro + Guard + 1.46M слов + правый контекст',
            c.get('ru_enabled', True), lambda v: self._set_cfg('ru_enabled', v),
        )
        self._switches['en_enabled'] = _toggle_row(
            c2, 'Английский ИИ (EN · 100% свой EnCore v1)', '5-слойный SwiGLU+RoPE (545 КБ) + QWERTY автофикс, без Node.js',
            c.get('en_enabled', True), lambda v: self._set_cfg('en_enabled', v),
        )

    def _build_hud(self, parent) -> None:
        f = tk.Frame(parent, bg=GROUND)
        self._tab_frames['hud'] = f
        c = self.app.cfg

        c1 = _card(f)
        self._switches['hud'] = _toggle_row(
            c1, 'Всплывающий HUD', 'Компактное окно подсказок поверх программ (не перехватывает фокус)',
            c['hud'], lambda v: self._set_cfg('hud', v),
        )
        tk.Frame(c1, bg=BORDER, height=1).pack(fill='x', pady=8)
        tk.Label(c1, text='Позиция всплывающего HUD', fg=INK, bg=CARD, font=('Segoe UI', 9, 'bold'), anchor='w').pack(fill='x', pady=(0, 6))
        self._pos_var = tk.StringVar(value=c.get('hud_position', 'caret'))
        for val, lbl in [
            ('caret', 'У текстового курсора (UI Automation, запасной — верх окна)'),
            ('top_center', 'Всегда вверху по центру активного окна'),
            ('bottom_right', 'Всегда в правом нижнем углу экрана'),
        ]:
            rb = tk.Radiobutton(
                c1, text=lbl, value=val, variable=self._pos_var,
                command=lambda v=val: self._set_cfg('hud_position', v),
                bg=CARD, fg=SOFT, selectcolor=GROUND, activebackground=CARD, activeforeground=INK,
                font=('Segoe UI', 9), anchor='w', cursor='hand2',
            )
            rb.pack(fill='x', pady=2)

        tk.Frame(c1, bg=BORDER, height=1).pack(fill='x', pady=8)
        _slider_row(
            c1, 'Длительность показа подсказки', 1.5, 8.0, 0.5, c.get('hud_ttl_ms', 4500) / 1000.0,
            lambda v: f'{v:.1f} сек', lambda v: self._set_cfg('hud_ttl_ms', int(v * 1000)),
        )
        _slider_row(
            c1, 'Прозрачность HUD', 65, 100, 5, int(c.get('hud_alpha', 0.95) * 100),
            lambda v: f'{int(v)}%', lambda v: self._set_cfg('hud_alpha', round(v / 100.0, 2)),
        )
        btn_row = tk.Frame(c1, bg=CARD)
        btn_row.pack(fill='x', pady=(10, 0))
        _btn(btn_row, 'Проверить HUD сейчас', self.app.preview_hud, accent=True).pack(side='left')

        c2 = _card(f)
        self._switches['autostart'] = _toggle_row(
            c2, 'Запускать вместе с Windows', 'Тихий запуск в трей при входе в систему (--minimized)',
            self.app.is_autostart_enabled(), lambda v: self.app.set_autostart(v),
        )

    def _build_rgb(self, parent) -> None:
        f = tk.Frame(parent, bg=GROUND)
        self._tab_frames['rgb'] = f
        c = self.app.cfg

        c1 = _card(f)
        self._switches['rgb_enabled'] = _toggle_row(
            c1, 'Живая RGB-подсветка клавиатуры (OpenRGB SDK)',
            'Подсвечивает топ-3 следующих клавиши (оранжевый), Tab (зелёный), Enter Guard (красный)',
            c.get('rgb_enabled', True), lambda v: self._set_cfg('rgb_enabled', v),
        )
        stat_row = tk.Frame(c1, bg=CARD)
        stat_row.pack(fill='x', pady=(6, 0))
        self._rgb_status_lbl = tk.Label(stat_row, text='Проверка OpenRGB...', fg=SOFT, bg=CARD, font=('Consolas', 8), anchor='w')
        self._rgb_status_lbl.pack(side='left', fill='x', expand=True)
        _btn(stat_row, 'Подключить OpenRGB', self._reconnect_rgb).pack(side='right')

        c2 = _card(f)
        tk.Label(c2, text='Живая RGB-карта клавиш (дублируется на физическую клавиатуру)', fg=INK, bg=CARD, font=('Segoe UI', 9, 'bold'), anchor='w').pack(fill='x', pady=(0, 8))
        self._rgb_kb = VirtualRGBKeyboard(c2)
        self._rgb_kb.pack(pady=(0, 8))
        leg = tk.Frame(c2, bg=CARD)
        leg.pack(fill='x')
        tk.Label(leg, text='● Оранжевый: топ-3 буквы ИИ   ● Зелёный: Tab/Fix   ● Красный: Enter Guard', fg=SOFT, bg=CARD, font=('Segoe UI', 8)).pack(side='left')
        _btn(leg, 'Тест RGB', self._demo_rgb, accent=True, padx=10, pady=3).pack(side='right')

    def _reconnect_rgb(self) -> None:
        if hasattr(self.app, 'rgb'):
            import threading
            threading.Thread(target=self.app.rgb.connect_once, daemon=True).start()

    def _demo_rgb(self) -> None:
        if hasattr(self.app, 'rgb'):
            self.app.rgb.set_next_predictions([('а', 64), ('о', 21), ('е', 11)], lang='ru', offering_tab=True)
            self.app.rgb.pulse_guard(1.8)
            self._refresh_rgb()

    def _refresh_rgb(self) -> None:
        if not hasattr(self, '_rgb_kb') or not hasattr(self.app, 'rgb'):
            return
        snap = self.app.rgb.snapshot()
        self._rgb_kb.update_colors(snap['colors'], snap['labels'])
        col = OK_GREEN if snap['connected'] else SOFT
        self._rgb_status_lbl.configure(text=snap['status'], fg=col)

    def _build_dict(self, parent) -> None:
        f = tk.Frame(parent, bg=GROUND)
        self._tab_frames['dict'] = f
        c1 = _card(f)
        tk.Label(c1, text='Личный словарь исключений (RU)', fg=INK, bg=CARD, font=('Segoe UI', 10, 'bold'), anchor='w').pack(fill='x')
        tk.Label(
            c1, text='Эти слова никогда не исправляются автоматически. Сюда же попадают слова после отмены по Backspace.',
            fg=SOFT, bg=CARD, font=('Segoe UI', 8), anchor='w', wraplength=460, justify='left',
        ).pack(fill='x', pady=(2, 10))

        add_row = tk.Frame(c1, bg=CARD)
        add_row.pack(fill='x', pady=(0, 10))
        self._word_entry = tk.Entry(
            add_row, bg=GROUND, fg=INK, insertbackground=INK,
            relief='flat', font=('Consolas', 10), highlightthickness=1, highlightbackground=BORDER, highlightcolor=SIGNAL,
        )
        self._word_entry.pack(side='left', fill='x', expand=True, ipady=5, padx=(0, 8))
        self._word_entry.bind('<Return>', lambda _e: self._add_word())
        _btn(add_row, 'Добавить', self._add_word, accent=True).pack(side='right')

        list_wrap = tk.Frame(c1, bg=BORDER, padx=1, pady=1)
        list_wrap.pack(fill='both', expand=True)
        self._word_list = tk.Listbox(
            list_wrap, height=8, bg=GROUND, fg=INK, selectbackground=SIGNAL, selectforeground='#ffffff',
            relief='flat', bd=0, font=('Consolas', 10), highlightthickness=0,
        )
        self._word_list.pack(side='left', fill='both', expand=True, padx=4, pady=4)
        sb = tk.Scrollbar(list_wrap, command=self._word_list.yview)
        sb.pack(side='right', fill='y')
        self._word_list.configure(yscrollcommand=sb.set)

        act_row = tk.Frame(c1, bg=CARD)
        act_row.pack(fill='x', pady=(10, 0))
        _btn(act_row, 'Удалить выбранное', self._del_word, danger=True).pack(side='left')
        self._dict_count_lbl = tk.Label(act_row, text='', fg=DIM, bg=CARD, font=('Consolas', 8))
        self._dict_count_lbl.pack(side='right')

        c2 = _card(f)
        self._switches['personal_memory'] = _toggle_row(
            c2, 'Личная адаптивная память (локально)', 'Учит твои слова и связки на этом ПК — не исправляет частые слова',
            self.app.cfg.get('personal_memory', True), lambda v: self._set_cfg('personal_memory', v),
        )
        pm_row = tk.Frame(c2, bg=CARD)
        pm_row.pack(fill='x', pady=(6, 0))
        self._pm_lbl = tk.Label(pm_row, text='', fg=SOFT, bg=CARD, font=('Consolas', 8))
        self._pm_lbl.pack(side='left')
        _btn(pm_row, 'Очистить память', self._clear_memory, danger=True, padx=8, pady=3).pack(side='right')


    def _build_test(self, parent) -> None:
        f = tk.Frame(parent, bg=GROUND)
        self._tab_frames['test'] = f

        stats_row = tk.Frame(f, bg=GROUND)
        stats_row.pack(fill='x', pady=(0, 10))
        for i, (key, label) in enumerate([
            ('completed', 'Tab дополнений'),
            ('fixed', 'Опечаток'),
            ('switched', 'Раскладок'),
            ('guarded', 'Удержано'),
        ]):
            outer = tk.Frame(stats_row, bg=BORDER, padx=1, pady=1)
            outer.pack(side='left', fill='x', expand=True, padx=(0 if i == 0 else 8, 0))
            box = tk.Frame(outer, bg=CARD, padx=10, pady=10)
            box.pack(fill='x')
            val = tk.Label(box, text='0', fg=SIGNAL if key == 'guarded' else INK, bg=CARD, font=('Consolas', 16, 'bold'))
            val.pack(anchor='w')
            tk.Label(box, text=label, fg=SOFT, bg=CARD, font=('Segoe UI', 8)).pack(anchor='w')
            self._stat_labels[key] = val

        c1 = _card(f)
        tk.Label(c1, text='Песочница — проверь нейросеть прямо здесь', fg=INK, bg=CARD, font=('Segoe UI', 10, 'bold'), anchor='w').pack(fill='x')
        tk.Label(
            c1, text='Попробуй: доброе ут (+пауза→Tab), спокойной но, увидимся завт, првиет + пробел, мой пин 4921 → Enter',
            fg=SOFT, bg=CARD, font=('Segoe UI', 8), anchor='w', wraplength=460, justify='left',
        ).pack(fill='x', pady=(2, 6))
        self._neural_lbl = tk.Label(
            c1, text='RU Transformer NEXT: —', fg=SIGNAL, bg=GROUND,
            font=('Consolas', 8, 'bold'), anchor='w', padx=8, pady=4,
        )
        self._neural_lbl.pack(fill='x', pady=(0, 6))
        tb = tk.Text(
            c1, height=4, width=48, bg=GROUND, fg=INK, insertbackground=INK,
            relief='flat', font=('Consolas', 10), padx=8, pady=6,
            highlightthickness=1, highlightbackground=BORDER, highlightcolor=SIGNAL,
        )
        tb.pack(fill='x')

        c2 = _card(f)
        top = tk.Frame(c2, bg=CARD)
        top.pack(fill='x', pady=(0, 6))
        tk.Label(top, text='Последние события', fg=INK, bg=CARD, font=('Segoe UI', 9, 'bold')).pack(side='left')
        _btn(top, 'Сбросить контекст', self.app.reset_context_manual, padx=8, pady=2).pack(side='right')
        self._log_box = tk.Text(
            c2, height=6, width=48, bg=GROUND, fg=SOFT, relief='flat', font=('Consolas', 8),
            padx=8, pady=6, state='disabled', highlightthickness=1, highlightbackground=BORDER,
        )
        self._log_box.pack(fill='x')

    def _build_footer(self, win) -> None:
        tk.Frame(win, bg=BORDER, height=1).pack(fill='x')
        ft = tk.Frame(win, bg=GROUND, padx=18, pady=10)
        ft.pack(fill='x')
        _btn(ft, 'Папка настроек', lambda: os.startfile(str(getattr(self.app, 'data_dir', self.app.base_dir)))).pack(side='left', padx=(0, 6))
        _btn(ft, 'Выйти из программы', self.app.shutdown, danger=True).pack(side='right')
        _btn(ft, 'Свернуть в трей', win.withdraw).pack(side='right', padx=(0, 6))

    def _select_tab(self, key: str) -> None:
        self._active_tab = key
        for k, fr in self._tab_frames.items():
            if k == key:
                fr.pack(fill='both', expand=True)
            else:
                fr.pack_forget()
        for k, (btn, line) in self._tab_btns.items():
            btn.configure(fg=INK if k == key else SOFT)
            line.configure(bg=SIGNAL if k == key else GROUND)
        if key == 'dict':
            self._refresh_dict()
        elif key == 'rgb':
            self._refresh_rgb()
        elif key == 'test':
            self._refresh_stats()

    def _add_word(self) -> None:
        w = self._word_entry.get().strip()
        if not w:
            return
        self.app.ru.learn_word(w)
        self._word_entry.delete(0, 'end')
        self._refresh_dict()

    def _del_word(self) -> None:
        sel = self._word_list.curselection()
        if not sel:
            return
        word = self._word_list.get(sel[0])
        self.app.ru.remove_user_word(word)
        self._refresh_dict()

    def _refresh_dict(self) -> None:
        if not self._word_list:
            return
        self._word_list.delete(0, 'end')
        words = self.app.ru.get_user_words()
        for w in words:
            self._word_list.insert('end', w)
        self._dict_count_lbl.configure(text=f'Всего в словаре: {len(words)}')
        if hasattr(self, '_pm_lbl') and self._pm_lbl and hasattr(self.app, 'memory'):
            w_cnt, b_cnt = self.app.memory.stats()
            self._pm_lbl.configure(text=f'Выучено: {w_cnt} слов · {b_cnt} связок')

    def _clear_memory(self) -> None:
        if hasattr(self.app, 'memory'):
            self.app.memory.clear()
            self._refresh_dict()

    def _sync_header(self) -> None:
        if not self._status_lbl:
            return
        if self.app.cfg['enabled']:
            self._status_lbl.configure(text='● АКТИВНА', fg=OK_GREEN)
        else:
            self._status_lbl.configure(text='○ ПАУЗА', fg=SOFT)

    def _sync_ui(self) -> None:
        self._sync_header()
        for k, sw in self._switches.items():
            if k == 'autostart':
                sw.set(self.app.is_autostart_enabled())
            elif k in self.app.cfg:
                sw.set(self.app.cfg[k])
        if hasattr(self, '_pos_var'):
            self._pos_var.set(self.app.cfg.get('hud_position', 'caret'))
        self._refresh_dict()
        self._refresh_stats()

    def _refresh_stats(self) -> None:
        for k, lbl in self._stat_labels.items():
            lbl.configure(text=str(self.app.stats.get(k, 0)))
        if hasattr(self, '_neural_lbl') and self._neural_lbl:
            top = getattr(self.app.ru, 'last_top_next', [])
            ms = getattr(self.app.ru, 'last_infer_ms', 0.0)
            if top:
                chips = '  ·  '.join(f'{("␣" if ch == " " else ch)} {p}%' for ch, p in top)
                self._neural_lbl.configure(text=f'RU Transformer NEXT:  {chips}   ({ms:.1f} мс)')
        if self._log_box:
            self._log_box.configure(state='normal')
            self._log_box.delete('1.0', 'end')
            lines = self.app.recent_events[-12:]
            self._log_box.insert('end', '\n'.join(lines) if lines else 'Пока нет событий — набери что-нибудь выше.')
            self._log_box.see('end')
            self._log_box.configure(state='disabled')

    def _schedule_refresh(self) -> None:
        if not self._win or not self._win.winfo_exists():
            return
        if self._win.state() == 'normal':
            self._sync_header()
            if 'enabled' in self._switches:
                self._switches['enabled'].set(self.app.cfg['enabled'])
            if self._active_tab == 'test':
                self._refresh_stats()
            elif self._active_tab == 'rgb':
                self._refresh_rgb()
        delay = 140 if self._active_tab == 'rgb' else 650
        self._win.after(delay, self._schedule_refresh)
