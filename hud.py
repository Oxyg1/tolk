import ctypes
import queue
import tkinter as tk
from tkinter import font as tkfont
from caret import CaretLocator, RECT

GWL_EXSTYLE = -20
WS_EX_NOACTIVATE = 0x08000000
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_TOPMOST = 0x00000008
HWND_TOPMOST = -1
SWP_NOACTIVATE = 0x0010
SWP_SHOWWINDOW = 0x0040

user32 = ctypes.WinDLL('user32', use_last_error=True)
try:
    user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
except Exception:
    pass

CHROMA = '#010203'
BG = '#191310'
CHIP_BG = '#2c221d'
BORDER = '#3c2f28'
INK = '#f2ece3'
SOFT = '#9d9186'
DIM = '#6d625a'
SIGNAL = '#f4562f'


def _round_rect(cv: tk.Canvas, x1, y1, x2, y2, r, **kw):
    pts = [
        x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
        x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
        x1, y2, x1, y2 - r, x1, y1 + r, x1, y1,
    ]
    return cv.create_polygon(pts, smooth=True, splinesteps=18, **kw)


class FloatingHUD:
    """Sleek frameless rounded micro-HUD pill rendered right beside the blinking caret."""

    def __init__(self, on_open_settings=None, flag_path=None):
        self._q: queue.Queue = queue.Queue()
        self._root = None
        self._cv = None
        self._hwnd = 0
        self._visible = False
        self._hide_after_id = None
        self._enabled = True
        self._position = 'caret'
        self._alpha = 0.96
        self._caret = CaretLocator()
        self._on_open_settings = on_open_settings
        self._flag_path = flag_path

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = enabled
        if not enabled:
            self.hide()

    def apply_style(self, enabled: bool, position: str, alpha: float) -> None:
        self._enabled = enabled
        self._position = position
        self._alpha = max(0.6, min(1.0, float(alpha)))
        self._q.put(('style', self._alpha))
        if not enabled:
            self.hide()

    def open_settings(self) -> None:
        self._q.put(('settings',))

    def show_event(self, kind: str, title: str, subtitle: str = '', ttl_ms: int = 3500) -> None:
        if not self._enabled and kind != 'status':
            return
        self._q.put(('show', kind, title, subtitle, ttl_ms))

    def hide(self) -> None:
        self._q.put(('hide',))

    def stop(self) -> None:
        self._q.put(('quit',))


    def run_mainloop(self) -> None:
        root = tk.Tk()
        self._root = root
        root.overrideredirect(True)
        root.attributes('-topmost', True)
        root.attributes('-alpha', self._alpha)
        root.configure(bg=CHROMA)
        try:
            root.attributes('-transparentcolor', CHROMA)
        except Exception:
            root.configure(bg=BG)

        self._f_main = tkfont.Font(family='Consolas', size=11, weight='bold')
        self._f_dim = tkfont.Font(family='Consolas', size=11, weight='normal')
        self._f_chip = tkfont.Font(family='Consolas', size=8, weight='bold')
        self._f_sub = tkfont.Font(family='Segoe UI', size=8, weight='normal')

        cv = tk.Canvas(root, bg=CHROMA, highlightthickness=0, bd=0)
        cv.pack()
        self._cv = cv

        root.geometry('1x1+-2000+-2000')
        root.update()
        hwnd = user32.GetParent(root.winfo_id()) or root.winfo_id()
        style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW | WS_EX_TOPMOST)
        self._hwnd = hwnd
        user32.ShowWindow(hwnd, 0)  # SW_HIDE: keep Tk mapped so SW_SHOWNOACTIVATE paints without stealing focus

        def poll():
            if self._flag_path and self._flag_path.exists():
                try:
                    self._flag_path.unlink()
                except Exception:
                    pass
                if self._on_open_settings:
                    self._on_open_settings(root)
            try:
                while True:
                    item = self._q.get_nowait()
                    op = item[0]
                    if op == 'quit':
                        root.destroy()
                        return
                    if op == 'hide':
                        self._do_hide()
                    elif op == 'style':
                        root.attributes('-alpha', item[1])
                    elif op == 'settings':
                        if self._on_open_settings:
                            self._on_open_settings(root)
                    elif op == 'show':
                        _, kind, title, subtitle, ttl_ms = item
                        self._do_show(kind, title, subtitle, ttl_ms)
            except queue.Empty:
                pass
            root.after(35, poll)

        root.after(35, poll)
        root.mainloop()

    def _draw_pill(self, kind: str, title: str, subtitle: str) -> tuple[int, int]:
        cv = self._cv
        cv.delete('all')

        # Parse structured segments for crisp Copilot/Apple-style micro-pill rendering
        dim_part, hi_part, chip = '', title, ''
        if kind == 'suggest':
            chip = 'Tab'
            if '[' in title and title.endswith(']'):
                dim_part, rest = title.split('[', 1)
                hi_part = rest[:-1]
        elif kind == 'fix':
            chip = 'RU' if 'Раскладка → RU' in subtitle else ('EN' if 'Раскладка → EN' in subtitle else '⌫')
            if ' -> ' in title:
                old_w, new_w = title.split(' -> ', 1)
                dim_part = old_w + ' → '
                hi_part = new_w
        elif kind == 'hold':
            chip = 'Enter ×2'
        elif kind == 'status':
            chip = 'v4'

        pad_x = 12
        mark_w = 24
        w_dim = self._f_dim.measure(dim_part) if dim_part else 0
        w_hi = self._f_main.measure(hi_part) if hi_part else 0
        w_chip = (self._f_chip.measure(chip) + 14) if chip else 0
        gap = 10 if chip else 0
        show_sub = kind in ('hold', 'status') and bool(subtitle)
        w_sub = self._f_sub.measure(subtitle) if show_sub else 0

        w = max(pad_x * 2 + mark_w + w_dim + w_hi + gap + w_chip, (pad_x * 2 + mark_w + w_sub) if show_sub else 0, 148)
        h = 52 if show_sub else 34
        cv.configure(width=w, height=h)

        border_col = SIGNAL if kind == 'hold' else BORDER
        _round_rect(cv, 1, 1, w - 1, h - 1, 14, fill=BG, outline=border_col, width=1.2)

        # 5-pixel makes-sense mark
        my = 11 if not show_sub else 12
        mx = pad_x
        for dx, dy, col in [(0, 6, INK), (3, 9, INK), (6, 6, INK), (9, 3, INK), (12, 0, SIGNAL)]:
            cv.create_rectangle(mx + dx, my + dy, mx + dx + 2, my + dy + 2, fill=col, outline='')

        tx = pad_x + mark_w
        ty = 17 if not show_sub else 17
        if dim_part:
            cv.create_text(tx, ty, text=dim_part, fill=SOFT, font=self._f_dim, anchor='w')
            tx += w_dim
        hi_col = SIGNAL if kind == 'hold' else (INK if kind != 'fix' else '#ffb088')
        cv.create_text(tx, ty, text=hi_part, fill=hi_col, font=self._f_main, anchor='w')

        if chip:
            cx2 = w - pad_x + 2
            cx1 = cx2 - w_chip
            cy1 = ty - 9
            cy2 = ty + 9
            c_fill = '#401b13' if kind == 'hold' else CHIP_BG
            c_fg = SIGNAL if kind == 'hold' else SOFT
            _round_rect(cv, cx1, cy1, cx2, cy2, 7, fill=c_fill, outline='')
            cv.create_text((cx1 + cx2) // 2, ty, text=chip, fill=c_fg, font=self._f_chip)

        if show_sub:
            cv.create_text(pad_x + mark_w, 37, text=subtitle, fill=SOFT, font=self._f_sub, anchor='w')
        return w, h

    def _do_show(self, kind: str, title: str, subtitle: str, ttl_ms: int) -> None:
        if self._hide_after_id:
            self._root.after_cancel(self._hide_after_id)
            self._hide_after_id = None
        w, h = self._draw_pill(kind, title, subtitle)
        hwnd = self._hwnd or (user32.GetParent(self._root.winfo_id()) or self._root.winfo_id())
        self._hwnd = hwnd
        style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW | WS_EX_TOPMOST)
        sw = self._root.winfo_screenwidth()
        sh = self._root.winfo_screenheight()
        pos_mode = self._position if kind != 'status' else 'bottom_right'
        caret = self._caret.get_pos() if pos_mode == 'caret' else None
        if caret:
            x = max(12, min(caret[0], sw - w - 16))
            y = caret[1] + 8
            if y + h > sh - 56:
                y = max(12, caret[1] - h - 26)
        elif pos_mode == 'top_center' or (pos_mode == 'caret' and kind != 'status'):
            fg = user32.GetForegroundWindow()
            r = RECT()
            if fg and fg != hwnd and user32.GetWindowRect(fg, ctypes.byref(r)) and (r.right - r.left) > 200:
                x = max(12, min((r.left + r.right - w) // 2, sw - w - 16))
                y = max(12, min(r.top + 64, sh - h - 72))
            else:
                x = (sw - w) // 2
                y = 64
        else:
            x = sw - w - 24
            y = sh - h - 72
        self._root.geometry(f'{w}x{h}+{x}+{y}')
        self._root.update_idletasks()
        user32.ShowWindow(hwnd, 4)  # SW_SHOWNOACTIVATE: never steals foreground focus!
        user32.SetWindowPos(hwnd, HWND_TOPMOST, x, y, w, h, SWP_NOACTIVATE | SWP_SHOWWINDOW)
        self._root.update_idletasks()
        self._visible = True
        if ttl_ms > 0:
            self._hide_after_id = self._root.after(ttl_ms, self._do_hide)

    def _do_hide(self) -> None:
        if self._hide_after_id:
            self._root.after_cancel(self._hide_after_id)
            self._hide_after_id = None
        if self._hwnd:
            user32.ShowWindow(self._hwnd, 0)  # SW_HIDE
        else:
            self._root.withdraw()
        self._visible = False
