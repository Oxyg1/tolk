"""OpenRGB SDK Client + Live Virtual RGB Keyboard State Engine (zero external deps).
Talks directly to OpenRGB SDK Server (TCP 127.0.0.1:6742, protocol v3/v4) to light up
physical RGB keyboards (Sonix/Keychron/Razer/Corsair/Logitech/HyperX/Redragon/etc.)
with live AI next-key probabilities, Tab suggestions, Guard alerts, and Autofix pulses."""
import socket
import struct
import threading
import time

# Standard physical key IDs used by both OpenRGB LED matching and the Virtual RGB Keyboard UI
# Map Russian JCUKEN lowercase -> physical US QWERTY key ID
RU_TO_KEY = {
    'ё': '`', 'й': 'Q', 'ц': 'W', 'у': 'E', 'к': 'R', 'е': 'T', 'н': 'Y', 'г': 'U', 'ш': 'I',
    'щ': 'O', 'з': 'P', 'х': '[', 'ъ': ']', 'ф': 'A', 'ы': 'S', 'в': 'D', 'а': 'F', 'п': 'G',
    'р': 'H', 'о': 'J', 'л': 'K', 'д': 'L', 'ж': ';', 'э': "'", 'я': 'Z', 'ч': 'X', 'с': 'C',
    'м': 'V', 'и': 'B', 'т': 'N', 'ь': 'M', 'б': ',', 'ю': '.', ' ': 'SPACE',
}

EN_TO_KEY = {c: c.upper() for c in 'abcdefghijklmnopqrstuvwxyz'}
EN_TO_KEY[' '] = 'SPACE'

# OpenRGB SDK packet IDs
_MAGIC = b'ORGB'
_PKT_REQ_CTRL_COUNT = 0
_PKT_REQ_CTRL_DATA = 1
_PKT_REQ_PROTO_VER = 40
_PKT_SET_CLIENT_NAME = 50
_PKT_UPDATE_LEDS = 1050
_PKT_SET_CUSTOM_MODE = 1100

# Normalize OpenRGB LED name strings -> our canonical key ID
_OPENRGB_ALIASES = {
    'tab': 'TAB', 'enter': 'ENTER', 'return': 'ENTER', 'enter (iso)': 'ENTER',
    'space': 'SPACE', 'spacebar': 'SPACE', 'backspace': 'BACK',
    'left bracket': '[', '[': '[', 'right bracket': ']', ']': ']',
    'semicolon': ';', ';': ';', 'apostrophe': "'", "'": "'", 'quote': "'",
    'comma': ',', ',': ',', 'period': '.', '.': '.', 'slash': '/', '/': '/',
    'grave': '`', '`': '`', 'tilde': '`',
}


def _canon_led_name(raw: str) -> str | None:
    s = raw.strip().lower()
    if s.startswith('key:'):
        s = s[4:].strip()
    if s in _OPENRGB_ALIASES:
        return _OPENRGB_ALIASES[s]
    if len(s) == 1 and ('a' <= s <= 'z' or '0' <= s <= '9'):
        return s.upper()
    return None


def _pack_pkt(dev_idx: int, pkt_id: int, payload: bytes = b'') -> bytes:
    return _MAGIC + struct.pack('<III', dev_idx, pkt_id, len(payload)) + payload


def _recv_exact(sock: socket.socket, n: int) -> bytes:
    buf = bytearray()
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise ConnectionError('OpenRGB socket closed')
        buf.extend(chunk)
    return bytes(buf)


def _read_str(data: bytes, off: int) -> tuple[str, int]:
    ln = struct.unpack_from('<H', data, off)[0]
    off += 2
    s = data[off:off + ln].rstrip(b'\x00').decode('utf-8', errors='ignore')
    return s, off + ln


def _parse_controller_keyboard(data: bytes) -> dict | None:
    """Parse OpenRGB ControllerData packet; return info dict if device is a Keyboard (type=5)."""
    try:
        off = 4  # skip data_size
        dev_type = struct.unpack_from('<i', data, off)[0]
        off += 4
        name, off = _read_str(data, off)
        vendor, off = _read_str(data, off)
        desc, off = _read_str(data, off)
        ver, off = _read_str(data, off)
        serial, off = _read_str(data, off)
        loc, off = _read_str(data, off)
        # Skip modes
        num_modes = struct.unpack_from('<H', data, off)[0]
        off += 2 + 4  # + active_mode
        for _ in range(num_modes):
            _, off = _read_str(data, off)
            off += 4 * 9  # value, flags, speed_min..color_mode
            n_col = struct.unpack_from('<H', data, off)[0]
            off += 2 + n_col * 4
        # Skip zones
        num_zones = struct.unpack_from('<H', data, off)[0]
        off += 2
        for _ in range(num_zones):
            _, off = _read_str(data, off)
            off += 4 * 4  # type, leds_min, leds_max, leds_count
            mat_len = struct.unpack_from('<H', data, off)[0]
            off += 2 + mat_len
        # Read LEDs
        num_leds = struct.unpack_from('<H', data, off)[0]
        off += 2
        key_map: dict[str, int] = {}
        for idx in range(num_leds):
            lname, off = _read_str(data, off)
            off += 4  # led value
            ck = _canon_led_name(lname)
            if ck and ck not in key_map:
                key_map[ck] = idx
        if dev_type == 5 or len(key_map) >= 20:
            return {'name': name or vendor or 'RGB Keyboard', 'num_leds': num_leds, 'key_map': key_map}
    except Exception:
        return None
    return None


class OpenRGBController:
    """Thread-safe OpenRGB SDK TCP client + live virtual keyboard state mirror."""

    def __init__(self, host: str = '127.0.0.1', port: int = 6742):
        self.host = host
        self.port = port
        self.enabled = True
        self.connected = False
        self.device_name = 'Виртуальная клавиатура (OpenRGB не запущен)'
        self._lock = threading.Lock()
        self._sock: socket.socket | None = None
        self._dev_idx = -1
        self._num_leds = 0
        self._key_map: dict[str, int] = {}
        self._base_rgb = (18, 16, 15)  # Subtle warm charcoal ambient glow
        self._key_colors: dict[str, tuple[int, int, int]] = {}
        self._key_labels: dict[str, str] = {}
        self._pulse_until: dict[str, float] = {}
        self._status_msg = 'Ожидание OpenRGB SDK (порт 6742)'
        self._running = True
        self._last_try = 0.0
        threading.Thread(target=self._loop, daemon=True, name='rgb-loop').start()

    def connect_once(self) -> bool:
        try:
            s = socket.create_connection((self.host, self.port), timeout=0.6)
            s.settimeout(1.2)
            # 1. Client name + protocol version negotiation
            name_b = b'Tolk Neural Keyboard\x00'
            s.sendall(_pack_pkt(0, _PKT_SET_CLIENT_NAME, name_b))
            s.sendall(_pack_pkt(0, _PKT_REQ_PROTO_VER, struct.pack('<I', 3)))
            hdr = _recv_exact(s, 16)
            plen = struct.unpack_from('<I', hdr, 12)[0]
            if plen:
                _recv_exact(s, plen)
            # 2. Controller count
            s.sendall(_pack_pkt(0, _PKT_REQ_CTRL_COUNT))
            hdr = _recv_exact(s, 16)
            plen = struct.unpack_from('<I', hdr, 12)[0]
            body = _recv_exact(s, plen)
            n_dev = struct.unpack_from('<I', body, 0)[0]
            found = None
            found_idx = -1
            for i in range(n_dev):
                s.sendall(_pack_pkt(i, _PKT_REQ_CTRL_DATA, struct.pack('<I', 3)))
                hdr = _recv_exact(s, 16)
                plen = struct.unpack_from('<I', hdr, 12)[0]
                cdata = _recv_exact(s, plen)
                info = _parse_controller_keyboard(cdata)
                if info:
                    found = info
                    found_idx = i
                    break
            if not found:
                s.close()
                with self._lock:
                    self.connected = False
                    self._status_msg = f'OpenRGB подключён ({n_dev} устр.), но клавиатура не найдена'
                return False
            # Switch device to Direct / Custom mode so per-key LEDs update smoothly
            s.sendall(_pack_pkt(found_idx, _PKT_SET_CUSTOM_MODE))
            with self._lock:
                self._sock = s
                self._dev_idx = found_idx
                self._num_leds = found['num_leds']
                self._key_map = found['key_map']
                self.device_name = found['name']
                self.connected = True
                self._status_msg = f'OpenRGB: {found["name"]} ({len(found["key_map"])} клавиш)'
            return True
        except Exception:
            with self._lock:
                self.connected = False
                self._status_msg = 'OpenRGB SDK не найден (127.0.0.1:6742) — работает виртуальный режим'
            return False

    def set_next_predictions(self, top_next: list[tuple[str, int]], lang: str = 'ru', offering_tab: bool = False) -> None:
        """Light top-3 predicted next keys in warm AI amber + Tab in vivid emerald when ready."""
        now = time.monotonic()
        table = RU_TO_KEY if lang == 'ru' else EN_TO_KEY
        with self._lock:
            # Clear expired non-pulsing keys
            new_cols: dict[str, tuple[int, int, int]] = {}
            new_lbls: dict[str, str] = {}
            for k, t_end in list(self._pulse_until.items()):
                if t_end > now and k in self._key_colors:
                    new_cols[k] = self._key_colors[k]
                    if k in self._key_labels:
                        new_lbls[k] = self._key_labels[k]
                else:
                    self._pulse_until.pop(k, None)

            palette = [(244, 86, 47), (251, 146, 60), (250, 204, 21)]  # Brand signal orange -> amber -> gold
            for idx, (ch, pct) in enumerate(top_next[:3]):
                kid = table.get(ch.lower())
                if not kid or kid in new_cols:
                    continue
                scale = max(0.35, min(1.0, pct / 55.0))
                r, g, b = palette[min(idx, 2)]
                new_cols[kid] = (int(r * scale), int(g * scale), int(b * scale))
                new_lbls[kid] = f'{pct}%'

            if offering_tab and 'TAB' not in new_cols:
                new_cols['TAB'] = (34, 197, 94)  # Vivid emerald Tab cue
                new_lbls['TAB'] = 'TAB'

            self._key_colors = new_cols
            self._key_labels = new_lbls

    def pulse_key(self, key_id: str, rgb: tuple[int, int, int], duration_sec: float = 0.45, label: str = '') -> None:
        with self._lock:
            self._key_colors[key_id] = rgb
            if label:
                self._key_labels[key_id] = label
            self._pulse_until[key_id] = time.monotonic() + duration_sec

    def pulse_guard(self, hold_sec: float = 3.0) -> None:
        self.pulse_key('ENTER', (239, 68, 68), duration_sec=hold_sec, label='HOLD')

    def pulse_fix(self) -> None:
        self.pulse_key('SPACE', (16, 185, 129), duration_sec=0.35, label='FIX')

    def snapshot(self) -> dict:
        now = time.monotonic()
        with self._lock:
            cols = {}
            for k, rgb in self._key_colors.items():
                if k in self._pulse_until and self._pulse_until[k] < now:
                    continue
                cols[k] = rgb
            return {
                'connected': self.connected,
                'device': self.device_name,
                'status': self._status_msg,
                'colors': cols,
                'labels': dict(self._key_labels),
            }

    def _push_openrgb(self) -> None:
        with self._lock:
            if not self.enabled or not self.connected or not self._sock or self._num_leds <= 0:
                return
            sock = self._sock
            dev_idx = self._dev_idx
            n = self._num_leds
            kmap = self._key_map
            cols = dict(self._key_colors)
            base = self._base_rgb
        buf = bytearray(4 + 2 + n * 4)
        struct.pack_into('<IH', buf, 0, len(buf), n)
        br, bg, bb = base
        for i in range(n):
            struct.pack_into('<BBBB', buf, 6 + i * 4, br, bg, bb, 0)
        for kid, (r, g, b) in cols.items():
            idx = kmap.get(kid)
            if idx is not None and 0 <= idx < n:
                struct.pack_into('<BBBB', buf, 6 + idx * 4, r, g, b, 0)
        try:
            sock.sendall(_pack_pkt(dev_idx, _PKT_UPDATE_LEDS, bytes(buf)))
        except Exception:
            with self._lock:
                self.connected = False
                try:
                    sock.close()
                except Exception:
                    pass
                self._sock = None

    def _loop(self) -> None:
        while self._running:
            if self.enabled:
                if not self.connected and (time.monotonic() - self._last_try) >= 5.0:
                    self._last_try = time.monotonic()
                    self.connect_once()
                if self.connected:
                    self._push_openrgb()
            time.sleep(0.05)  # 20 FPS smooth updates

    def stop(self) -> None:
        self._running = False
        with self._lock:
            if self._sock:
                try:
                    self._sock.close()
                except Exception:
                    pass
                self._sock = None
