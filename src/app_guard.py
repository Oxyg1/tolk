"""Foreground app awareness & Password field guard.
Auto-pauses typing assistant inside terminals, IDEs, games, or password fields.
Never blocks WH_KEYBOARD_LL with synchronous COM/UIA RPC and never triggers
Chromium Accessibility Tree activation in Yandex Browser / Chrome / Edge."""
import ctypes
from ctypes import wintypes
import threading
import time

user32 = ctypes.WinDLL('user32', use_last_error=True)
kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)

PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
GWL_STYLE = -16
ES_PASSWORD = 0x0020


class _RECT(ctypes.Structure):
    _fields_ = [('left', ctypes.c_long), ('top', ctypes.c_long), ('right', ctypes.c_long), ('bottom', ctypes.c_long)]


class _GUITHREADINFO(ctypes.Structure):
    _fields_ = [
        ('cbSize', ctypes.c_uint), ('flags', ctypes.c_uint),
        ('hwndActive', ctypes.c_void_p), ('hwndFocus', ctypes.c_void_p),
        ('hwndCapture', ctypes.c_void_p), ('hwndMenuOwner', ctypes.c_void_p),
        ('hwndMoveSize', ctypes.c_void_p), ('hwndCaret', ctypes.c_void_p),
        ('rcCaret', _RECT),
    ]


# Chromium-based browsers enable full Accessibility Tree generation on the first
# UIA GetFocusedElement() probe, causing visible omnibox/UI freezes (esp. Yandex Browser).
CHROMIUM_BROWSERS = {
    'browser.exe',      # Yandex Browser
    'yandex.exe',
    'chrome.exe',
    'msedge.exe',
    'brave.exe',
    'opera.exe',
    'vivaldi.exe',
    'arc.exe',
    'chromium.exe',
    'centbrowser.exe',
}

_LOGIN_TITLE_HINTS = (
    'password', 'пароль', 'парол', 'passcode', 'pin-код', 'пин-код',
    'sign in', 'log in', 'login', 'авторизац', 'вход в ', 'вход —',
    'oauth', '2fa', 'passport', 'паспорт', 'оплата', 'checkout',
)

DEFAULT_IGNORED_APPS = {
    'cmd.exe', 'powershell.exe', 'pwsh.exe', 'windowsterminal.exe', 'wt.exe',
    'conhost.exe', 'mintty.exe', 'code.exe', 'pycharm64.exe', 'idea64.exe',
    'webstorm64.exe', 'clion64.exe', 'rider64.exe', 'devenv.exe', 'sublime_text.exe',
    'putty.exe', 'mobaxterm.exe', 'keepass.exe', 'keepassxc.exe', '1password.exe',
    'bitwarden.exe',
}


def get_process_name(hwnd: int) -> str:
    if not hwnd:
        return ''
    pid = wintypes.DWORD(0)
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if not pid.value:
        return ''
    h = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
    if not h:
        return ''
    try:
        buf = ctypes.create_unicode_buffer(512)
        size = wintypes.DWORD(512)
        if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
            return buf.value.rsplit('\\', 1)[-1].lower()
    finally:
        kernel32.CloseHandle(h)
    return ''


def _get_window_title_low(hwnd: int) -> str:
    if not hwnd:
        return ''
    buf = ctypes.create_unicode_buffer(256)
    n = user32.GetWindowTextW(hwnd, buf, 256)
    return buf.value[:n].lower() if n > 0 else ''


def _is_win32_es_password(hwnd: int) -> bool:
    """Instant (~0.01 ms) native Win32 ES_PASSWORD check without touching UIA."""
    if not hwnd:
        return False
    tid = user32.GetWindowThreadProcessId(hwnd, None)
    if not tid:
        return False
    gti = _GUITHREADINFO()
    gti.cbSize = ctypes.sizeof(_GUITHREADINFO)
    if user32.GetGUIThreadInfo(tid, ctypes.byref(gti)) and gti.hwndFocus:
        style = user32.GetWindowLongW(ctypes.c_void_p(gti.hwndFocus), GWL_STYLE)
        return bool(style & ES_PASSWORD)
    return False


class AppGuard:
    def __init__(self):
        self._hwnd_proc: dict[int, str] = {}
        self._pw_cache: dict[int, tuple[float, bool]] = {}
        self._probe_ev = threading.Event()
        self._probe_hwnd = 0
        self._running = True
        self._worker_started = False

    def _ensure_worker(self) -> None:
        if self._worker_started:
            return
        self._worker_started = True
        threading.Thread(target=self._uia_worker, daemon=True, name='appguard-uia').start()

    def stop(self) -> None:
        self._running = False
        self._probe_ev.set()

    def _uia_worker(self) -> None:
        uia = None
        try:
            import comtypes
            import comtypes.client
            comtypes.CoInitialize()
            mod = comtypes.client.GetModule('UIAutomationCore.dll')
            uia = comtypes.CoCreateInstance(mod.CUIAutomation._reg_clsid_, interface=mod.IUIAutomation)
        except Exception:
            return
        while self._running:
            self._probe_ev.wait()
            if not self._running:
                break
            self._probe_ev.clear()
            hwnd = self._probe_hwnd
            if not hwnd:
                continue
            val = False
            try:
                el = uia.GetFocusedElement()
                if el:
                    if bool(el.CurrentIsPassword):
                        val = True
                    else:
                        name = (el.CurrentName or '').lower()
                        if any(k in name for k in ('password', 'пароль', 'passcode', 'pin-код', 'пин-код')):
                            val = True
            except Exception:
                pass
            if len(self._pw_cache) > 128:
                self._pw_cache.clear()
            self._pw_cache[hwnd] = (time.monotonic(), val)

    def active_app(self, hwnd: int) -> str:
        if not hwnd:
            return ''
        proc = self._hwnd_proc.get(hwnd)
        if proc is None:
            proc = get_process_name(hwnd)
            if len(self._hwnd_proc) > 256:
                self._hwnd_proc.clear()
            self._hwnd_proc[hwnd] = proc
        return proc

    def is_chromium_browser(self, hwnd: int) -> bool:
        return self.active_app(hwnd) in CHROMIUM_BROWSERS

    def is_ignored_app(self, hwnd: int, ignored_set: set[str]) -> bool:
        proc = self.active_app(hwnd)
        return bool(proc and proc in ignored_set)

    def is_password_field(self, hwnd: int) -> bool:
        """Non-blocking password check (<0.02 ms in WH_KEYBOARD_LL).
        Never calls UIA on Chromium browsers so Yandex/Chrome omnibox never lags."""
        if not hwnd:
            return False
        if _is_win32_es_password(hwnd):
            return True
        if self.is_chromium_browser(hwnd):
            title = _get_window_title_low(hwnd)
            return any(k in title for k in _LOGIN_TITLE_HINTS)
        now = time.monotonic()
        cached = self._pw_cache.get(hwnd)
        if cached is not None and (now - cached[0]) < 1.5:
            return cached[1]
        self._pw_cache[hwnd] = (now, cached[1] if cached is not None else False)
        self._probe_hwnd = hwnd
        self._ensure_worker()
        self._probe_ev.set()
        return cached[1] if cached is not None else False
