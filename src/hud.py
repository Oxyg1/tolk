"""Tolk Floating Caret HUD — Native Win32 Per-Pixel Alpha Matte Hardware Pill.
Zero glow, 2x supersampled RGBA geometry, Per-Monitor HiDPI, click-through (WS_EX_TRANSPARENT),
non-focus-stealing (WS_EX_NOACTIVATE), smooth cubic slide/fade and hairline TTL progress bar.
"""
import ctypes
from ctypes import wintypes
import queue
import time
import tkinter as tk
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

from caret import CaretLocator, RECT

user32 = ctypes.WinDLL('user32', use_last_error=True)
gdi32 = ctypes.WinDLL('gdi32', use_last_error=True)
kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
try:
    shcore = ctypes.WinDLL('shcore', use_last_error=True)
except Exception:
    shcore = None

try:
    user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
except Exception:
    pass

WS_POPUP = 0x80000000
WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_TOPMOST = 0x00000008
WS_EX_NOACTIVATE = 0x08000000
HWND_TOPMOST = ctypes.c_void_p(-1)
SWP_NOMOVE = 0x0002
SWP_NOSIZE = 0x0001
SWP_NOACTIVATE = 0x0010
SWP_SHOWWINDOW = 0x0040
SW_HIDE = 0
SW_SHOWNOACTIVATE = 4
ULW_ALPHA = 0x00000002
AC_SRC_OVER = 0x00
AC_SRC_ALPHA = 0x01
DIB_RGB_COLORS = 0
MONITOR_DEFAULTTONEAREST = 2


class POINT(ctypes.Structure):
    _fields_ = [('x', ctypes.c_long), ('y', ctypes.c_long)]


class SIZE(ctypes.Structure):
    _fields_ = [('cx', ctypes.c_long), ('cy', ctypes.c_long)]


class BLENDFUNCTION(ctypes.Structure):
    _fields_ = [
        ('BlendOp', ctypes.c_ubyte),
        ('BlendFlags', ctypes.c_ubyte),
        ('SourceConstantAlpha', ctypes.c_ubyte),
        ('AlphaFormat', ctypes.c_ubyte),
    ]


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ('biSize', wintypes.DWORD), ('biWidth', ctypes.c_long), ('biHeight', ctypes.c_long),
        ('biPlanes', wintypes.WORD), ('biBitCount', wintypes.WORD), ('biCompression', wintypes.DWORD),
        ('biSizeImage', wintypes.DWORD), ('biXPelsPerMeter', ctypes.c_long), ('biYPelsPerMeter', ctypes.c_long),
        ('biClrUsed', wintypes.DWORD), ('biClrImportant', wintypes.DWORD),
    ]


class BITMAPINFO(ctypes.Structure):
    _fields_ = [('bmiHeader', BITMAPINFOHEADER), ('bmiColors', wintypes.DWORD * 3)]


kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
kernel32.GetModuleHandleW.restype = ctypes.c_void_p
user32.CreateWindowExW.argtypes = [
    wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
    ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
    ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
]
user32.CreateWindowExW.restype = ctypes.c_void_p
user32.DestroyWindow.argtypes = [ctypes.c_void_p]
user32.ShowWindow.argtypes = [ctypes.c_void_p, ctypes.c_int]
user32.SetWindowPos.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT]
user32.GetDC.argtypes = [ctypes.c_void_p]
user32.GetDC.restype = ctypes.c_void_p
user32.ReleaseDC.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
user32.UpdateLayeredWindow.argtypes = [
    ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(POINT), ctypes.POINTER(SIZE),
    ctypes.c_void_p, ctypes.POINTER(POINT), wintypes.COLORREF, ctypes.POINTER(BLENDFUNCTION), wintypes.DWORD,
]
user32.UpdateLayeredWindow.restype = wintypes.BOOL
user32.MonitorFromPoint.argtypes = [POINT, wintypes.DWORD]
user32.MonitorFromPoint.restype = ctypes.c_void_p
gdi32.CreateCompatibleDC.argtypes = [ctypes.c_void_p]
gdi32.CreateCompatibleDC.restype = ctypes.c_void_p
gdi32.DeleteDC.argtypes = [ctypes.c_void_p]
gdi32.CreateDIBSection.argtypes = [ctypes.c_void_p, ctypes.POINTER(BITMAPINFO), wintypes.UINT, ctypes.POINTER(ctypes.c_void_p), ctypes.c_void_p, wintypes.DWORD]
gdi32.CreateDIBSection.restype = ctypes.c_void_p
gdi32.SelectObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
gdi32.SelectObject.restype = ctypes.c_void_p
gdi32.DeleteObject.argtypes = [ctypes.c_void_p]


def _rgba_to_premul_bgra(img: Image.Image) -> bytes:
    if img.mode != 'RGBA':
        img = img.convert('RGBA')
    r, g, b, a = img.split()
    pm = Image.merge('RGBA', (
        ImageChops.multiply(r, a),
        ImageChops.multiply(g, a),
        ImageChops.multiply(b, a),
        a,
    ))
    return pm.tobytes('raw', 'BGRA')


def _monitor_scale_at(x: int, y: int) -> float:
    dpi = 96
    try:
        if shcore is not None:
            hmon = user32.MonitorFromPoint(POINT(int(x), int(y)), MONITOR_DEFAULTTONEAREST)
            if hmon:
                dx, dy = ctypes.c_uint(0), ctypes.c_uint(0)
                if shcore.GetDpiForMonitor(ctypes.c_void_p(hmon), 0, ctypes.byref(dx), ctypes.byref(dy)) == 0 and dx.value >= 72:
                    dpi = dx.value
        if dpi == 96:
            d = user32.GetDpiForSystem()
            if d >= 72:
                dpi = d
    except Exception:
        dpi = 96
    return max(1.0, min(2.25, round(dpi / 96.0, 3)))


class _LayeredSurface:
    """Native Win32 per-pixel alpha popup that never steals focus or blocks mouse clicks."""

    def __init__(self):
        ex = WS_EX_LAYERED | WS_EX_TOPMOST | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE | WS_EX_TRANSPARENT
        hinst = kernel32.GetModuleHandleW(None)
        self.hwnd = user32.CreateWindowExW(ex, 'Static', '', WS_POPUP, -4000, -4000, 1, 1, None, None, hinst, None)
        self._shown = False

    def blit(self, raw_bgra: bytes, w: int, h: int, x: int, y: int, alpha: float) -> None:
        if not self.hwnd or w <= 0 or h <= 0:
            return
        screen_dc = user32.GetDC(None)
        mem_dc = gdi32.CreateCompatibleDC(screen_dc)
        bmi = BITMAPINFO()
        bmi.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        bmi.bmiHeader.biWidth = w
        bmi.bmiHeader.biHeight = -h
        bmi.bmiHeader.biPlanes = 1
        bmi.bmiHeader.biBitCount = 32
        bits = ctypes.c_void_p()
        hbmp = gdi32.CreateDIBSection(mem_dc, ctypes.byref(bmi), DIB_RGB_COLORS, ctypes.byref(bits), None, 0)
        old = gdi32.SelectObject(mem_dc, hbmp)
        try:
            ctypes.memmove(bits, raw_bgra, len(raw_bgra))
            pt_dst = POINT(int(x), int(y))
            pt_src = POINT(0, 0)
            sz = SIZE(int(w), int(h))
            a_byte = max(0, min(255, int(round(alpha * 255))))
            blend = BLENDFUNCTION(AC_SRC_OVER, 0, a_byte, AC_SRC_ALPHA)
            user32.UpdateLayeredWindow(
                self.hwnd, screen_dc, ctypes.byref(pt_dst), ctypes.byref(sz),
                mem_dc, ctypes.byref(pt_src), 0, ctypes.byref(blend), ULW_ALPHA,
            )
            if not self._shown:
                user32.ShowWindow(self.hwnd, SW_SHOWNOACTIVATE)
                user32.SetWindowPos(self.hwnd, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_SHOWWINDOW)
                self._shown = True
        finally:
            gdi32.SelectObject(mem_dc, old)
            gdi32.DeleteObject(hbmp)
            gdi32.DeleteDC(mem_dc)
            user32.ReleaseDC(None, screen_dc)

    def hide(self) -> None:
        if self.hwnd and self._shown:
            user32.ShowWindow(self.hwnd, SW_HIDE)
            self._shown = False

    def destroy(self) -> None:
        if self.hwnd:
            user32.DestroyWindow(self.hwnd)
            self.hwnd = None
            self._shown = False


# Matte anodized obsidian palette (100% unified with settings_ui.py — ZERO glow)
BG_RGBA = (20, 16, 14, 246)
BORDER_IDLE = (54, 44, 38, 255)
BORDER_SUG = (36, 84, 66, 255)
BORDER_FIX = (78, 44, 34, 255)
BORDER_HOLD = (108, 40, 34, 255)
CAP_FILL = (36, 30, 26, 255)
CAP_EDGE = (66, 55, 48, 255)
CAP_HOLD_FILL = (48, 22, 20, 255)
CAP_HOLD_EDGE = (114, 46, 40, 255)
INK = (242, 237, 230, 255)
SOFT = (154, 142, 131, 255)
DIM = (114, 103, 95, 255)
SIG = (244, 86, 47, 255)
OK = (52, 211, 153, 255)
DANGER = (239, 68, 68, 255)
DANGER_INK = (252, 165, 165, 255)
SPECULAR = (255, 255, 255, 18)

_FONT_CACHE: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}
_FONT_FILES = {
    'ui_sb': [r'C:\Windows\Fonts\seguisb.ttf', r'C:\Windows\Fonts\segoeuib.ttf', r'C:\Windows\Fonts\arialbd.ttf'],
    'ui': [r'C:\Windows\Fonts\segoeui.ttf', r'C:\Windows\Fonts\arial.ttf'],
    'mono_b': [r'C:\Windows\Fonts\CascadiaMono.ttf', r'C:\Windows\Fonts\consolab.ttf', r'C:\Windows\Fonts\lucon.ttf'],
    'mono': [r'C:\Windows\Fonts\CascadiaMono.ttf', r'C:\Windows\Fonts\consola.ttf', r'C:\Windows\Fonts\lucon.ttf'],
}


def _get_font(kind: str, px: int):
    key = (kind, max(10, px))
    if key not in _FONT_CACHE:
        font = None
        for p in _FONT_FILES[kind]:
            if Path(p).exists():
                try:
                    font = ImageFont.truetype(p, key[1])
                    break
                except Exception:
                    pass
        _FONT_CACHE[key] = font or ImageFont.load_default()
    return _FONT_CACHE[key]


_REASON_RU = {
    'secret': 'Секретные данные', 'pin': 'PIN-код', 'card': 'Номер карты',
    'password': 'Пароль', 'key': 'API-ключ', 'token': 'Токен доступа',
    'tone': 'Резкий тон', 'rudeness': 'Резкий тон', 'profanity': 'Резкий тон',
}


def _parse_hud_payload(kind: str, title: str, subtitle: str):
    dim_part, hi_part, strike_old, chip, sub = '', title, False, '', ''
    if kind == 'suggest':
        chip = 'Tab'
        if '[' in title and title.endswith(']'):
            dim_part, rest = title.split('[', 1)
            hi_part = rest[:-1]
    elif kind == 'fix':
        if 'Раскладка → RU' in subtitle:
            chip = 'RU'
        elif 'Раскладка → EN' in subtitle:
            chip = 'EN'
        else:
            chip = '⌫'
        if ' -> ' in title:
            dim_part, hi_part = title.split(' -> ', 1)
            strike_old = True
    elif kind == 'hold':
        chip = 'Enter ×2'
        sub = subtitle
        if title.startswith('HELD (') and title.endswith(')'):
            raw = title[6:-1].strip()
            dim_part = 'Enter Guard · '
            hi_part = _REASON_RU.get(raw.lower(), raw)
    elif kind == 'status':
        sub = subtitle
        chip = 'TOLK'
    return dim_part, hi_part, strike_old, chip, sub


def _draw_tolk_mark(d: ImageDraw.ImageDraw, x: float, y: float, sz: float, dot_col: tuple):
    r = max(1.0, sz * 0.11)
    d.rounded_rectangle([x, y, x + sz, y + sz * 0.28], radius=r, fill=INK)
    d.rounded_rectangle([x + sz * 0.35, y + sz * 0.38, x + sz * 0.65, y + sz], radius=r, fill=INK)
    d.ellipse([x + sz * 0.72, y + sz * 0.72, x + sz, y + sz], fill=dot_col)


def _draw_backspace_icon(d: ImageDraw.ImageDraw, cx: float, cy: float, s: float, col: tuple):
    w = max(1, round(1.35 * s))
    pts = [
        (cx - 5.8 * s, cy),
        (cx - 2.3 * s, cy - 3.6 * s),
        (cx + 5.2 * s, cy - 3.6 * s),
        (cx + 5.2 * s, cy + 3.6 * s),
        (cx - 2.3 * s, cy + 3.6 * s),
    ]
    d.polygon(pts, outline=col, width=w)
    d.line([(cx + 0.0 * s, cy - 1.6 * s), (cx + 3.2 * s, cy + 1.6 * s)], fill=col, width=w)
    d.line([(cx + 3.2 * s, cy - 1.6 * s), (cx + 0.0 * s, cy + 1.6 * s)], fill=col, width=w)


def render_hud_pill(kind: str, title: str, subtitle: str, scale: float = 1.0):
    """Render 2x supersampled matte obsidian HUD capsule. Returns (rgba_img, bar_box, bar_col, pad_px)."""
    sc = max(1.0, float(scale))
    ss = 2
    s = sc * ss
    dim_part, hi_part, strike_old, chip, sub = _parse_hud_payload(kind, title, subtitle)
    two_line = bool(sub)

    f_hi = _get_font('ui_sb', round(14.5 * s))
    f_dim = _get_font('ui', round(14.5 * s))
    f_chip = _get_font('mono_b', round(11.0 * s))
    f_sub = _get_font('ui', round(11.5 * s))

    m_draw = ImageDraw.Draw(Image.new('RGBA', (1, 1)))
    w_dim = m_draw.textlength(dim_part, font=f_dim) if dim_part else 0
    w_arr = m_draw.textlength(' → ', font=f_dim) if strike_old else 0
    w_hi = m_draw.textlength(hi_part, font=f_hi) if hi_part else 0
    w_sub = m_draw.textlength(sub, font=f_sub) if two_line else 0
    w_chip_txt = m_draw.textlength(chip, font=f_chip) if (chip and chip != '⌫') else (13 * s if chip == '⌫' else 0)
    w_chip = (w_chip_txt + 16 * s) if chip else 0

    left_lead = 40 * s   # accent bar + T. mark + spacing
    right_pad = 14 * s
    gap_chip = (14 * s) if chip else 0
    row1_w = left_lead + w_dim + w_arr + w_hi + gap_chip + w_chip + right_pad
    row2_w = (left_lead + w_sub + right_pad) if two_line else 0
    pill_w = max(row1_w, row2_w, 176 * s)
    pill_h = (60 if two_line else 42) * s
    pad = round(14 * s)
    cw, ch = int(round(pill_w + pad * 2)), int(round(pill_h + pad * 2))

    # 1. Pure neutral dark ambient contact shadow (ZERO colored glow)
    sh_img = Image.new('RGBA', (cw, ch), (0, 0, 0, 0))
    sh_d = ImageDraw.Draw(sh_img)
    rad = round(12 * s)
    sh_d.rounded_rectangle([pad, pad + round(3 * s), pad + pill_w, pad + pill_h + round(3 * s)], radius=rad, fill=(0, 0, 0, 112))
    img = sh_img.filter(ImageFilter.GaussianBlur(radius=max(2, round(5.5 * s))))
    d = ImageDraw.Draw(img)

    # 2. Matte obsidian capsule body + crisp hairline border (no bright outer fringe on white)
    is_off = kind == 'status' and ('OFF' in title or 'пауз' in title.lower())
    if kind == 'hold':
        accent, border, dot_col = DANGER, BORDER_HOLD, DANGER
    elif kind == 'fix':
        accent, border, dot_col = SIG, BORDER_FIX, SIG
    elif kind == 'suggest':
        accent, border, dot_col = OK, BORDER_SUG, OK
    else:
        accent, border, dot_col = (DIM if is_off else OK), (BORDER_IDLE if is_off else BORDER_SUG), SIG

    bw = max(1, round(1.1 * s))
    px1, py1, px2, py2 = pad, pad, pad + pill_w, pad + pill_h
    d.rounded_rectangle([px1, py1, px2, py2], radius=rad, fill=BG_RGBA, outline=border, width=bw)

    # 3. Left 3px machined hardware accent bar + crisp T. mark
    bar_inset = round((11 if two_line else 10) * s)
    d.rounded_rectangle([px1 + round(6 * s), py1 + bar_inset, px1 + round(9 * s), py2 - bar_inset], radius=round(1.5 * s), fill=accent)
    mark_sz = 13.5 * s
    row1_cy = py1 + (20.5 * s if two_line else 19.5 * s)
    _draw_tolk_mark(d, px1 + 17 * s, row1_cy - mark_sz * 0.5, mark_sz, dot_col)

    # 4. Main typography (crisp baseline alignment)
    tx = px1 + left_lead
    if dim_part:
        dim_col = SOFT
        d.text((tx, row1_cy), dim_part, fill=dim_col, font=f_dim, anchor='lm')
        if strike_old:
            d.line([(tx, row1_cy + round(0.8 * s)), (tx + w_dim, row1_cy + round(0.8 * s))], fill=(120, 108, 98, 210), width=max(1, round(1.2 * s)))
        tx += w_dim
    if strike_old:
        d.text((tx, row1_cy), ' → ', fill=DIM, font=f_dim, anchor='lm')
        tx += w_arr
    hi_col = DANGER_INK if kind == 'hold' else INK
    d.text((tx, row1_cy), hi_part, fill=hi_col, font=f_hi, anchor='lm')

    # 5. Right machined keycap badge
    if chip:
        ch_h = 22 * s
        cx2 = px2 - right_pad
        cx1 = cx2 - w_chip
        cy1 = row1_cy - ch_h * 0.5
        cy2 = row1_cy + ch_h * 0.5
        c_fill = CAP_HOLD_FILL if kind == 'hold' else CAP_FILL
        c_edge = CAP_HOLD_EDGE if kind == 'hold' else CAP_EDGE
        c_fg = DANGER_INK if kind == 'hold' else (OK if kind == 'suggest' else (SIG if chip in ('RU', 'EN') else SOFT))
        d.rounded_rectangle([cx1, cy1 + round(1.2 * s), cx2, cy2 + round(1.2 * s)], radius=round(5.5 * s), fill=(8, 6, 5, 220))
        d.rounded_rectangle([cx1, cy1, cx2, cy2], radius=round(5.5 * s), fill=c_fill, outline=c_edge, width=max(1, round(0.9 * s)))
        if chip == '⌫':
            _draw_backspace_icon(d, (cx1 + cx2) * 0.5, row1_cy, s, c_fg)
        else:
            d.text(((cx1 + cx2) * 0.5, row1_cy), chip, fill=c_fg, font=f_chip, anchor='mm')

    if two_line:
        d.text((px1 + left_lead, py1 + 40.5 * s), sub, fill=SOFT, font=f_sub, anchor='lm')

    out_w, out_h = max(1, cw // ss), max(1, ch // ss)
    base_img = img.resize((out_w, out_h), Image.Resampling.LANCZOS)
    pad_px = pad // ss
    # Hairline bottom progress bar strictly inside flat pill base
    bar_margin = round(14 * sc)
    bar_h = max(2, round(2.0 * sc))
    bar_bot = out_h - pad_px - max(3, round(3.2 * sc))
    bar_box = (pad_px + bar_margin, bar_bot - bar_h, out_w - pad_px - bar_margin, bar_bot)
    return base_img, bar_box, accent, pad_px


def _stamp_progress(base_img: Image.Image, bar_box: tuple[int, int, int, int], bar_col: tuple, frac: float) -> Image.Image:
    frac = max(0.0, min(1.0, frac))
    x1, y1, x2, y2 = bar_box
    if frac <= 0.01 or x2 <= x1:
        return base_img
    out = base_img.copy()
    d = ImageDraw.Draw(out)
    r = max(1, (y2 - y1) // 2)
    d.rounded_rectangle([x1, y1, x2, y2], radius=r, fill=(40, 33, 29, 175))
    fx = x1 + int(round((x2 - x1) * frac))
    if fx > x1 + r:
        d.rounded_rectangle([x1, y1, fx, y2], radius=r, fill=bar_col)
    return out


class FloatingHUD:
    """Sleek matte hardware micro-HUD rendered via Win32 UpdateLayeredWindow beside the caret."""

    def __init__(self, on_open_settings=None, flag_path=None):
        self._q: queue.Queue = queue.Queue()
        self._root = None
        self._surf: _LayeredSurface | None = None
        self._enabled = True
        self._position = 'caret'
        self._alpha = 0.96
        self._caret = CaretLocator()
        self._on_open_settings = on_open_settings
        self._flag_path = flag_path

        # Live animation state (accessed only on UI thread)
        self._state = 'hidden'  # 'hidden' | 'in' | 'hold' | 'out'
        self._t0 = 0.0
        self._ttl_s = 3.5
        self._fade_t0 = 0.0
        self._fade_start_a = 0.0
        self._base_img = None
        self._bar_box = (0, 0, 0, 0)
        self._bar_col = OK
        self._raw_bgra = b''
        self._w = 0
        self._h = 0
        self._x = 0
        self._y = 0
        self._slide_px = 8
        self._last_bar_px = -1
        self._cur_alpha = 0.0
        self._show_bar = True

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
        root.withdraw()
        self._root = root
        self._surf = _LayeredSurface()

        def tick():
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
                        if self._surf:
                            self._surf.destroy()
                        root.destroy()
                        return
                    if op == 'hide':
                        self._start_hide()
                    elif op == 'style':
                        self._alpha = item[1]
                    elif op == 'settings':
                        if self._on_open_settings:
                            self._on_open_settings(root)
                    elif op == 'show':
                        _, kind, title, subtitle, ttl_ms = item
                        self._do_show(kind, title, subtitle, ttl_ms)
            except queue.Empty:
                pass

            self._animate()
            delay_ms = 16 if self._state in ('in', 'out') else (33 if self._state == 'hold' else 40)
            root.after(delay_ms, tick)

        root.after(20, tick)
        root.mainloop()

    def _compute_anchor(self, kind: str) -> tuple[int, int, str]:
        sw = self._root.winfo_screenwidth()
        sh = self._root.winfo_screenheight()
        pos_mode = self._position if kind != 'status' else 'bottom_right'
        caret = self._caret.get_pos() if pos_mode == 'caret' else None
        if caret:
            return caret[0], caret[1], 'caret'
        if pos_mode == 'top_center' or (pos_mode == 'caret' and kind != 'status'):
            fg = user32.GetForegroundWindow()
            r = RECT()
            if fg and user32.GetWindowRect(fg, ctypes.byref(r)) and (r.right - r.left) > 200:
                return (r.left + r.right) // 2, r.top, 'top_center'
            return sw // 2, 0, 'top_center'
        return sw, sh, 'bottom_right'

    def _do_show(self, kind: str, title: str, subtitle: str, ttl_ms: int) -> None:
        sw = self._root.winfo_screenwidth()
        sh = self._root.winfo_screenheight()
        ax, ay, mode = self._compute_anchor(kind)
        sc = _monitor_scale_at(ax, ay)
        base_img, bar_box, bar_col, pad_px = render_hud_pill(kind, title, subtitle, scale=sc)
        w, h = base_img.size
        pill_w, pill_h = w - 2 * pad_px, h - 2 * pad_px

        if mode == 'caret':
            px = max(12, min(ax, sw - pill_w - 16))
            py = ay + round(8 * sc)
            if py + pill_h > sh - round(56 * sc):
                py = max(12, ay - pill_h - round(26 * sc))
        elif mode == 'top_center':
            px = max(12, min(ax - pill_w // 2, sw - pill_w - 16))
            py = max(12, min(ay + round(64 * sc), sh - pill_h - round(72 * sc)))
        else:
            px = sw - pill_w - round(24 * sc)
            py = sh - pill_h - round(72 * sc)

        self._base_img = base_img
        self._bar_box = bar_box
        self._bar_col = bar_col
        self._w, self._h = w, h
        self._x, self._y = px - pad_px, py - pad_px
        self._slide_px = max(4, round(7 * sc))
        self._ttl_s = max(0.4, ttl_ms / 1000.0) if ttl_ms > 0 else 0.0
        self._show_bar = self._ttl_s > 0
        self._last_bar_px = -1
        self._t0 = time.monotonic()

        img0 = _stamp_progress(base_img, bar_box, bar_col, 1.0) if self._show_bar else base_img
        self._raw_bgra = _rgba_to_premul_bgra(img0)

        # If already visible, seamlessly replace without flashing from 0 alpha
        if self._state in ('in', 'hold') and self._cur_alpha > 0.4:
            self._state = 'hold'
            self._cur_alpha = self._alpha
            if self._surf:
                self._surf.blit(self._raw_bgra, self._w, self._h, self._x, self._y, self._cur_alpha)
        else:
            self._state = 'in'
            self._cur_alpha = 0.08
            if self._surf:
                self._surf.blit(self._raw_bgra, self._w, self._h, self._x, self._y + self._slide_px, self._cur_alpha)

    def _start_hide(self) -> None:
        if self._state in ('hidden', 'out'):
            return
        self._state = 'out'
        self._fade_t0 = time.monotonic()
        self._fade_start_a = max(0.05, self._cur_alpha)

    def _animate(self) -> None:
        if self._state == 'hidden' or not self._surf or not self._raw_bgra:
            return
        now = time.monotonic()
        if self._state == 'in':
            p = min(1.0, (now - self._t0) / 0.13)
            ease = 1.0 - (1.0 - p) ** 3
            self._cur_alpha = self._alpha * ease
            dy = int(round(self._slide_px * (1.0 - ease)))
            self._surf.blit(self._raw_bgra, self._w, self._h, self._x, self._y + dy, self._cur_alpha)
            if p >= 1.0:
                self._state = 'hold'
            return

        if self._state == 'hold':
            elapsed = now - self._t0
            if self._ttl_s > 0 and elapsed >= self._ttl_s:
                self._start_hide()
                return
            if self._show_bar and self._ttl_s > 0 and self._base_img is not None:
                frac = max(0.0, 1.0 - elapsed / self._ttl_s)
                bar_w = max(1, self._bar_box[2] - self._bar_box[0])
                cur_px = int(round(bar_w * frac))
                if cur_px != self._last_bar_px:
                    self._last_bar_px = cur_px
                    self._raw_bgra = _rgba_to_premul_bgra(_stamp_progress(self._base_img, self._bar_box, self._bar_col, frac))
                    self._surf.blit(self._raw_bgra, self._w, self._h, self._x, self._y, self._alpha)
            return

        if self._state == 'out':
            p = min(1.0, (now - self._fade_t0) / 0.11)
            self._cur_alpha = self._fade_start_a * (1.0 - p)
            if p >= 1.0:
                self._surf.hide()
                self._state = 'hidden'
                self._cur_alpha = 0.0
            else:
                self._surf.blit(self._raw_bgra, self._w, self._h, self._x, self._y, self._cur_alpha)
