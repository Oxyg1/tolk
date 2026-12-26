"""Native Windows HID RGB driver for AJAZZ AK980 / AK980 PRO (zero external deps).
Supports both USB wired mode (VID 0C45:8009, RAM-only real-time per-key RGB via
HidD_SetFeature 0x04 0x20) and 2.4G wireless dongle mode (VID 0C45:FEFE MI_03,
33-byte HID reports via WriteFile/ReadFile), plus clean lighting restore on exit."""
import ctypes
import ctypes.wintypes as w
import os
import sqlite3
import time

# USB & 2.4G identifiers from official AJAZZ AK980 config.xml
AJAZZ_USB_IDS = ((0x0C45, 0x8009), (0x05AC, 0x024F))
AJAZZ_24G_IDS = ((0x0C45, 0xFEFE),)

# Canonical key ID -> AJAZZ AK980 light_index (from layouts/rgb-keyboard.xml)
AK980_KEY_TO_LIGHT = {
    'ESC': 1, 'F1': 2, 'F2': 3, 'F3': 4, 'F4': 5, 'F5': 6, 'F6': 7, 'F7': 8,
    'F8': 9, 'F9': 10, 'F10': 11, 'F11': 12, 'F12': 13, 'DEL': 119,
    '`': 19, '1': 20, '2': 21, '3': 22, '4': 23, '5': 24, '6': 25, '7': 26,
    '8': 27, '9': 28, '0': 29, '-': 30, '=': 31, 'BACK': 103, 'HOME': 117,
    'TAB': 37, 'Q': 38, 'W': 39, 'E': 40, 'R': 41, 'T': 42, 'Y': 43, 'U': 44,
    'I': 45, 'O': 46, 'P': 47, '[': 48, ']': 49, '\\': 67, 'PGUP': 118,
    'CAPS': 55, 'A': 56, 'S': 57, 'D': 58, 'F': 59, 'G': 60, 'H': 61, 'J': 62,
    'K': 63, 'L': 64, ';': 65, "'": 66, 'ENTER': 85, 'PGDN': 121,
    'LSH': 73, 'Z': 74, 'X': 75, 'C': 76, 'V': 77, 'B': 78, 'N': 79, 'M': 80,
    ',': 81, '.': 82, '/': 83, 'RSH': 84, 'UP': 101,
    'CTRL': 91, 'WIN': 92, 'ALT': 93, 'SPACE': 94, 'FN': 96, 'RCTRL': 98,
    'LEFT': 99, 'DOWN': 100, 'RIGHT': 102,
    'NUM': 32, 'NP/': 33, 'NP*': 34, 'NP-': 122,
    'NP7': 50, 'NP8': 51, 'NP9': 52, 'NP+': 123,
    'NP4': 68, 'NP5': 69, 'NP6': 70,
    'NP1': 86, 'NP2': 87, 'NP3': 88, 'NPENTER': 106,
    'NP0': 104, 'NP.': 105,
}
# Ordered list of all 97 physical LED indices (matches rgb-keyboard.xml order)
AK980_ALL_LIGHT_INDICES = tuple(AK980_KEY_TO_LIGHT.values())

_INVALID_HANDLE = ctypes.c_void_p(-1).value
_DIGCF_PRESENT = 0x02
_DIGCF_DEVICEINTERFACE = 0x10
_GENERIC_RW = 0xC0000000
_FILE_SHARE_RW = 0x03
_OPEN_EXISTING = 0x03
_FILE_FLAG_OVERLAPPED = 0x40000000
_ERROR_IO_PENDING = 997

_setupapi = ctypes.WinDLL('setupapi', use_last_error=True)
_hid = ctypes.WinDLL('hid', use_last_error=True)
_k32 = ctypes.WinDLL('kernel32', use_last_error=True)
_setupapi.SetupDiGetClassDevsW.restype = ctypes.c_void_p
_k32.CreateFileW.restype = ctypes.c_void_p
_k32.CreateEventW.restype = ctypes.c_void_p
_k32.WaitForSingleObject.argtypes = [ctypes.c_void_p, w.DWORD]
_k32.CloseHandle.argtypes = [ctypes.c_void_p]
_k32.CancelIo.argtypes = [ctypes.c_void_p]
_k32.ResetEvent.argtypes = [ctypes.c_void_p]


class _GUID(ctypes.Structure):
    _fields_ = [
        ('Data1', w.DWORD), ('Data2', w.WORD),
        ('Data3', w.WORD), ('Data4', ctypes.c_ubyte * 8),
    ]


class _SP_IF_DATA(ctypes.Structure):
    _fields_ = [
        ('cbSize', w.DWORD), ('InterfaceClassGuid', _GUID),
        ('Flags', w.DWORD), ('Reserved', ctypes.POINTER(ctypes.c_ulong)),
    ]


class _HIDD_ATTRS(ctypes.Structure):
    _fields_ = [
        ('Size', w.ULONG), ('VendorID', ctypes.c_ushort),
        ('ProductID', ctypes.c_ushort), ('VersionNumber', ctypes.c_ushort),
    ]


class _HIDP_CAPS(ctypes.Structure):
    _fields_ = [
        ('Usage', ctypes.c_ushort), ('UsagePage', ctypes.c_ushort),
        ('InputReportByteLength', ctypes.c_ushort),
        ('OutputReportByteLength', ctypes.c_ushort),
        ('FeatureReportByteLength', ctypes.c_ushort),
        ('Reserved', ctypes.c_ushort * 17),
        ('NumLink', ctypes.c_ushort), ('NumInBtn', ctypes.c_ushort),
        ('NumInVal', ctypes.c_ushort), ('NumInIdx', ctypes.c_ushort),
        ('NumOutBtn', ctypes.c_ushort), ('NumOutVal', ctypes.c_ushort),
        ('NumOutIdx', ctypes.c_ushort), ('NumFeatBtn', ctypes.c_ushort),
        ('NumFeatVal', ctypes.c_ushort), ('NumFeatIdx', ctypes.c_ushort),
    ]


class _OVERLAPPED(ctypes.Structure):
    _fields_ = [
        ('Internal', ctypes.c_size_t), ('InternalHigh', ctypes.c_size_t),
        ('Offset', w.DWORD), ('OffsetHigh', w.DWORD), ('hEvent', ctypes.c_void_p),
    ]


def _read_saved_light_mode() -> tuple[int, int, int, int, int, int, int, int]:
    """Read active lighting mode from AJAZZ Driver SQLite DB for clean restore on exit.
    Returns (mode, r, g, b, colorful, brightness, speed, direction)."""
    default = (11, 255, 0, 0, 1, 5, 3, 0)
    local_app = os.environ.get('LOCALAPPDATA', '')
    if not local_app:
        return default
    db_dir = os.path.join(local_app, 'Device Driver Files', 'db')
    if not os.path.isdir(db_dir):
        return default
    try:
        for fn in os.listdir(db_dir):
            if fn.lower().endswith('_datav1.db') and ('ak980' in fn.lower() or 'ajazz' in fn.lower()):
                con = sqlite3.connect(f'file:{os.path.join(db_dir, fn)}?mode=ro', uri=True, timeout=0.5)
                row = con.execute(
                    'SELECT mode, brightness, speed, direction, colorful, color_value '
                    'FROM t_light_data WHERE status = 1 LIMIT 1'
                ).fetchone()
                con.close()
                if row:
                    mode, br, spd, dr, colf, colv = row
                    colv = int(colv or 0)
                    return (
                        int(mode), colv & 0xFF, (colv >> 8) & 0xFF, (colv >> 16) & 0xFF,
                        int(colf), int(br), int(spd), int(dr),
                    )
    except Exception:
        pass
    return default


def _enumerate_hid_paths() -> list[dict]:
    """Enumerate present Windows HID device interfaces matching AJAZZ AK980 VID/PIDs."""
    results = []
    guid = _GUID()
    _hid.HidD_GetHidGuid(ctypes.byref(guid))
    hdev = _setupapi.SetupDiGetClassDevsW(
        ctypes.byref(guid), None, None, _DIGCF_PRESENT | _DIGCF_DEVICEINTERFACE
    )
    if not hdev or hdev == _INVALID_HANDLE:
        return results
    try:
        ifd = _SP_IF_DATA(cbSize=ctypes.sizeof(_SP_IF_DATA))
        idx = 0
        detail_cb = 8 if ctypes.sizeof(ctypes.c_void_p) == 8 else 6
        while _setupapi.SetupDiEnumDeviceInterfaces(
            ctypes.c_void_p(hdev), None, ctypes.byref(guid), idx, ctypes.byref(ifd)
        ):
            idx += 1
            req = w.DWORD(0)
            _setupapi.SetupDiGetDeviceInterfaceDetailW(
                ctypes.c_void_p(hdev), ctypes.byref(ifd), None, 0, ctypes.byref(req), None
            )
            if req.value <= 4:
                continue
            buf = ctypes.create_string_buffer(req.value)
            ctypes.cast(buf, ctypes.POINTER(w.DWORD))[0] = detail_cb
            if not _setupapi.SetupDiGetDeviceInterfaceDetailW(
                ctypes.c_void_p(hdev), ctypes.byref(ifd), buf, req.value, None, None
            ):
                continue
            path = ctypes.wstring_at(ctypes.addressof(buf) + 4)
            low = path.lower()
            is_ble = ('vid&010c45_pid&fefe' in low) or ('00001812' in low and '0c45' in low)
            if 'vid_0c45' not in low and 'vid_05ac&pid_024f' not in low and not is_ble:
                continue
            h = _k32.CreateFileW(path, 0, _FILE_SHARE_RW, None, _OPEN_EXISTING, 0, None)
            if not h or h == _INVALID_HANDLE:
                continue
            try:
                attrs = _HIDD_ATTRS(Size=ctypes.sizeof(_HIDD_ATTRS))
                _hid.HidD_GetAttributes(ctypes.c_void_p(h), ctypes.byref(attrs))
                pp = ctypes.c_void_p()
                caps = _HIDP_CAPS()
                if _hid.HidD_GetPreparsedData(ctypes.c_void_p(h), ctypes.byref(pp)):
                    _hid.HidP_GetCaps(pp, ctypes.byref(caps))
                    _hid.HidD_FreePreparsedData(pp)
                results.append({
                    'path': path,
                    'vid': attrs.VendorID,
                    'pid': attrs.ProductID,
                    'in_len': caps.InputReportByteLength,
                    'out_len': caps.OutputReportByteLength,
                    'feat_len': caps.FeatureReportByteLength,
                    'usage_page': caps.UsagePage,
                    'is_ble': is_ble,
                })
            finally:
                _k32.CloseHandle(ctypes.c_void_p(h))
    finally:
        _setupapi.SetupDiDestroyDeviceInfoList(ctypes.c_void_p(hdev))
    return results


class AjazzAK980Device:
    """Direct HID RGB controller for AJAZZ AK980 (USB real-time + 2.4G wireless)."""

    def __init__(self):
        self._handle: int | None = None
        self.mode: str = ''  # 'usb' or '2.4g'
        self.device_name: str = ''
        self.hint_status: str = ''
        self._rx_buf = ctypes.create_string_buffer(33)
        self._rx_ev: int | None = None
        self._tx_ev: int | None = None
        self._rx_ov = _OVERLAPPED()
        self._rx_pending = False
        self._wl_mode_entered = False
        self._wl_last_buf: bytearray | None = None
        self._wl_last_push = 0.0
        self._touched_hw = False

    @staticmethod
    def _micro_wait(sec: float) -> None:
        end = time.perf_counter() + sec
        while time.perf_counter() < end:
            pass

    @property
    def connected(self) -> bool:
        return self._handle is not None and bool(self.mode)

    def _open_rw(self, path: str) -> int | None:
        h = _k32.CreateFileW(
            path, _GENERIC_RW, _FILE_SHARE_RW, None, _OPEN_EXISTING, _FILE_FLAG_OVERLAPPED, None
        )
        if not h or h == _INVALID_HANDLE:
            return None
        return h

    def _usb_fast_cmd(self, payload64: bytes) -> bool:
        """Send 64-byte USB feature command with 5ms delay and ACK check (DeviceDriver 0x44f0c0)."""
        if not self._handle:
            return False
        buf = bytearray(65)
        buf[1:1 + min(64, len(payload64))] = payload64[:64]
        raw = bytes(buf)
        for attempt in range(2):
            self._micro_wait(0.004)
            if not _hid.HidD_SetFeature(ctypes.c_void_p(self._handle), raw, 65):
                return False
            self._micro_wait(0.004)
            rbuf = ctypes.create_string_buffer(raw, 65)
            if not _hid.HidD_GetFeature(ctypes.c_void_p(self._handle), rbuf, 65):
                return False
            st = rbuf.raw[4]
            if st == 0x01:
                return True
            if st != 0xFF or attempt == 1:
                return False
        return False

    def _usb_std_cmd(self, payload64: bytes, wait_ack: bool = True, delay: float = 0.035) -> bool:
        """Send standard USB config feature command (DeviceDriver 0x44eed0)."""
        if not self._handle:
            return False
        buf = bytearray(65)
        buf[1:1 + min(64, len(payload64))] = payload64[:64]
        raw = bytes(buf)
        time.sleep(delay)
        if not _hid.HidD_SetFeature(ctypes.c_void_p(self._handle), raw, 65):
            return False
        if not wait_ack:
            return True
        time.sleep(delay)
        rbuf = ctypes.create_string_buffer(raw, 65)
        if not _hid.HidD_GetFeature(ctypes.c_void_p(self._handle), rbuf, 65):
            return False
        return rbuf.raw[4] == 0x01

    def _arm_wl_read(self) -> bool:
        if not self._handle or not self._rx_ev:
            return False
        if self._rx_pending:
            return True
        _k32.ResetEvent(ctypes.c_void_p(self._rx_ev))
        self._rx_ov = _OVERLAPPED(hEvent=self._rx_ev)
        nread = w.DWORD(0)
        ok = _k32.ReadFile(
            ctypes.c_void_p(self._handle), self._rx_buf, 33, ctypes.byref(nread), ctypes.byref(self._rx_ov)
        )
        if ok:
            self._rx_pending = True
            return True
        if ctypes.get_last_error() == _ERROR_IO_PENDING:
            self._rx_pending = True
            return True
        return False

    def _wl_xfer(self, payload: bytes, match_len: int = 3, timeout_ms: int = 200, retries: int = 1) -> bytes | None:
        """Send 33-byte 2.4G HID report on MI_03 and wait for matching ACK (DeviceDriver 0x44f5f0)."""
        if not self._handle or not self._rx_ev or not self._tx_ev:
            return None
        pkt = bytearray(33)
        pkt[1:1 + min(31, len(payload))] = payload[:31]
        pkt[32] = sum(pkt[:32]) & 0xFF
        raw_pkt = bytes(pkt)
        for attempt in range(max(1, retries + 1)):
            self._arm_wl_read()
            _k32.ResetEvent(ctypes.c_void_p(self._tx_ev))
            ov_w = _OVERLAPPED(hEvent=self._tx_ev)
            written = w.DWORD(0)
            ok_w = _k32.WriteFile(ctypes.c_void_p(self._handle), raw_pkt, 33, ctypes.byref(written), ctypes.byref(ov_w))
            if not ok_w:
                if ctypes.get_last_error() != _ERROR_IO_PENDING:
                    return None
                if _k32.WaitForSingleObject(ctypes.c_void_p(self._tx_ev), 500) != 0:
                    return None
                if not _k32.GetOverlappedResult(ctypes.c_void_p(self._handle), ctypes.byref(ov_w), ctypes.byref(written), False):
                    return None
            deadline = time.monotonic() + (timeout_ms / 1000.0)
            while time.monotonic() < deadline:
                if not self._arm_wl_read():
                    return None
                rem = max(5, int((deadline - time.monotonic()) * 1000))
                wr = _k32.WaitForSingleObject(ctypes.c_void_p(self._rx_ev), min(25, rem))
                if wr == 0:
                    nread = w.DWORD(0)
                    ok_g = _k32.GetOverlappedResult(
                        ctypes.c_void_p(self._handle), ctypes.byref(self._rx_ov), ctypes.byref(nread), False
                    )
                    self._rx_pending = False
                    if ok_g and nread.value >= 1 + match_len:
                        rep = self._rx_buf.raw[:nread.value]
                        if rep[1:1 + match_len] == raw_pkt[1:1 + match_len]:
                            return rep
            if attempt < retries:
                time.sleep(0.05)
        return None

    def connect(self) -> bool:
        """Auto-detect AJAZZ AK980 in USB wired (preferred) or 2.4G wireless mode."""
        self.close(restore=False)
        self.hint_status = ''
        devs = _enumerate_hid_paths()
        # 1. Prefer USB wired mode (VID 0C45:8009, Feature=65) -> RAM-only real-time RGB
        for d in devs:
            if not d['is_ble'] and (d['vid'], d['pid']) in AJAZZ_USB_IDS and d['feat_len'] == 65:
                h = self._open_rw(d['path'])
                if h:
                    self._handle = h
                    self.mode = 'usb'
                    self.device_name = 'AJAZZ AK980 (USB · Real-time RGB)'
                    self._wl_mode_entered = False
                    self._touched_hw = False
                    return True
        # 2. Try 2.4G wireless dongle (VID 0C45:FEFE MI_03, In=33 Out=33)
        saw_24g_dongle = False
        saw_ble = any(d['is_ble'] for d in devs)
        for d in devs:
            if not d['is_ble'] and (d['vid'], d['pid']) in AJAZZ_24G_IDS and d['in_len'] == 33 and d['out_len'] == 33:
                saw_24g_dongle = True
                h = self._open_rw(d['path'])
                if h:
                    self._handle = h
                    self._rx_ev = _k32.CreateEventW(None, True, False, None)
                    self._tx_ev = _k32.CreateEventW(None, True, False, None)
                    self._rx_pending = False
                    # Ping keyboard over 2.4G (first packet wakes idle 2.4G RF radio)
                    if self._wl_xfer(bytes([0x02]), match_len=3, timeout_ms=220, retries=2) or \
                       self._wl_xfer(bytes([0x20, 0x01]), match_len=2, timeout_ms=220, retries=1):
                        self.mode = '2.4g'
                        self.device_name = 'AJAZZ AK980 (2.4G Wireless)'
                        self._wl_mode_entered = False
                        self._touched_hw = False
                        return True
                    self.close(restore=False)
        if saw_ble:
            self.hint_status = 'AJAZZ AK980 по Bluetooth (подсветка работает только в 2.4G или по USB)'
        elif saw_24g_dongle:
            self.hint_status = 'AJAZZ AK980: 2.4G-приёмник найден, но клавиатура спит или в режиме BT'
        return False

    def push_colors(self, key_colors: dict[str, tuple[int, int, int]], base_rgb: tuple[int, int, int]) -> bool:
        """Push per-key RGB map to AJAZZ AK980. Returns False if device disconnected."""
        if not self.connected:
            return False
        br, bg, bb = base_rgb
        idx_rgb = {idx: (br, bg, bb) for idx in AK980_ALL_LIGHT_INDICES}
        for kid, rgb in key_colors.items():
            lidx = AK980_KEY_TO_LIGHT.get(kid)
            if lidx is not None:
                idx_rgb[lidx] = (
                    max(0, min(255, int(rgb[0]))),
                    max(0, min(255, int(rgb[1]))),
                    max(0, min(255, int(rgb[2]))),
                )
        if self.mode == 'usb':
            return self._push_usb_realtime(idx_rgb)
        if self.mode == '2.4g':
            return self._push_24g_userlight(idx_rgb)
        return False

    def _push_usb_realtime(self, idx_rgb: dict[int, tuple[int, int, int]]) -> bool:
        """RAM-only real-time per-key RGB over USB (DeviceDriver 0x4329a0 / 0x427db0)."""
        hdr = bytearray(64)
        hdr[0], hdr[1], hdr[8] = 0x04, 0x20, 0x08
        if not self._usb_fast_cmd(bytes(hdr)):
            return False
        data = bytearray(512)
        off = 0
        for lidx in AK980_ALL_LIGHT_INDICES:
            if off + 4 > 512:
                break
            r, g, b = idx_rgb[lidx]
            data[off] = lidx
            data[off + 1] = r
            data[off + 2] = g
            data[off + 3] = b
            off += 4
        for i in range(8):
            chunk = b'\x00' + bytes(data[i * 64:(i + 1) * 64])
            if not _hid.HidD_SetFeature(ctypes.c_void_p(self._handle), chunk, 65):
                return False
            self._micro_wait(0.0015)
        commit = bytearray(64)
        commit[0], commit[1] = 0x04, 0x02
        ok = self._usb_fast_cmd(bytes(commit))
        if ok:
            self._touched_hw = True
        return ok

    def _wl_write_raw(self, raw_pkt: bytes) -> bool:
        if not self._handle or not self._tx_ev:
            return False
        _k32.ResetEvent(ctypes.c_void_p(self._tx_ev))
        ov_w = _OVERLAPPED(hEvent=self._tx_ev)
        written = w.DWORD(0)
        ok_w = _k32.WriteFile(ctypes.c_void_p(self._handle), raw_pkt, 33, ctypes.byref(written), ctypes.byref(ov_w))
        if not ok_w:
            if ctypes.get_last_error() != _ERROR_IO_PENDING:
                return False
            if _k32.WaitForSingleObject(ctypes.c_void_p(self._tx_ev), 300) != 0:
                return False
            if not _k32.GetOverlappedResult(ctypes.c_void_p(self._handle), ctypes.byref(ov_w), ctypes.byref(written), False):
                return False
        return True

    def _wl_wait_cmd_ack(self, cmd: int, timeout_ms: int = 120) -> int | None:
        deadline = time.monotonic() + (timeout_ms / 1000.0)
        while time.monotonic() < deadline:
            if not self._arm_wl_read():
                return None
            rem = max(1, int((deadline - time.monotonic()) * 1000))
            if _k32.WaitForSingleObject(ctypes.c_void_p(self._rx_ev), rem) == 0:
                nread = w.DWORD(0)
                ok_g = _k32.GetOverlappedResult(
                    ctypes.c_void_p(self._handle), ctypes.byref(self._rx_ov), ctypes.byref(nread), False
                )
                self._rx_pending = False
                if ok_g and nread.value >= 4 and self._rx_buf.raw[1] == cmd:
                    return self._rx_buf.raw[3]
        return None

    def _push_24g_userlight(self, idx_rgb: dict[int, tuple[int, int, int]]) -> bool:
        """RAM-only diff User Light over 2.4G dongle MI_03 (~30-45ms, NO chunk-20 Flash commit)."""
        if not self._wl_mode_entered:
            mode_pkt = bytearray(19)
            mode_pkt[0], mode_pkt[1], mode_pkt[2], mode_pkt[3] = 0x05, 0x10, 0x00, 0x80
            mode_pkt[12] = 5  # max brightness
            mode_pkt[17], mode_pkt[18] = 0xAA, 0x55
            if not self._wl_xfer(bytes(mode_pkt), match_len=3, timeout_ms=300):
                return False
            self._wl_mode_entered = True
            self._wl_last_buf = None
            self._touched_hw = True
        data = bytearray(576)
        for lidx, (r, g, b) in idx_rgb.items():
            if 1 <= lidx <= 142:
                off = lidx * 4
                data[off] = lidx
                data[off + 1] = r
                data[off + 2] = g
                data[off + 3] = b
        # All 97 physical keys have light_index <= 123 (chunks 0..17).
        # Skipping chunk 20 (0xAA 0x55) updates ONLY keyboard RAM (no Flash write!).
        now = time.monotonic()
        if self._wl_last_buf is None or (now - self._wl_last_push) > 12.0:
            chunks = list(range(18))
        else:
            chunks = [i for i in range(18) if data[i * 28:(i + 1) * 28] != self._wl_last_buf[i * 28:(i + 1) * 28]]
            if not chunks:
                return True
            if chunks[0] != 0:
                chunks.insert(0, 0)
        payloads = {idx: bytes([0x14, 28, idx]) + bytes(data[idx * 28:idx * 28 + 28]) for idx in chunks}
        # Chunk 0 opens RAM update and wakes idle RF radio cleanly
        if not self._wl_xfer(payloads[0], match_len=3, timeout_ms=220, retries=1):
            self._wl_last_buf = None
            return False
        rest = chunks[1:]
        acked: set[int] = {0}
        in_flight: list[int] = []
        last_tx = time.perf_counter()
        pipe_ok = True
        for idx in rest:
            target = last_tx + 0.006
            while time.perf_counter() < target:
                if self._rx_pending and _k32.WaitForSingleObject(ctypes.c_void_p(self._rx_ev), 0) == 0:
                    nread = w.DWORD(0)
                    ok_g = _k32.GetOverlappedResult(
                        ctypes.c_void_p(self._handle), ctypes.byref(self._rx_ov), ctypes.byref(nread), False
                    )
                    self._rx_pending = False
                    if ok_g and nread.value >= 4 and self._rx_buf.raw[1] == 0x14:
                        a = self._rx_buf.raw[3]
                        acked.add(a)
                        if a in in_flight:
                            in_flight.remove(a)
                    self._arm_wl_read()
            pkt = bytearray(33)
            pl = payloads[idx]
            pkt[1:1 + len(pl)] = pl
            pkt[32] = sum(pkt[:32]) & 0xFF
            self._arm_wl_read()
            if not self._wl_write_raw(bytes(pkt)):
                pipe_ok = False
                break
            last_tx = time.perf_counter()
            in_flight.append(idx)
            while len(in_flight) >= 2:
                a = self._wl_wait_cmd_ack(0x14, timeout_ms=110)
                if a is None:
                    pipe_ok = False
                    break
                acked.add(a)
                if a in in_flight:
                    in_flight.remove(a)
            if not pipe_ok:
                break
        while pipe_ok and in_flight:
            a = self._wl_wait_cmd_ack(0x14, timeout_ms=110)
            if a is None:
                pipe_ok = False
                break
            acked.add(a)
            if a in in_flight:
                in_flight.remove(a)
        if not (pipe_ok and len(acked) == len(chunks)):
            for idx in chunks:
                if not self._wl_xfer(payloads[idx], match_len=3, timeout_ms=260, retries=1):
                    self._wl_last_buf = None
                    return False
        self._wl_last_buf = data
        self._wl_last_push = time.monotonic()
        self._touched_hw = True
        return True

    def restore_light_mode(self) -> None:
        """Restore user's saved lighting mode from AJAZZ DB when disabling or exiting."""
        if not self.connected or not self._touched_hw:
            return
        mode, r, g, b, colf, br, spd, dr = _read_saved_light_mode()
        try:
            if self.mode == '2.4g':
                p = bytearray(19)
                p[0], p[1], p[2], p[3] = 0x05, 0x10, 0x00, mode
                p[4], p[5], p[6] = r, g, b
                p[11], p[12], p[13], p[14] = colf, br, spd, dr
                p[17], p[18] = 0xAA, 0x55
                self._wl_xfer(bytes(p), match_len=3, timeout_ms=300)
            elif self.mode == 'usb':
                p_hdr = bytearray(64); p_hdr[0], p_hdr[1] = 0x04, 0x18
                p_op = bytearray(64); p_op[0], p_op[1], p_op[8] = 0x04, 0x13, 0x01
                p_dat = bytearray(64)
                p_dat[0], p_dat[1], p_dat[2], p_dat[3] = mode, r, g, b
                p_dat[8], p_dat[9], p_dat[10], p_dat[11] = colf, br, spd, dr
                p_dat[14], p_dat[15] = 0xAA, 0x55
                p_end = bytearray(64); p_end[0], p_end[1] = 0x04, 0x02
                p_app = bytearray(64); p_app[0], p_app[1] = 0x04, 0xF0
                self._usb_std_cmd(bytes(p_hdr), True)
                self._usb_std_cmd(bytes(p_op), True)
                self._usb_std_cmd(bytes(p_dat), False)
                self._usb_std_cmd(bytes(p_end), True)
                self._usb_std_cmd(bytes(p_app), False)
        except Exception:
            pass
        self._touched_hw = False
        self._wl_mode_entered = False
        self._wl_last_buf = None

    def close(self, restore: bool = True) -> None:
        if restore:
            self.restore_light_mode()
        if self._handle:
            try:
                _k32.CancelIo(ctypes.c_void_p(self._handle))
                _k32.CloseHandle(ctypes.c_void_p(self._handle))
            except Exception:
                pass
            self._handle = None
        if self._rx_ev:
            try:
                _k32.CloseHandle(ctypes.c_void_p(self._rx_ev))
            except Exception:
                pass
            self._rx_ev = None
        if self._tx_ev:
            try:
                _k32.CloseHandle(ctypes.c_void_p(self._tx_ev))
            except Exception:
                pass
            self._tx_ev = None
        self._rx_pending = False
        self._wl_mode_entered = False
        self._wl_last_buf = None
        self._wl_last_push = 0.0
        self._touched_hw = False
        self.mode = ''


if __name__ == '__main__':
    import sys
    dev = AjazzAK980Device()
    ok = dev.connect()
    print('Connected:', ok, '| Mode:', dev.mode, '| Name:', dev.device_name, '| Hint:', dev.hint_status)
    if ok and '--test' in sys.argv:
        demo = {'F': (244, 86, 47), 'J': (251, 146, 60), 'T': (250, 204, 21), 'TAB': (34, 197, 94), 'ENTER': (239, 68, 68)}
        print('Pushing demo colors (3s)...', dev.push_colors(demo, (18, 16, 15)))
        time.sleep(3.0)
        print('Restoring lighting mode...')
    dev.close(restore='--test' in sys.argv)
