import ctypes
from app_guard import CHROMIUM_BROWSERS, get_process_name

user32 = ctypes.WinDLL('user32', use_last_error=True)

UIA_TextPatternId = 10014
UIA_TextPattern2Id = 10024


class RECT(ctypes.Structure):
    _fields_ = [('left', ctypes.c_long), ('top', ctypes.c_long), ('right', ctypes.c_long), ('bottom', ctypes.c_long)]


class POINT(ctypes.Structure):
    _fields_ = [('x', ctypes.c_long), ('y', ctypes.c_long)]


class GUITHREADINFO(ctypes.Structure):
    _fields_ = [
        ('cbSize', ctypes.c_uint),
        ('flags', ctypes.c_uint),
        ('hwndActive', ctypes.c_void_p),
        ('hwndFocus', ctypes.c_void_p),
        ('hwndCapture', ctypes.c_void_p),
        ('hwndMenuOwner', ctypes.c_void_p),
        ('hwndMoveSize', ctypes.c_void_p),
        ('hwndCaret', ctypes.c_void_p),
        ('rcCaret', RECT),
    ]


class CaretLocator:
    def __init__(self):
        self._uia = None
        self._mod = None
        self._init_done = False
        self._proc_cache: dict[int, str] = {}

    def _fg_proc(self, fg: int) -> str:
        p = self._proc_cache.get(fg)
        if p is None:
            p = get_process_name(fg)
            if len(self._proc_cache) > 256:
                self._proc_cache.clear()
            self._proc_cache[fg] = p
        return p

    def _ensure_uia(self) -> None:
        if self._init_done:
            return
        self._init_done = True
        try:
            import comtypes
            import comtypes.client
            comtypes.CoInitialize()
            self._mod = comtypes.client.GetModule('UIAutomationCore.dll')
            self._uia = comtypes.CoCreateInstance(self._mod.CUIAutomation._reg_clsid_, interface=self._mod.IUIAutomation)
        except Exception:
            self._uia = None

    def _rect_from_range(self, rng):
        try:
            rects = rng.GetBoundingRectangles()
            if rects and len(rects) >= 4:
                return (int(rects[0] + rects[2]), int(rects[1] + rects[3]))
            clone = rng.Clone()
            clone.MoveEndpointByUnit(0, 0, -1)  # Start endpoint back 1 char
            rects = clone.GetBoundingRectangles()
            if rects and len(rects) >= 4:
                return (int(rects[0] + rects[2]), int(rects[1] + rects[3]))
        except Exception:
            pass
        return None

    def get_pos(self):
        fg = user32.GetForegroundWindow()
        # Tier 1: Fast native Win32 caret (~0.01 ms, zero COM/UIA overhead)
        if fg:
            tid = user32.GetWindowThreadProcessId(fg, None)
            if tid:
                gti = GUITHREADINFO()
                gti.cbSize = ctypes.sizeof(GUITHREADINFO)
                if user32.GetGUIThreadInfo(tid, ctypes.byref(gti)) and gti.hwndCaret:
                    pt = POINT(gti.rcCaret.left, gti.rcCaret.bottom)
                    if user32.ClientToScreen(gti.hwndCaret, ctypes.byref(pt)) and (pt.x > 0 or pt.y > 0):
                        return (pt.x, pt.y)
            # Never trigger UIA inside Chromium browsers (Yandex/Chrome/Edge),
            # because GetFocusedElement() activates Chromium's full Accessibility Tree
            # and causes visible freezes when focusing the address bar / omnibox.
            if self._fg_proc(fg) in CHROMIUM_BROWSERS:
                return None

        # Tier 2: Windows UI Automation (Win11 Notepad, Telegram, Word, etc.)
        self._ensure_uia()
        if self._uia and self._mod:
            try:
                el = self._uia.GetFocusedElement()
                if el:
                    p2 = el.GetCurrentPattern(UIA_TextPattern2Id)
                    if p2:
                        tp2 = p2.QueryInterface(self._mod.IUIAutomationTextPattern2)
                        rng, _ = tp2.GetCaretRange()
                        pos = self._rect_from_range(rng)
                        if pos:
                            return pos
                    p1 = el.GetCurrentPattern(UIA_TextPatternId)
                    if p1:
                        tp1 = p1.QueryInterface(self._mod.IUIAutomationTextPattern)
                        sel = tp1.GetSelection()
                        if sel and sel.Length > 0:
                            pos = self._rect_from_range(sel.GetElement(0))
                            if pos:
                                return pos
                    # Small text input fallback (e.g. search bar / chat input)
                    r = el.CurrentBoundingRectangle
                    h = r.bottom - r.top
                    w = r.right - r.left
                    if 14 <= h <= 140 and 40 <= w <= 1800 and (r.left > 0 or r.top > 0):
                        return (int(r.left + 12), int(r.bottom))
            except Exception:
                pass
        return None
