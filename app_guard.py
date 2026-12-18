"""Foreground app awareness & Password field guard.
Auto-pauses typing assistant inside terminals, IDEs, games, or UIA password fields."""
import ctypes
from ctypes import wintypes
import time

user32 = ctypes.WinDLL('user32', use_last_error=True)
kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)

PROCESS_QUERY_LIMITED_INFORMATION = 0x1000

DEFAULT_IGNORED_APPS = {
    'cmd.exe',
    'powershell.exe',
    'pwsh.exe',
    'windowsterminal.exe',
    'wt.exe',
    'conhost.exe',
    'mintty.exe',
    'code.exe',
    'pycharm64.exe',
    'idea64.exe',
    'webstorm64.exe',
    'clion64.exe',
    'rider64.exe',
    'devenv.exe',
    'sublime_text.exe',
    'putty.exe',
    'mobaxterm.exe',
    'keepass.exe',
    'keepassxc.exe',
    '1password.exe',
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
            path = buf.value
            return path.rsplit('\\', 1)[-1].lower()
    finally:
        kernel32.CloseHandle(h)
    return ''


class AppGuard:
    def __init__(self):
        self._uia = None
        self._uia_tried = False
        self._hwnd_proc: dict[int, str] = {}
        self._last_pw_ts = 0.0
        self._last_pw_hwnd = 0
        self._last_pw_val = False

    def _ensure_uia(self) -> None:
        if self._uia_tried:
            return
        self._uia_tried = True
        try:
            import comtypes
            import comtypes.client
            comtypes.CoInitialize()
            mod = comtypes.client.GetModule('UIAutomationCore.dll')
            self._uia = comtypes.CoCreateInstance(mod.CUIAutomation._reg_clsid_, interface=mod.IUIAutomation)
        except Exception:
            self._uia = None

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

    def is_ignored_app(self, hwnd: int, ignored_set: set[str]) -> bool:
        proc = self.active_app(hwnd)
        return bool(proc and proc in ignored_set)

    def is_password_field(self, hwnd: int) -> bool:
        """Cached UIA IsPassword check (~0 ms during typing, refreshes on window change or every 1.2s)."""
        now = time.monotonic()
        if hwnd == self._last_pw_hwnd and (now - self._last_pw_ts) < 1.2:
            return self._last_pw_val
        self._last_pw_hwnd = hwnd
        self._last_pw_ts = now
        self._last_pw_val = False
        self._ensure_uia()
        if not self._uia:
            return False
        try:
            el = self._uia.GetFocusedElement()
            if el:
                if bool(el.CurrentIsPassword):
                    self._last_pw_val = True
                    return True
                name = (el.CurrentName or '').lower()
                if any(k in name for k in ('password', 'пароль', 'passcode', 'pin-код', 'пин-код')):
                    self._last_pw_val = True
                    return True
        except Exception:
            pass
        return False
