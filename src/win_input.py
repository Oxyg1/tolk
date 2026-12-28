import ctypes
from ctypes import wintypes
import threading

user32 = ctypes.WinDLL('user32', use_last_error=True)
kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)

WH_KEYBOARD_LL = 13
WH_MOUSE_LL = 14
WM_KEYDOWN = 0x0100
WM_SYSKEYDOWN = 0x0104
WM_LBUTTONDOWN = 0x0201
WM_RBUTTONDOWN = 0x0204
LLKHF_INJECTED = 0x00000010
INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004
MSKB_EXTRA_INFO = 0x4D534B42

VK_BACK = 0x08
VK_TAB = 0x09
VK_RETURN = 0x0D
VK_SHIFT = 0x10
VK_CONTROL = 0x11
VK_MENU = 0x12
VK_ESCAPE = 0x1B
VK_SPACE = 0x20
VK_PRIOR = 0x21
VK_NEXT = 0x22
VK_END = 0x23
VK_HOME = 0x24
VK_LEFT = 0x25
VK_UP = 0x26
VK_RIGHT = 0x27
VK_DOWN = 0x28
VK_DELETE = 0x2E
VK_LWIN = 0x5B
VK_RWIN = 0x5C

NAV_VKS = {VK_ESCAPE, VK_PRIOR, VK_NEXT, VK_END, VK_HOME, VK_LEFT, VK_UP, VK_RIGHT, VK_DOWN, VK_DELETE}
EDIT_NAV_VKS = {VK_LEFT, VK_RIGHT, VK_HOME, VK_END, VK_DELETE}
MOD_VKS = {
    VK_SHIFT, VK_CONTROL, VK_MENU, 0x14, 0x90, 0x91,
    0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5, VK_LWIN, VK_RWIN,
    *range(0xA6, 0xB8),
}

ULONG_PTR = ctypes.c_uint64 if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_uint32


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ('vkCode', wintypes.DWORD),
        ('scanCode', wintypes.DWORD),
        ('flags', wintypes.DWORD),
        ('time', wintypes.DWORD),
        ('dwExtraInfo', ULONG_PTR),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ('wVk', wintypes.WORD),
        ('wScan', wintypes.WORD),
        ('dwFlags', wintypes.DWORD),
        ('time', wintypes.DWORD),
        ('dwExtraInfo', ULONG_PTR),
    ]


class _INPUT_UNION(ctypes.Union):
    _fields_ = [('ki', KEYBDINPUT), ('_pad', ctypes.c_byte * 32)]


class INPUT(ctypes.Structure):
    _fields_ = [('type', wintypes.DWORD), ('u', _INPUT_UNION)]


HOOKPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)

user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD]
user32.SetWindowsHookExW.restype = wintypes.HHOOK
user32.CallNextHookEx.argtypes = [wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
user32.CallNextHookEx.restype = ctypes.c_ssize_t
user32.UnhookWindowsHookEx.argtypes = [wintypes.HHOOK]
user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetKeyboardLayout.argtypes = [wintypes.DWORD]
user32.GetKeyboardLayout.restype = wintypes.HKL
user32.GetKeyState.argtypes = [ctypes.c_int]
user32.GetKeyState.restype = ctypes.c_short
user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
user32.GetAsyncKeyState.restype = ctypes.c_short
user32.ToUnicodeEx.argtypes = [
    wintypes.UINT, wintypes.UINT, ctypes.POINTER(ctypes.c_ubyte),
    wintypes.LPWSTR, ctypes.c_int, wintypes.UINT, wintypes.HKL,
]


def is_down(vk: int) -> bool:
    return bool(user32.GetAsyncKeyState(vk) & 0x8000)


def get_foreground_hwnd() -> int:
    return int(user32.GetForegroundWindow() or 0)


def get_window_title(hwnd: int) -> str:
    if not hwnd:
        return ''
    buf = ctypes.create_unicode_buffer(256)
    n = user32.GetWindowTextW(hwnd, buf, 256)
    return buf.value[:n] if n > 0 else ''


def is_russian_layout() -> bool:
    hwnd = user32.GetForegroundWindow()
    tid = user32.GetWindowThreadProcessId(hwnd, None) if hwnd else 0
    hkl = user32.GetKeyboardLayout(tid)
    return (int(hkl or 0) & 0xFFFF) == 0x0419


def vk_to_char(vk: int, scan: int) -> str:
    hwnd = user32.GetForegroundWindow()
    tid = user32.GetWindowThreadProcessId(hwnd, None) if hwnd else 0
    hkl = user32.GetKeyboardLayout(tid)
    state = (ctypes.c_ubyte * 256)()
    if is_down(VK_SHIFT) or is_down(0xA0) or is_down(0xA1):
        state[VK_SHIFT] = 0x80
    if user32.GetKeyState(0x14) & 0x0001:  # Caps Lock
        state[0x14] = 0x01
    buf = ctypes.create_unicode_buffer(8)
    rc = user32.ToUnicodeEx(vk, scan, state, buf, 8, 0x0004, hkl)
    if rc == 1:
        return buf.value[0]
    return ''


def _send_inputs(items: list[INPUT]) -> None:
    if not items:
        return
    arr = (INPUT * len(items))(*items)
    user32.SendInput(len(items), arr, ctypes.sizeof(INPUT))


def send_backspaces(count: int) -> None:
    items = []
    for _ in range(count):
        items.append(INPUT(type=INPUT_KEYBOARD, u=_INPUT_UNION(
            ki=KEYBDINPUT(wVk=VK_BACK, wScan=0, dwFlags=0, time=0, dwExtraInfo=MSKB_EXTRA_INFO)
        )))
        items.append(INPUT(type=INPUT_KEYBOARD, u=_INPUT_UNION(
            ki=KEYBDINPUT(wVk=VK_BACK, wScan=0, dwFlags=KEYEVENTF_KEYUP, time=0, dwExtraInfo=MSKB_EXTRA_INFO)
        )))
    _send_inputs(items)


user32.OpenClipboard.argtypes = [wintypes.HWND]
user32.GetClipboardData.argtypes = [wintypes.UINT]
user32.GetClipboardData.restype = wintypes.HANDLE
user32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
user32.SetClipboardData.restype = wintypes.HANDLE
kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
kernel32.GlobalLock.restype = ctypes.c_void_p
kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]

CF_UNICODETEXT = 13
GMEM_MOVEABLE = 0x0002


def get_clipboard_text() -> str:
    if not user32.OpenClipboard(None):
        return ''
    try:
        h = user32.GetClipboardData(CF_UNICODETEXT)
        if not h:
            return ''
        ptr = kernel32.GlobalLock(h)
        if not ptr:
            return ''
        try:
            return ctypes.wstring_at(ptr)
        finally:
            kernel32.GlobalUnlock(h)
    finally:
        user32.CloseClipboard()


def set_clipboard_text(text: str) -> bool:
    if not user32.OpenClipboard(None):
        return False
    try:
        user32.EmptyClipboard()
        raw = (text + '\0').encode('utf-16-le')
        h = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(raw))
        if not h:
            return False
        ptr = kernel32.GlobalLock(h)
        if not ptr:
            return False
        try:
            ctypes.memmove(ptr, raw, len(raw))
        finally:
            kernel32.GlobalUnlock(h)
        user32.SetClipboardData(CF_UNICODETEXT, h)
        return True
    finally:
        user32.CloseClipboard()


def send_chord(mods: list[int], vk: int) -> None:
    items = []
    for m in mods:
        items.append(INPUT(type=INPUT_KEYBOARD, u=_INPUT_UNION(
            ki=KEYBDINPUT(wVk=m, wScan=0, dwFlags=0, time=0, dwExtraInfo=MSKB_EXTRA_INFO)
        )))
    items.append(INPUT(type=INPUT_KEYBOARD, u=_INPUT_UNION(
        ki=KEYBDINPUT(wVk=vk, wScan=0, dwFlags=0, time=0, dwExtraInfo=MSKB_EXTRA_INFO)
    )))
    items.append(INPUT(type=INPUT_KEYBOARD, u=_INPUT_UNION(
        ki=KEYBDINPUT(wVk=vk, wScan=0, dwFlags=KEYEVENTF_KEYUP, time=0, dwExtraInfo=MSKB_EXTRA_INFO)
    )))
    for m in reversed(mods):
        items.append(INPUT(type=INPUT_KEYBOARD, u=_INPUT_UNION(
            ki=KEYBDINPUT(wVk=m, wScan=0, dwFlags=KEYEVENTF_KEYUP, time=0, dwExtraInfo=MSKB_EXTRA_INFO)
        )))
    _send_inputs(items)


def send_text(text: str) -> None:
    items = []
    for ch in text:
        code = ord(ch)
        items.append(INPUT(type=INPUT_KEYBOARD, u=_INPUT_UNION(
            ki=KEYBDINPUT(wVk=0, wScan=code, dwFlags=KEYEVENTF_UNICODE, time=0, dwExtraInfo=MSKB_EXTRA_INFO)
        )))
        items.append(INPUT(type=INPUT_KEYBOARD, u=_INPUT_UNION(
            ki=KEYBDINPUT(wVk=0, wScan=code, dwFlags=KEYEVENTF_UNICODE | KEYEVENTF_KEYUP, time=0, dwExtraInfo=MSKB_EXTRA_INFO)
        )))
    _send_inputs(items)


def send_enter(shift: bool = False) -> None:
    if shift:
        send_chord([VK_SHIFT], VK_RETURN)
    else:
        send_chord([], VK_RETURN)


class KeyboardHook:
    def __init__(self, on_keydown, on_mouse_click=None, on_injected_nav=None, on_error=None):
        self._on_keydown = on_keydown
        self._on_mouse_click = on_mouse_click
        self._on_injected_nav = on_injected_nav
        self._on_error = on_error
        self._hook = None
        self._mouse_hook = None
        self._proc = None
        self._mouse_proc = None
        self._thread_id = None
        self._thread = None
        self._mouse_ev = threading.Event()
        self._running = False

    def start(self) -> None:
        self._running = True
        if self._on_mouse_click:
            threading.Thread(target=self._mouse_dispatch_loop, daemon=True, name='mouse-dispatch').start()
        self._thread = threading.Thread(target=self._run, daemon=True, name='kbd-hook')
        self._thread.start()

    def stop(self) -> None:
        self._running = False
        self._mouse_ev.set()
        if self._thread_id:
            user32.PostThreadMessageW(self._thread_id, 0x0012, 0, 0)  # WM_QUIT

    def _mouse_dispatch_loop(self) -> None:
        while self._running:
            self._mouse_ev.wait()
            if not self._running:
                break
            self._mouse_ev.clear()
            if self._on_mouse_click:
                try:
                    self._on_mouse_click()
                except Exception:
                    pass

    def _run(self) -> None:
        self._thread_id = kernel32.GetCurrentThreadId()

        def low_level(nCode, wParam, lParam):
            if nCode == 0 and wParam in (WM_KEYDOWN, WM_SYSKEYDOWN):
                kb = ctypes.cast(lParam, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
                if kb.dwExtraInfo != MSKB_EXTRA_INFO:
                    if not (kb.flags & LLKHF_INJECTED):
                        try:
                            if self._on_keydown(kb.vkCode, kb.scanCode):
                                return 1
                        except Exception as exc:
                            if self._on_error:
                                self._on_error(exc)
                    elif self._on_injected_nav and (kb.vkCode == VK_RETURN or kb.vkCode in NAV_VKS):
                        try:
                            self._on_injected_nav(kb.vkCode)
                        except Exception:
                            pass
            return user32.CallNextHookEx(self._hook, nCode, wParam, lParam)

        def mouse_low_level(nCode, wParam, lParam):
            if nCode == 0 and wParam in (WM_LBUTTONDOWN, WM_RBUTTONDOWN):
                self._mouse_ev.set()
            return user32.CallNextHookEx(self._mouse_hook, nCode, wParam, lParam)

        self._proc = HOOKPROC(low_level)
        self._hook = user32.SetWindowsHookExW(WH_KEYBOARD_LL, self._proc, None, 0)
        if self._on_mouse_click:
            self._mouse_proc = HOOKPROC(mouse_low_level)
            self._mouse_hook = user32.SetWindowsHookExW(WH_MOUSE_LL, self._mouse_proc, None, 0)
        msg = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))
        if self._hook:
            user32.UnhookWindowsHookEx(self._hook)
            self._hook = None
        if self._mouse_hook:
            user32.UnhookWindowsHookEx(self._mouse_hook)
            self._mouse_hook = None
