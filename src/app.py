import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path
from PIL import Image, ImageDraw
import pystray

from app_guard import AppGuard, DEFAULT_IGNORED_APPS
from hud import FloatingHUD
from layout_switcher import LayoutSwitcher, switch_window_layout
from personal_memory import PersonalMemory
from rgb_engine import OpenRGBController
from ru_engine_native import NativeEnglishEngine, NativeRussianEngine, is_ru_char
from settings_ui import SettingsWindow
from pearl_bridge import PearlBridge, CHILD, SELF_TEST, smoke_test
from typograph import can_replace_dash, smart_quote
from updater import APP_VERSION, AUTO_CHECK_INTERVAL_SEC, ProModelInstaller, ReleaseUpdater
from win_input import (
    EDIT_NAV_VKS,
    KeyboardHook,
    MOD_VKS,
    NAV_VKS,
    VK_BACK,
    VK_CONTROL,
    VK_HOME,
    VK_LWIN,
    VK_MENU,
    VK_RETURN,
    VK_RWIN,
    VK_SHIFT,
    VK_SPACE,
    VK_TAB,
    get_clipboard_text,
    get_foreground_hwnd,
    get_window_title,
    is_down,
    is_russian_layout,
    send_backspaces,
    send_chord,
    send_enter,
    send_text,
    set_clipboard_text,
    vk_to_char,
)

APP_NAME = 'Tolk'
FROZEN = getattr(sys, 'frozen', False)
BASE_DIR = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent)) if FROZEN else Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR if SELF_TEST else (Path(os.environ.get('APPDATA', str(BASE_DIR))) / 'Tolk') if FROZEN else BASE_DIR
DATA_DIR.mkdir(parents=True, exist_ok=True)
CONFIG_PATH = DATA_DIR / 'config.json'
STATS_PATH = DATA_DIR / 'stats.json'
LOG_PATH = DATA_DIR / 'debug.log'
FLAG_PATH = DATA_DIR / 'open_ui.flag'
ICON_PATH = (BASE_DIR / 'tolk.ico') if FROZEN else (Path(__file__).resolve().parent / 'tolk.ico')
SPACE_URL = 'https://huggingface.co/spaces/Pulse114/tolk'
STARTUP_LNK = Path(os.environ.get('APPDATA', '')) / 'Microsoft' / 'Windows' / 'Start Menu' / 'Programs' / 'Startup' / 'Tolk.lnk'
AUTORUN_REG_PATH = r'Software\Microsoft\Windows\CurrentVersion\Run'
AUTORUN_VALUE = 'Tolk'


_FILE_LOG_ENABLED = False


def set_file_logging(enabled: bool) -> None:
    global _FILE_LOG_ENABLED
    _FILE_LOG_ENABLED = bool(enabled)
    if not _FILE_LOG_ENABLED:
        try:
            LOG_PATH.unlink(missing_ok=True)
        except OSError:
            pass


def log(msg: str) -> None:
    if not _FILE_LOG_ENABLED:
        return
    try:
        with LOG_PATH.open('a', encoding='utf-8') as f:
            f.write(f'{time.strftime("%H:%M:%S")} {msg}\n')
    except OSError:
        pass

DEFAULT_CONFIG = {
    'pearl_theme': 'light', 'pearl_motion': True, 'pearl_compact': False,
    'rgb_count': 3, 'remember_reverts': True,
    'enabled': True,
    'autocomplete': True,
    'multi_word': True,
    'autofix': True,
    'pro_model': True,
    'eyo_fikator': True,
    'grammar_fix': True,
    'typograph': True,
    'layout_switch': True,
    'guard': True,
    'tone_guard': True,
    'app_guard': True,
    'personal_memory': True,
    'rgb_enabled': True,
    'hud': True,
    'en_enabled': True,
    'ru_enabled': True,
    'pause_ms': 320,
    'guard_hold_sec': 3.0,
    'hud_position': 'caret',
    'hud_ttl_ms': 4500,
    'hud_alpha': 0.95,
    'auto_check_updates': False,
    'debug_log_to_disk': False,
    'last_update_check_ts': 0.0,
    'ignored_apps': sorted(DEFAULT_IGNORED_APPS),
}


def load_config() -> dict:
    cfg = dict(DEFAULT_CONFIG)
    if CONFIG_PATH.exists():
        try:
            cfg.update(json.loads(CONFIG_PATH.read_text(encoding='utf-8')))
        except Exception:
            pass
    return cfg


_config_lock = threading.Lock()


def save_config(cfg: dict) -> None:
    with _config_lock:
        tmp = CONFIG_PATH.with_suffix('.tmp')
        try:
            tmp.write_text(json.dumps(dict(cfg), indent=2, ensure_ascii=False), encoding='utf-8')
            os.replace(tmp, CONFIG_PATH)
        except OSError:
            log('Settings could not be saved')


DEFAULT_STATS = {'completed': 0, 'fixed': 0, 'switched': 0, 'guarded': 0}


def load_stats() -> dict:
    st = dict(DEFAULT_STATS)
    if STATS_PATH.exists():
        try:
            data = json.loads(STATS_PATH.read_text(encoding='utf-8'))
            if isinstance(data, dict):
                for k in DEFAULT_STATS:
                    st[k] = max(0, int(data.get(k, 0)))
                if isinstance(data.get('since'), str) and data['since']:
                    st['since'] = data['since']
        except Exception:
            pass
    if 'since' not in st:
        st['since'] = time.strftime('%d.%m.%Y')
    return st


def save_stats(st: dict) -> None:
    try:
        tmp = STATS_PATH.with_suffix('.tmp')
        tmp.write_text(json.dumps(st, indent=2, ensure_ascii=False), encoding='utf-8')
        os.replace(tmp, STATS_PATH)
    except Exception:
        pass


def make_tray_icon(active: bool = True) -> Image.Image:
    """Draw the crisp Tolk Signal (T.) hardware mark for the Windows tray."""
    img = Image.new('RGBA', (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([2, 2, 62, 62], radius=14, fill=(20, 15, 12, 255), outline=(56, 44, 38, 255), width=2)
    ink = (240, 234, 225, 255) if active else (130, 120, 112, 255)
    sig = (244, 86, 47, 255) if active else (130, 120, 112, 255)
    d.rounded_rectangle([12, 12, 52, 23], radius=4, fill=ink)
    d.rounded_rectangle([27, 27, 38, 52], radius=4, fill=ink)
    d.ellipse([41, 40, 53, 52], fill=sig)
    return img


class MakesSenseApp:
    def __init__(self, start_minimized: bool = False):
        self.app_name = APP_NAME
        self.base_dir = BASE_DIR
        self.data_dir = DATA_DIR
        self.icon_path = ICON_PATH
        self.space_url = SPACE_URL
        self.start_minimized = start_minimized
        self.cfg = load_config()
        set_file_logging(bool(self.cfg.get('debug_log_to_disk', False)))
        self.stats = load_stats()
        self._stats_lock = threading.Lock()
        self._stats_io_lock = threading.Lock()
        if not STATS_PATH.exists():
            save_stats(self.stats)
        self.recent_events: list[str] = []
        self.memory = PersonalMemory(DATA_DIR / 'personal_memory.json')
        self.app_guard = AppGuard()
        self._ignored_set = {a.lower() for a in self.cfg.get('ignored_apps', DEFAULT_IGNORED_APPS)}
        self.ru = NativeRussianEngine(BASE_DIR / 'engine', user_path=DATA_DIR / 'user_words.txt')
        self.en = NativeEnglishEngine(self.ru)
        self.ru.hold_sec = float(self.cfg.get('guard_hold_sec', 3.0))
        self.en.hold_sec = self.ru.hold_sec
        self.ru.tone_guard_enabled = bool(self.cfg.get('tone_guard', True))
        self.ru.memory = self.memory if self.cfg.get('personal_memory', True) else None
        self.ru.set_options(
            eyo=self.cfg.get('eyo_fikator', True),
            grammar=self.cfg.get('grammar_fix', True),
            multi_word=self.cfg.get('multi_word', True),
        )
        pro_candidates = [
            BASE_DIR / 'engine' / 'ru_phrase_pro.bin',
            DATA_DIR / 'ru_phrase_pro.bin',
        ]
        if FROZEN:
            exe_dir = Path(sys.executable).parent
            pro_candidates += [exe_dir / 'engine' / 'ru_phrase_pro.bin', exe_dir / 'ru_phrase_pro.bin']
        pro_file = next((p for p in pro_candidates if p.exists()), None)
        if pro_file is not None:
            self.ru.pro_path = pro_file
            self.ru.pro_available = True
            self.ru.set_pro_mode(bool(self.cfg.get('pro_model', True)), pro_path=pro_file)
        self.layout = LayoutSwitcher(self.ru, BASE_DIR / 'engine' / 'en_50k.txt', en_engine=self.en)
        self.rgb = OpenRGBController()
        self.rgb.enabled = bool(self.cfg.get('rgb_enabled', True))
        self.updater = ReleaseUpdater(
            APP_VERSION,
            is_frozen=FROZEN,
            on_available=self._on_update_available,
            on_shutdown=self.shutdown,
            on_log=self._record,
        )
        self.pro_installer = ProModelInstaller(
            DATA_DIR,
            current_version=APP_VERSION,
            on_installed=self._on_pro_installed,
            on_log=self._record,
        )
        self.settings_ui = SettingsWindow(self)
        self.pearl = PearlBridge(self) if CHILD else None
        self.rgb.prediction_count = self.cfg.get('rgb_count', 3)
        self.hud = FloatingHUD(on_open_settings=self.pearl.open if self.pearl else self.settings_ui.open, flag_path=FLAG_PATH)
        self.hud.apply_style(self.cfg['hud'], self.cfg.get('hud_position', 'caret'), self.cfg.get('hud_alpha', 0.95))
        self.hook = KeyboardHook(
            self._on_keydown,
            on_mouse_click=self._on_mouse_click,
            on_injected_nav=lambda _vk: self._reset_context(),
            on_error=lambda e: self._record(f'HOOK_ERR: {e}'),
        )
        self._tray = None
        self._running = True
        self._last_hwnd = 0
        self._last_title = ''
        self._last_type_ts = 0.0
        self._pause_checked = True
        self._offering = False
        self._holding = False
        self._lang = 'en'
        self._raw_token = ''
        self._last_fix = None
        self._last_typograph = None
        self._dirty_word = False
        self._ctx_gen = 0
        self._pending_timers: list[threading.Timer] = []
        self._revert_counts: dict[str, int] = {}
        self._pending_learn: tuple[float, str] | None = None
        self._recent_fix_times: dict[str, list[float]] = {}
        self._rgb_pred_ev = threading.Event()
        self._rgb_pred_seq = 0

    def _record(self, msg: str) -> None:
        log(msg)
        self.recent_events.append(f'{time.strftime("%H:%M:%S")}  {msg}')
        if len(self.recent_events) > 50:
            self.recent_events = self.recent_events[-50:]

    def _bump_stat(self, key: str, delta: int = 1) -> None:
        with self._stats_lock:
            self.stats[key] = max(0, int(self.stats.get(key, 0)) + delta)
            snap = dict(self.stats)
        threading.Thread(target=self._flush_stats, args=(snap,), daemon=True).start()

    def _flush_stats(self, snap: dict | None = None) -> None:
        with self._stats_io_lock:
            if snap is None:
                with self._stats_lock:
                    snap = dict(self.stats)
            save_stats(snap)

    def update_setting(self, key: str, val) -> None:
        self.cfg[key] = val
        save_config(self.cfg)
        if key == 'rgb_count':
            self.rgb.prediction_count = int(val)
        elif key == 'guard_hold_sec':
            self.ru.hold_sec = float(val)
            self.en.hold_sec = float(val)
        elif key == 'rgb_enabled':
            self.rgb.enabled = bool(val)
            self.rgb._wake_ev.set()
        elif key == 'tone_guard':
            self.ru.tone_guard_enabled = bool(val)
        elif key == 'personal_memory':
            self.ru.memory = self.memory if val else None
        elif key == 'debug_log_to_disk':
            set_file_logging(bool(val))
        elif key == 'pro_model':
            active = self.ru.set_pro_mode(bool(val))
            self._record(f'MODEL: {"Tolk Pro (BPE v4)" if active else "Tolk Standard (v3)"}')
        elif key in ('eyo_fikator', 'grammar_fix', 'multi_word'):
            if hasattr(self.ru, 'set_options'):
                self.ru.set_options(
                    eyo=self.cfg.get('eyo_fikator', True),
                    grammar=self.cfg.get('grammar_fix', True),
                    multi_word=self.cfg.get('multi_word', True),
                )
        elif key == 'ignored_apps':
            self._ignored_set = {a.strip().lower() for a in val if a.strip()}
        if key in ('hud', 'hud_position', 'hud_alpha'):
            self.hud.apply_style(self.cfg['hud'], self.cfg.get('hud_position', 'caret'), self.cfg.get('hud_alpha', 0.95))
        if key == 'enabled':
            self._reset_context()
            if self._tray:
                self._tray.icon = make_tray_icon(self.cfg['enabled'])

    def is_autostart_enabled(self) -> bool:
        if AUTORUN_VALUE and os.name == 'nt':
            try:
                import winreg
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, AUTORUN_REG_PATH, 0, winreg.KEY_READ) as k:
                    val, _ = winreg.QueryValueEx(k, AUTORUN_VALUE)
                    if str(val or '').strip():
                        return True
            except OSError:
                pass
        return STARTUP_LNK.exists()

    def set_autostart(self, enabled: bool) -> None:
        # Clean up legacy Startup .lnk shortcut so Tolk never spawns twice or invokes PowerShell.
        try:
            STARTUP_LNK.unlink(missing_ok=True)
        except Exception:
            pass
        if not AUTORUN_VALUE or os.name != 'nt':
            return
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, AUTORUN_REG_PATH, 0, winreg.KEY_SET_VALUE) as k:
                if not enabled:
                    try:
                        winreg.DeleteValue(k, AUTORUN_VALUE)
                    except FileNotFoundError:
                        pass
                    return
                if FROZEN:
                    target = str(Path(sys.executable).with_name('Tolk.exe'))
                    cmd = f'"{target}" --minimized'
                else:
                    pyw = shutil.which('pythonw.exe') or sys.executable.replace('python.exe', 'pythonw.exe')
                    cmd = f'"{pyw}" "{Path(__file__).resolve()}" --minimized'
                winreg.SetValueEx(k, AUTORUN_VALUE, 0, winreg.REG_SZ, cmd)
        except Exception as e:
            self._record(f'AUTOSTART_ERR: {e}')

    def preview_hud(self) -> None:
        self.hud.show_event('suggest', 'доброе утр[о, как дела]', 'Tab — вставить (96%, 0.8 мс)', ttl_ms=int(self.cfg.get('hud_ttl_ms', 4500)))

    def _on_update_available(self, tag: str, _url: str) -> None:
        self.hud.show_event('status', f'Доступен Tolk {tag}', 'Открой настройки → Обновить', ttl_ms=5500)

    def check_updates_manual(self) -> None:
        self.cfg['last_update_check_ts'] = time.time()
        save_config(self.cfg)
        self.updater.check_async(manual=True)

    def install_update(self) -> None:
        self.updater.install_async()

    def _on_pro_installed(self, pro_path: Path) -> bool:
        active = self.ru.set_pro_mode(True, pro_path=pro_path)
        if active:
            self.cfg['pro_model'] = True
            save_config(self.cfg)
            if self.pearl:
                self.pearl._last.clear()
            self._record('MODEL: Tolk Pro v5 installed and activated')
            self.hud.show_event('status', 'Модель Pro v5 подключена', '24K-BPE активна · перезапуск не нужен', ttl_ms=4200)
        return active

    def install_pro_model(self) -> bool:
        if self.ru.pro_available:
            self.update_setting('pro_model', True)
            return True
        return self.pro_installer.install_async()

    def _maybe_auto_check_updates(self) -> None:
        if not self._running or not self.cfg.get('auto_check_updates', False):
            return
        last_ts = float(self.cfg.get('last_update_check_ts', 0.0) or 0.0)
        if time.time() - last_ts < AUTO_CHECK_INTERVAL_SEC:
            return
        self.cfg['last_update_check_ts'] = time.time()
        save_config(self.cfg)
        self.updater.check_async(manual=False)

    def reset_context_manual(self) -> None:
        self._reset_context()
        self._record('RESET_CONTEXT')

    def _schedule(self, delay: float, fn, *args) -> None:
        gen = self._ctx_gen

        def runner() -> None:
            if gen != self._ctx_gen:
                return
            fn(*args)

        t = threading.Timer(delay, runner)
        self._pending_timers = [x for x in self._pending_timers if x.is_alive()]
        self._pending_timers.append(t)
        t.start()

    def _on_mouse_click(self) -> None:
        if not (self._raw_token or self._offering or self._holding or self._last_fix or self._pending_timers or self.ru.line or self.en.line):
            return
        self._reset_context()

    def _reset_context(self, dirty_word: bool = False) -> None:
        self._ctx_gen += 1
        for t in self._pending_timers:
            t.cancel()
        self._pending_timers.clear()
        self._offering = False
        self._holding = False
        self._pause_checked = True
        self._raw_token = ''
        self._last_fix = None
        self._last_typograph = None
        self._dirty_word = dirty_word
        self.en.reset()
        self.ru.reset()
        self.rgb.clear()
        self.hud.hide()

    def _toggle(self, key: str, label: str) -> None:
        self.cfg[key] = not self.cfg[key]
        save_config(self.cfg)
        if key == 'hud':
            self.hud.set_enabled(self.cfg['hud'])
        if key == 'enabled':
            self._reset_context()
            if self._tray:
                self._tray.icon = make_tray_icon(self.cfg['enabled'])
        state = 'ON' if self.cfg[key] else 'OFF'
        self.hud.show_event('status', f'{label}: {state}', 'Ctrl+Alt+M to toggle', ttl_ms=1800)

    def _on_keydown(self, vk: int, scan: int) -> bool:
        ctrl = is_down(VK_CONTROL) or is_down(0xA2) or is_down(0xA3)
        alt = is_down(VK_MENU) or is_down(0xA4) or is_down(0xA5)
        win = is_down(VK_LWIN) or is_down(VK_RWIN)
        shift = is_down(VK_SHIFT) or is_down(0xA0) or is_down(0xA1)

        if ctrl and alt and vk == ord('M'):
            threading.Thread(target=self._toggle, args=('enabled', 'Tolk'), daemon=True).start()
            return True

        if (ctrl and shift and not alt and vk == ord('L')) or vk == 0x13:  # Ctrl+Shift+L or Pause
            threading.Thread(target=self._convert_selection_hotkey, daemon=True).start()
            return True

        if not self.cfg['enabled'] or vk in MOD_VKS:
            return False

        hwnd = get_foreground_hwnd()
        if self.pearl and hwnd and hwnd == self.pearl.hwnd:
            if self._last_hwnd != hwnd:
                self._last_hwnd = hwnd
                self._reset_context()
            return False
        hud_hwnd = getattr(self.hud, '_hwnd', 0)
        if hwnd and hwnd != hud_hwnd:
            raw_title = get_window_title(hwnd)
            title = re.sub(r'^\(\d+\+?\)\s*|^[•●*]\s*|\s*\*$', '', raw_title).strip()
            now_ts = time.monotonic()
            if hwnd != self._last_hwnd:
                self._last_hwnd = hwnd
                self._last_title = title
                self._reset_context()
            elif title != self._last_title:
                self._last_title = title
                # Never slice a word in half when an app updates its title bar mid-typing!
                if not self._raw_token:
                    self._reset_context()
                elif self._last_type_ts and (now_ts - self._last_type_ts) > 5.0:
                    self._reset_context(dirty_word=True)
            elif self._last_type_ts:
                idle_s = now_ts - self._last_type_ts
                if not self._raw_token and idle_s > 15.0:
                    self._reset_context()
                elif self._raw_token and idle_s > 60.0:
                    self._reset_context(dirty_word=True)

        if self.cfg.get('app_guard', True):
            if self.app_guard.is_ignored_app(hwnd, self._ignored_set) or self.app_guard.is_password_field(hwnd):
                return False

        if ctrl or alt or win or vk in NAV_VKS:
            self._reset_context(dirty_word=(vk in EDIT_NAV_VKS))
            return False

        if vk == VK_TAB:
            if not self.cfg['autocomplete'] or not self._offering:
                self._reset_context()
                return False
            res = self.ru.on_tab() if self._lang == 'ru' else self.en.on_tab()
            self._offering = res.get('offering', False)
            if res.get('swallow') and res.get('accepted'):
                suffix = res['accepted']
                if self._raw_token and len(self._raw_token) >= 2 and self._raw_token.isupper():
                    suffix = suffix.upper()
                self._bump_stat('completed')
                self._record(f'TAB ({self._lang}): +{suffix!r}')
                self._last_fix = None
                self._raw_token = (self._raw_token + suffix).split()[-1][-32:] if (self._raw_token + suffix).strip() else ''
                self._schedule(0.008, send_text, suffix)
                self._trigger_rgb_predict()
                self.hud.hide()
                return True
            return False

        if vk == VK_RETURN:
            self._commit_pending_learn()
            pre_ru_line = self.ru.line
            pre_en_line = self.en.line
            guard_on = bool(self.cfg.get('guard', True)) and not shift
            if self._lang == 'ru':
                res = self.ru.on_enter(guard_enabled=guard_on)
            else:
                res = self.en.on_enter(guard_enabled=guard_on)
            if guard_on and res.get('swallow'):
                self._offering = False
                self._holding = True
                self._pause_checked = True
                reason = res.get('holdReason') or 'secret'
                self._bump_stat('guarded')
                self._record(f'GUARD ({self._lang}): {reason}')
                hold_s = self.cfg.get('guard_hold_sec', 3.0)
                self.rgb.pulse_guard(hold_s)
                self.hud.show_event('hold', f'HELD ({reason})', f'Нажми Enter ещё раз за {hold_s:.1f} сек, чтобы отправить', ttl_ms=int(hold_s * 1000) + 200)
                return True
            # Fix or layout-switch the final word before Enter (e.g. 'ghjljk;fq' + Enter -> 'продолжай')
            if self._raw_token and not self._dirty_word:
                tok_ent = self._raw_token
                if self.cfg.get('layout_switch', True) and not self.ru.has_exception(tok_ent):
                    sw = None
                    if all(ord(c) < 128 for c in tok_ent) and self.cfg.get('ru_enabled', True):
                        sw = self.layout.check_en_to_ru(tok_ent)
                    elif self.cfg.get('en_enabled', True) and any(is_ru_char(c) for c in tok_ent):
                        sw = self.layout.check_ru_to_en_priority(tok_ent)
                    if sw:
                        old_w, new_w, tlang = sw['oldWord'], sw['newWord'], sw['targetLang']
                        self._reset_context()
                        self._lang = tlang
                        self._schedule(0.004, self._apply_layout_switch, old_w, new_w, tlang, '\n', shift)
                        return True
                if self.cfg['autofix']:
                    in_ru_sent = len(pre_ru_line.strip().split()) >= 2
                    if self._lang == 'ru':
                        self.ru.line = pre_ru_line
                        fres = self.ru.on_char(' ')
                    else:
                        self.en.line = pre_en_line
                        fres = self.en.on_char(' ')
                    fix = fres.get('fix')
                    if fix:
                        old_w, new_w, conf = fix['oldWord'], fix['newWord'], fix.get('conf', 99)
                        self._reset_context()
                        self._schedule(0.004, self._apply_fix, old_w, new_w, conf, '\n', shift)
                        return True
                    if self.cfg.get('layout_switch', True) and not self.ru.has_exception(tok_ent):
                        sw = None
                        if all(ord(c) < 128 for c in tok_ent) and self.cfg.get('ru_enabled', True):
                            sw = self.layout.check_en_to_ru_fuzzy(tok_ent)
                        elif self.cfg.get('en_enabled', True) and any(is_ru_char(c) for c in tok_ent):
                            sw = self.layout.check_ru_to_en(tok_ent, in_ru_sentence=in_ru_sent)
                        if sw:
                            old_w, new_w, tlang = sw['oldWord'], sw['newWord'], sw['targetLang']
                            self._reset_context()
                            self._lang = tlang
                            self._schedule(0.004, self._apply_layout_switch, old_w, new_w, tlang, '\n', shift)
                            return True
            # Message was sent (or newline added): wipe EVERY piece of typing state and cancel pending fix timers!
            self._reset_context()
            return False

        if vk == VK_BACK:
            # Revert smart typograph («» / —) on immediate Backspace
            if self._last_typograph and not self._raw_token and (time.monotonic() - self._last_typograph[0]) < 5.0:
                _, old_s, new_s = self._last_typograph
                self._last_typograph = None
                self._schedule(0.006, self._revert_typograph, old_s, new_s)
                return True
            self._last_typograph = None
            # Revert ONLY if Backspace is pressed right after the fix (no new chars typed!)
            if self._last_fix and not self._raw_token and (time.monotonic() - self._last_fix[0]) < 5.0:
                _, old_w, new_w, lang, is_layout, delim = self._last_fix
                self._last_fix = None
                learned = False
                if self.cfg.get('remember_reverts', True) and lang == 'ru' and not is_layout and ' ' not in old_w:
                    key = old_w.lower().replace('ё', 'е')
                    self._revert_counts[key] = self._revert_counts.get(key, 0) + 1
                    prior_fixes = len(self._recent_fix_times.get(key, []))
                    if self._revert_counts[key] >= 2 or prior_fixes >= 2:
                        self.ru.learn_word(old_w)
                        learned = True
                        self._pending_learn = None
                    else:
                        self._pending_learn = (time.monotonic(), old_w)
                self._schedule(0.008, self._revert_fix, old_w, new_w, is_layout, learned, delim)
                return True
            self._last_fix = None
            # Second Backspace after a revert means the user is deleting the typo manually — don't learn it!
            if self._pending_learn and (time.monotonic() - self._pending_learn[0]) < 3.0:
                self._pending_learn = None
            cur_buf = self.ru.line if self._lang == 'ru' else self.en.line
            if not cur_buf:
                # Backspacing into unknown text to the left of our buffer: don't autofix partial tail!
                self._dirty_word = True
            self._raw_token = self._raw_token[:-1]
            if self._lang == 'ru':
                self.ru.on_backspace()
            else:
                self.en.on_backspace()
            self._offering = False
            self._holding = False
            self._last_type_ts = time.monotonic()
            self._pause_checked = False
            self._trigger_rgb_predict()
            self.hud.hide()
            return False

        ch = vk_to_char(vk, scan)
        if not ch:
            return False

        is_ru = is_ru_char(ch)
        is_ascii = 32 <= ord(ch) <= 126
        if not is_ru and not is_ascii:
            return False

        # Any new character typed immediately cancels the pending Backspace-undo of the previous fix!
        prev_fix = self._last_fix
        self._last_fix = None
        self._last_typograph = None
        self._commit_pending_learn()

        # Smart punctuation attach (like mobile keyboards): right after a Space-triggered fix/switch
        # ('привет '), pressing '.', ',', '!', '?', ':', ';', ')' removes the trailing space -> 'привет.'.
        if (
            prev_fix
            and not self._raw_token
            and not self._dirty_word
            and prev_fix[5] == ' '
            and (time.monotonic() - prev_fix[0]) < 5.0
            and ch in ('.', ',', '!', '?', ':', ';', ')')
        ):
            fix_lang = prev_fix[3]
            ru_now = is_russian_layout()
            layout_matches = (fix_lang == 'ru' and ru_now) or (fix_lang == 'en' and not ru_now)
            if layout_matches or ch in ('!', '?', ')'):
                if self._lang == 'ru' and self.ru.line.endswith(' '):
                    self.ru.line = (self.ru.line[:-1] + ch)[-128:]
                elif self._lang == 'en' and self.en.line.endswith(' '):
                    self.en.line = (self.en.line[:-1] + ch)[-128:]
                self._offering = False
                self._holding = False
                self._last_type_ts = time.monotonic()
                self._pause_checked = True
                self.hud.hide()
                self._schedule(0.008, self._apply_punct_attach, ch)
                return True

        # Russian smart typograph: "" -> «» and -- -> — (only when active window layout is Russian)
        ru_layout_now = is_russian_layout() if ch in ('"', '-') else False
        if ru_layout_now and self.cfg.get('typograph', True) and self.cfg.get('ru_enabled', True):
            if ch == '"':
                if self._lang != 'ru':
                    self._lang = 'ru'
                prev_ch = self.ru.line[-1] if self.ru.line else ''
                q = smart_quote(prev_ch)
                self.ru.line = (self.ru.line + q)[-128:]
                self._raw_token = ''
                self._dirty_word = False
                self._offering = False
                self._holding = False
                self._last_type_ts = time.monotonic()
                self._pause_checked = True
                self._last_typograph = (time.monotonic(), '"', q)
                self.hud.hide()
                self._schedule(0.004, self._apply_typograph, 0, q)
                return True
            if ch == '-' and can_replace_dash(self.ru.line):
                self._lang = 'ru'
                self.ru.line = (self.ru.line[:-1] + '—')[-128:]
                self._raw_token = ''
                self._dirty_word = False
                self._offering = False
                self._holding = False
                self._last_type_ts = time.monotonic()
                self._pause_checked = True
                self._last_typograph = (time.monotonic(), '--', '—')
                self.hud.hide()
                self._schedule(0.004, self._apply_typograph, 1, '—')
                return True
            if ch == '-' and self._lang != 'ru':
                self._lang = 'ru'
                self.ru.reset()

        is_delim = ch in (' ', ',', '.', '!', '?', ';', ':')
        is_layout_delim = ch in (' ', '!', ')')
        if self._dirty_word:
            # We are finishing a word whose prefix is unknown (after Left/Right/Delete or Backspace
            # into earlier text): ignore until the next delimiter so we never autofix a partial tail!
            # Keep EN-layout JCUKEN keys (';', ',', '.') from slicing words like 'ghjljk;fq' mid-token.
            self._last_type_ts = time.monotonic()
            self._pause_checked = True
            self.hud.hide()
            if ch in (' ', '!', '?') or (is_delim and is_russian_layout()):
                self._dirty_word = False
                self._raw_token = ''
                self.ru.reset()
                self.en.reset()
            return False

        # Check EN -> RU and priority TECH RU -> EN (e.g. 'пшерги' -> 'github') BEFORE typo fixes!
        tok_space = ''
        if is_layout_delim and self._raw_token:
            tok_space = self._raw_token
            self._raw_token = ''
            if self.cfg.get('layout_switch', True) and not self.ru.has_exception(tok_space) and all(ord(c) < 128 for c in tok_space) and self.cfg.get('ru_enabled', True):
                sw = self.layout.check_en_to_ru(tok_space)
                if sw:
                    old_w, new_w, tlang = sw['oldWord'], sw['newWord'], sw['targetLang']
                    self._lang = tlang
                    self.ru.line = (self.ru.line + new_w + ch)[-128:]
                    self._schedule(0.004, self._apply_layout_switch, old_w, new_w, tlang, ch)
                    return True
            elif self.cfg.get('layout_switch', True) and not self.ru.has_exception(tok_space) and self.cfg.get('en_enabled', True) and any(is_ru_char(c) for c in tok_space):
                sw = self.layout.check_ru_to_en_priority(tok_space)
                if sw:
                    old_w, new_w, tlang = sw['oldWord'], sw['newWord'], sw['targetLang']
                    self._lang = tlang
                    self.en.reset()
                    self._schedule(0.004, self._apply_layout_switch, old_w, new_w, tlang, ch)
                    return True
        elif is_layout_delim:
            self._raw_token = ''
        else:
            self._raw_token = (self._raw_token + ch)[-32:]

        if is_ru:
            if not self.cfg.get('ru_enabled', True):
                self._reset_context()
                return False
            if self._lang != 'ru':
                self._lang = 'ru'
                self.ru.reset()
            res = self.ru.on_char(ch)
        elif ch.isalpha():
            if not self.cfg.get('en_enabled', True):
                self._reset_context()
                return False
            if self._lang != 'en':
                self._lang = 'en'
                self.en.reset()
            res = self.en.on_char(ch)
        else:
            if self._lang == 'ru':
                if not self.cfg.get('ru_enabled', True):
                    return False
                res = self.ru.on_char(ch)
            else:
                if not self.cfg.get('en_enabled', True):
                    return False
                res = self.en.on_char(ch)

        self._offering = res.get('offering', False)
        self._holding = False
        self._last_type_ts = time.monotonic()
        self._pause_checked = (ch == ' ' and self._lang != 'ru')
        self._trigger_rgb_predict()
        if not self._offering:
            self.hud.hide()

        fix = res.get('fix')
        if self.cfg['autofix'] and fix and is_delim:
            old_w, new_w = fix['oldWord'], fix['newWord']
            self._raw_token = ''
            self._schedule(0.004, self._apply_fix, old_w, new_w, fix.get('conf', 99), ch)
            return True

        # Check fuzzy EN -> RU (+ 1 typo) and RU -> EN Layout Switcher AFTER native typo fixers found NO fix!
        if is_layout_delim and tok_space and self.cfg.get('layout_switch', True) and not self.ru.has_exception(tok_space):
            if all(ord(c) < 128 for c in tok_space) and self.cfg.get('ru_enabled', True):
                sw = self.layout.check_en_to_ru_fuzzy(tok_space)
                if sw:
                    old_w, new_w, tlang = sw['oldWord'], sw['newWord'], sw['targetLang']
                    self._lang = tlang
                    self.en.reset()
                    self.ru.line = (self.ru.line + new_w + ch)[-128:]
                    self._schedule(0.004, self._apply_layout_switch, old_w, new_w, tlang, ch)
                    return True
            elif self.cfg.get('en_enabled', True) and any(is_ru_char(c) for c in tok_space):
                in_ru_sent = len(self.ru.line.strip().split()) >= 2
                sw = self.layout.check_ru_to_en(tok_space, in_ru_sentence=in_ru_sent)
                if sw:
                    old_w, new_w, tlang = sw['oldWord'], sw['newWord'], sw['targetLang']
                    self._lang = tlang
                    self.en.reset()
                    self._schedule(0.004, self._apply_layout_switch, old_w, new_w, tlang, ch)
                    return True
        return False


    def _convert_selection_hotkey(self) -> None:
        """Convert selected text (or current line before cursor) between EN and RU layouts."""
        time.sleep(0.14)  # Let user release Ctrl/Shift
        old_clip = get_clipboard_text()
        marker = '__MS_SENTINEL_EMPTY__'
        set_clipboard_text(marker)
        send_chord([VK_CONTROL], ord('C'))
        time.sleep(0.06)
        txt = get_clipboard_text()
        if not txt or txt == marker:
            # Nothing selected -> select from cursor to start of line
            send_chord([VK_SHIFT], VK_HOME)
            time.sleep(0.04)
            send_chord([VK_CONTROL], ord('C'))
            time.sleep(0.06)
            txt = get_clipboard_text()
        if not txt or txt == marker:
            set_clipboard_text(old_clip)
            return
        converted, tlang = self.layout.convert_selection(txt)
        if not converted or converted == txt:
            set_clipboard_text(old_clip)
            return
        set_clipboard_text(converted)
        time.sleep(0.02)
        send_chord([VK_CONTROL], ord('V'))
        time.sleep(0.06)
        switch_window_layout(tlang)
        self._lang = tlang
        self._bump_stat('switched')
        self._record(f'HOTKEY_LAYOUT ({tlang.upper()}): {len(converted)} chars')
        self.hud.show_event('fix', f'Строка -> {tlang.upper()}', f'Раскладка → {tlang.upper()} | Ctrl+Shift+L', ttl_ms=2200)
        time.sleep(0.15)
        set_clipboard_text(old_clip)

    def _commit_pending_learn(self) -> None:
        if not self._pending_learn:
            return
        _, old_w = self._pending_learn
        self._pending_learn = None
        if len(old_w) >= 3 and ' ' not in old_w:
            self.ru.ignore_session_word(old_w)
            self._record(f'SESSION_IGNORE (ru): {old_w}')

    def _apply_fix(self, old_word: str, new_word: str, conf: int, delim: str = ' ', shift_enter: bool = False) -> None:
        if old_word and len(old_word) >= 2 and old_word.isupper():
            new_word = new_word.upper()
        elif old_word and old_word[0].isupper() and new_word and new_word[0].islower():
            new_word = new_word[0].upper() + new_word[1:]
        self._bump_stat('fixed')
        self._record(f'FIX ({self._lang}): {old_word} -> {new_word} ({conf}%)')
        now_m = time.monotonic()
        if delim != '\n':
            self._last_fix = (now_m, old_word, new_word, self._lang, False, delim)
        # Anti-fight: if user immediately retypes the exact same word (<12s) or 3x in 2min, back off!
        if self._lang == 'ru' and ' ' not in old_word and len(old_word) >= 3:
            key = old_word.lower().replace('ё', 'е')
            ts_list = [t for t in self._recent_fix_times.get(key, []) if now_m - t < 120.0]
            ts_list.append(now_m)
            self._recent_fix_times[key] = ts_list
            fast_repeat = len(ts_list) >= 2 and (ts_list[-1] - ts_list[-2]) < 12.0
            if fast_repeat or len(ts_list) >= 3:
                self.ru.ignore_session_word(old_word)
                self._record(f'ANTI_FIGHT (ru): backing off {old_word!r}')
        self.rgb.pulse_fix()
        send_backspaces(len(old_word))
        if delim == '\n':
            send_text(new_word)
            time.sleep(0.015)
            send_enter(shift=shift_enter)
        else:
            send_text(new_word + delim)
        self.hud.show_event('fix', f'{old_word} -> {new_word}', f'Уверенность: {conf}% | Backspace — отменить', ttl_ms=2600)

    def _apply_layout_switch(self, old_word: str, new_word: str, target_lang: str, delim: str = ' ', shift_enter: bool = False) -> None:
        self._bump_stat('switched')
        self._record(f'LAYOUT ({target_lang.upper()}): {old_word} -> {new_word}')
        if delim != '\n':
            self._last_fix = (time.monotonic(), old_word, new_word, target_lang, True, delim)
        self.rgb.pulse_fix()
        send_backspaces(len(old_word))
        if delim == '\n':
            send_text(new_word)
            switch_window_layout(target_lang)
            time.sleep(0.015)
            send_enter(shift=shift_enter)
        else:
            send_text(new_word + delim)
            switch_window_layout(target_lang)
        self.hud.show_event('fix', f'{old_word} -> {new_word}', f'Раскладка → {target_lang.upper()} | Backspace — отменить', ttl_ms=2600)

    def _apply_typograph(self, backspaces: int, text: str) -> None:
        if backspaces > 0:
            send_backspaces(backspaces)
        send_text(text)

    def _apply_punct_attach(self, ch: str) -> None:
        send_backspaces(1)
        send_text(ch)

    def _revert_typograph(self, old_s: str, new_s: str) -> None:
        if self.ru.line.endswith(new_s):
            self.ru.line = (self.ru.line[:-len(new_s)] + old_s)[-128:]
        send_backspaces(len(new_s))
        send_text(old_s)

    def _revert_fix(self, old_word: str, new_word: str, is_layout: bool = False, learned: bool = False, delim: str = ' ') -> None:
        self._bump_stat('switched' if is_layout else 'fixed', -1)
        self._record(f'REVERT: {new_word} -> {old_word}')
        if not is_layout:
            self.ru.revert_line(new_word, old_word, delim)
        send_backspaces(len(new_word) + len(delim))
        send_text(old_word + delim)
        sub = 'Слово добавлено в словарь' if learned else 'Возвращено (повторная отмена добавит в словарь)'
        self.hud.show_event('status', f'Отменено: {old_word}', sub, ttl_ms=2000)

    def _trigger_rgb_predict(self) -> None:
        if self.cfg.get('rgb_enabled', True):
            self._rgb_pred_seq += 1
            self._rgb_pred_ev.set()

    def _rgb_pred_loop(self) -> None:
        """Compute top-3 next-key predictions immediately on every keystroke for snappy RGB."""
        last_seq = 0
        while self._running:
            self._rgb_pred_ev.wait(timeout=0.5)
            self._rgb_pred_ev.clear()
            if not self._running or not self.cfg.get('enabled', True) or not self.cfg.get('rgb_enabled', True):
                continue
            seq = self._rgb_pred_seq
            if seq == last_seq or self._dirty_word:
                continue
            last_seq = seq
            lang = self._lang
            ctx_gen = self._ctx_gen
            try:
                if lang == 'ru':
                    if not self.cfg.get('ru_enabled', True):
                        continue
                    top_next = self.ru.predict_next_keys()
                else:
                    if not self.cfg.get('en_enabled', True):
                        continue
                    top_next = self.en.predict_next_keys()
            except Exception:
                continue
            if ctx_gen != self._ctx_gen:
                continue
            if top_next:
                self.rgb.set_next_predictions(top_next, lang=lang)
            else:
                self.rgb.clear()

    def _pause_loop(self) -> None:
        while self._running:
            time.sleep(0.04)
            if not self.cfg['enabled'] or not self.cfg['autocomplete'] or self._pause_checked:
                continue
            delay = max(0.15, self.cfg.get('pause_ms', 370) / 1000.0)
            if time.monotonic() - self._last_type_ts >= delay:
                self._pause_checked = True
                request = (self._last_type_ts, self._lang, self._ctx_gen)
                if self._lang == 'ru':
                    if not self.cfg.get('ru_enabled', True):
                        continue
                    res = self.ru.on_pause()
                    ctx = res.get('ctx', '')
                else:
                    if not self.cfg.get('en_enabled', True):
                        continue
                    res = self.en.on_pause()
                    ctx = res.get('ctx', '')
                if request != (self._last_type_ts, self._lang, self._ctx_gen) or not self._pause_checked:
                    continue
                self._offering = res.get('offering', False)
                sug = res.get('suggestion', '')
                top_next = res.get('next') or []
                self.rgb.set_next_predictions(top_next, lang=self._lang, offering_tab=bool(self._offering and sug))
                if self._offering and sug:
                    conf = res.get('conf')
                    ms = res.get('ms')
                    is_nw = res.get('next_word', False)
                    label = f'→ [{sug}]' if is_nw else f'{ctx}[{sug}]'
                    sub = f'Tab — вставить ({conf}%, {ms:.1f} мс)' if (conf and ms) else 'Tab — вставить'
                    self._record(f'SUGGEST ({self._lang}): {label}' + (f' ({conf}%)' if conf else ''))
                    self.hud.show_event('suggest', label, sub, ttl_ms=int(self.cfg.get('hud_ttl_ms', 4500)))

    def _run_tray(self) -> None:
        menu = pystray.Menu(
            pystray.MenuItem('Настройки...', lambda icon, item: self.hud.open_settings(), default=True),
            pystray.MenuItem(f'Проверить обновления (v{APP_VERSION})', lambda icon, item: (self.hud.open_settings(), self.check_updates_manual())),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(
                'Включено (Ctrl+Alt+M)',
                lambda icon, item: self._toggle('enabled', 'Tolk'),
                checked=lambda item: self.cfg['enabled'],
            ),
            pystray.MenuItem(
                'Автодополнение (Tab)',
                lambda icon, item: self._toggle('autocomplete', 'Autocomplete'),
                checked=lambda item: self.cfg['autocomplete'],
            ),
            pystray.MenuItem(
                'Исправление опечаток (Space)',
                lambda icon, item: self._toggle('autofix', 'Auto-fix'),
                checked=lambda item: self.cfg['autofix'],
            ),
            pystray.MenuItem(
                'Защита Enter (PIN / секреты)',
                lambda icon, item: self._toggle('guard', 'Enter Guard'),
                checked=lambda item: self.cfg['guard'],
            ),
            pystray.MenuItem(
                'Всплывающий HUD',
                lambda icon, item: self._toggle('hud', 'Floating HUD'),
                checked=lambda item: self.cfg['hud'],
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem('Сбросить контекст', lambda icon, item: self.reset_context_manual()),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem('Выход', lambda icon, item: self.shutdown()),
        )
        self._tray = pystray.Icon('tolk', make_tray_icon(self.cfg['enabled']), 'Tolk — локальная нейро-клавиатура (RU + EN)', menu)
        self._tray.run()

    def run(self) -> None:
        disk_log = bool(self.cfg.get('debug_log_to_disk', False))
        set_file_logging(disk_log)
        if disk_log:
            try:
                LOG_PATH.write_text('', encoding='utf-8')
            except OSError:
                pass
        self._record('STARTING Tolk (100% local Rust RU+EN)')
        if self.pearl:
            self.pearl.start()
        self.hook.start()
        threading.Thread(target=self._rgb_pred_loop, daemon=True, name='rgb-pred').start()
        threading.Thread(target=self._pause_loop, daemon=True, name='pause-poll').start()
        threading.Thread(target=self._run_tray, daemon=True, name='tray').start()
        if self.cfg.get('auto_check_updates', False):
            t = threading.Timer(8.0, self._maybe_auto_check_updates)
            t.daemon = True
            t.start()
        if self.start_minimized:
            self.hud.show_event('status', 'Tolk активен', 'Клик по иконке в трее — настройки | Ctrl+Alt+M — пауза', ttl_ms=3000)
        else:
            self.hud.open_settings()
        self.hud.run_mainloop()

    def shutdown(self) -> None:
        if not self._running:
            return
        self._running = False
        self._rgb_pred_ev.set()
        self._flush_stats()
        self.rgb.stop()
        if self.cfg.get('personal_memory', True):
            self.memory.save()
        self.recent_events.clear()
        self.app_guard.stop()
        self.hook.stop()
        if self._tray:
            self._tray.stop()
        self.hud.stop()


def main() -> None:
    import ctypes
    if FROZEN and not CHILD:
        subprocess.Popen([str(Path(sys.executable).with_name('Tolk.exe')), *sys.argv[1:]])
        return
    if SELF_TEST:
        raise SystemExit(smoke_test(BASE_DIR, DEFAULT_CONFIG, APP_VERSION))
    minimized = '--minimized' in sys.argv
    mutex = ctypes.windll.kernel32.CreateMutexW(None, False, 'TolkKeyboardWinMutex_v1')
    if ctypes.windll.kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
        if not minimized:
            try:
                FLAG_PATH.write_text('open', encoding='utf-8')
            except Exception:
                pass
        return
    app = MakesSenseApp(start_minimized=minimized)
    try:
        app.run()
    finally:
        if mutex:
            ctypes.windll.kernel32.CloseHandle(mutex)


if __name__ == '__main__':
    main()
