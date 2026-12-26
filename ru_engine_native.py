"""Zero-NumPy native Rust Russian Engine wrapper (ctypes -> makes_sense_native.dll).
Uses ~28 MB native RAM instead of ~420 MB Python+NumPy and runs 10-20x faster."""
import ctypes
import re
import time
import threading
from functools import wraps
from pathlib import Path

from ru_lexicon import is_living_ru_word

SECRET_RE = re.compile(
    r'(?:пин|pin|парол\w*|pass\w*|код|code|cvv|cvc|карт\w*|токен|token|ключ|key|секрет|secret)'
    r'(?:\s+[а-яёa-z_-]{1,16}){0,3}\s*[:=\-]?\s*\S*\d{3,}'
    r'|\b(?:\d[ -]?){13,19}\b'
    r'|\b(?:sk-(?:proj-|ant-)?[a-zA-Z0-9_\-]{16,}|sk_(?:live|test)_[a-zA-Z0-9]{16,}|gh[ps]_[a-zA-Z0-9]{20,}|hf_[a-zA-Z0-9]{20,}|AIza[0-9A-Za-z_\-]{20,}|AKIA[0-9A-Z]{16})\b',
    re.IGNORECASE,
)


def is_ru_char(ch: str) -> bool:
    o = ord(ch)
    return (0x0410 <= o <= 0x044F) or o in (0x0401, 0x0451)


def _norm(w: str) -> str:
    return w.lower().replace('ё', 'е')


# Frequency-weighted Russian word-initial top-3 next letters (from ru_freq_v2.txt)
# Used ONLY for instant 1-letter live RGB while ms_complete waits for >= 2 chars.
_RU_FIRST_NEXT: dict[str, list[tuple[str, int]]] = {
    'а': [('л', 12), ('г', 12), ('н', 12)], 'б': [('ы', 39), ('о', 18), ('у', 16)],
    'в': [('с', 21), ('ы', 20), ('о', 17)], 'г': [('о', 52), ('д', 12), ('р', 12)],
    'д': [('а', 25), ('о', 23), ('е', 21)], 'е': [('с', 40), ('г', 18), ('щ', 15)],
    'ё': [('ж', 45), ('л', 40), ('к', 15)], 'ж': [('е', 55), ('и', 29), ('а', 7)],
    'з': [('а', 56), ('н', 24), ('д', 10)], 'и': [('з', 23), ('л', 15), ('м', 13)],
    'й': [('о', 64), ('е', 14), ('а', 8)],  'к': [('а', 38), ('о', 33), ('р', 9)],
    'л': [('ю', 29), ('и', 25), ('е', 17)], 'м': [('о', 30), ('е', 19), ('н', 15)],
    'н': [('е', 45), ('а', 31), ('о', 10)], 'о': [('н', 31), ('т', 22), ('б', 13)],
    'п': [('о', 49), ('р', 33), ('е', 5)],  'р': [('а', 54), ('е', 18), ('о', 13)],
    'с': [('о', 12), ('т', 12), ('е', 12)], 'т': [('о', 25), ('а', 22), ('ы', 21)],
    'у': [('ж', 18), ('б', 11), ('в', 10)], 'ф': [('и', 26), ('о', 23), ('а', 17)],
    'х': [('о', 75), ('в', 5), ('у', 5)],   'ц': [('е', 66), ('в', 16), ('и', 9)],
    'ч': [('т', 66), ('е', 22), ('а', 5)],  'ш': [('а', 19), ('е', 15), ('к', 15)],
    'щ': [('е', 43), ('а', 32), ('и', 15)], 'ы': [('н', 48), ('й', 21), ('х', 14)],
    'ь': [('ы', 67), ('я', 33)],            'э': [('т', 89), ('й', 3), ('к', 2)],
    'ю': [('р', 20), ('н', 19), ('м', 16)], 'я': [('в', 19), ('с', 18), ('з', 14)],
}


class _ValidProxy:
    def __init__(self, eng):
        self._e = eng

    def __contains__(self, word: str) -> bool:
        return self._e.is_valid_word(word)


class _FreqProxy:
    def __init__(self, eng):
        self._e = eng

    def get(self, word: str, default: int = 0) -> int:
        v = self._e.word_freq(word)
        return v if v > 0 else default


class _SubInfo:
    def __init__(self, ready: bool, size_kb: float, scorer=None):
        self.ready = ready
        self.size_kb = size_kb
        self._scorer = scorer

    def score_candidates(self, _prefix: str, words: list[str]) -> dict[str, float]:
        return {w: self._scorer(w) for w in words} if self._scorer else {}


def _serialized(method):
    """ctypes releases the GIL. The hook and pause worker share one Rust engine."""
    @wraps(method)
    def locked(self, *args, **kwargs):
        with self._lock:
            return method(self, *args, **kwargs)
    return locked


class NativeRussianEngine:
    def __init__(self, engine_dir: Path, user_path: Path | None = None):
        self._lock = threading.RLock()
        dll_path = engine_dir / 'tolk_core.dll'
        if not dll_path.exists():
            dll_path = engine_dir / 'makes_sense_native.dll'
        self._dll = ctypes.CDLL(str(dll_path))
        self._setup_ffi()
        self._ptr = self._dll.ms_init(str(engine_dir).encode('utf-8'))
        if not self._ptr:
            raise RuntimeError(f'Failed to initialize {dll_path}')
        self._buf = ctypes.create_string_buffer(256)
        self.user_path = user_path
        self.memory = None
        self.tone_guard_enabled = True
        self.eyo_enabled = False
        self.grammar_enabled = True
        self.multi_word_enabled = True
        self.line = ''
        self.suggestion = ''
        self.offering = False
        self.hold_until = 0.0
        self.hold_line = ''
        self.hold_sec = 3.0
        self.last_top_next: list[tuple[str, int]] = []
        self.last_infer_ms: float = 0.0
        self.last_conf: int = 0
        self._last_word_fix: tuple[str, str] | None = None
        self._prev_word_fix: tuple[str, str] | None = None
        self._session_ignored: set[str] = set()
        self.engine_dir = engine_dir
        pro_candidates = [
            engine_dir / 'ru_phrase_pro.bin',
            engine_dir.parent.parent / 'engine' / 'ru_phrase_pro.bin',
            engine_dir.parent.parent / 'ru_phrase_pro.bin',
        ]
        if user_path is not None:
            pro_candidates.append(user_path.parent / 'ru_phrase_pro.bin')
        self.pro_path = next((p for p in pro_candidates if p.exists()), pro_candidates[0])
        self.pro_available = self.pro_path.exists()
        self.pro_size_mb = (self.pro_path.stat().st_size / 1048576.0) if self.pro_available else 0.0
        self.pro_loaded = False
        self.pro_active = False
        self._user_words = set()
        self._load_user()

        flags = self._dll.ms_ready_flags(self._ptr)
        core_kb = (engine_dir / 'ru_core_nat.bin').stat().st_size / 1024.0 if (engine_dir / 'ru_core_nat.bin').exists() else 0.0
        phr_kb = (engine_dir / 'ru_phrase_nat.bin').stat().st_size / 1024.0 if (engine_dir / 'ru_phrase_nat.bin').exists() else 0.0
        grd_kb = (engine_dir / 'ru_guard.bin').stat().st_size / 1024.0 if (engine_dir / 'ru_guard.bin').exists() else 0.0
        self.lm = _SubInfo(bool(flags & 1), core_kb, scorer=self.score_word)
        self.phrase_lm = _SubInfo(bool(flags & 2), phr_kb)
        self.guard_lm = _SubInfo(bool(flags & 4), grd_kb)
        en_kb = (engine_dir / 'en_core_nat.bin').stat().st_size / 1024.0 if (engine_dir / 'en_core_nat.bin').exists() else 0.0
        self.en_lm = _SubInfo(bool(flags & 32), en_kb)
        self.guard_threshold = float(self._dll.ms_guard_threshold(self._ptr))
        self.valid = _ValidProxy(self)
        self.freq = _FreqProxy(self)

    def _setup_ffi(self) -> None:
        d = self._dll
        d.ms_init.argtypes = [ctypes.c_char_p]
        d.ms_init.restype = ctypes.c_void_p
        d.ms_free.argtypes = [ctypes.c_void_p]
        d.ms_is_valid.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        d.ms_is_valid.restype = ctypes.c_int
        d.ms_freq.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        d.ms_freq.restype = ctypes.c_uint32
        d.ms_learn_word.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        d.ms_unlearn_word.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        d.ms_score_word.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        d.ms_score_word.restype = ctypes.c_float
        d.ms_guard_score.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        d.ms_guard_score.restype = ctypes.c_float
        d.ms_guard_threshold.argtypes = [ctypes.c_void_p]
        d.ms_guard_threshold.restype = ctypes.c_float
        if hasattr(d, 'ms_vsyo'):
            d.ms_vsyo.argtypes = [ctypes.c_char_p, ctypes.c_char_p]
            d.ms_vsyo.restype = ctypes.c_int
        d.ms_find_fix.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_int]
        d.ms_find_fix.restype = ctypes.c_int
        if hasattr(d, 'ms_fix_space_pair'):
            d.ms_fix_space_pair.argtypes = [
                ctypes.c_void_p, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_char_p,
                ctypes.c_char_p, ctypes.c_int,
            ]
            d.ms_fix_space_pair.restype = ctypes.c_int
        if hasattr(d, 'ms_recheck_prev'):
            d.ms_recheck_prev.argtypes = [
                ctypes.c_void_p, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_char_p,
                ctypes.c_char_p, ctypes.c_int,
            ]
            d.ms_recheck_prev.restype = ctypes.c_int
        if hasattr(d, 'ms_reset_ambig'):
            d.ms_reset_ambig.argtypes = [ctypes.c_void_p]
        d.ms_complete.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_int]
        d.ms_complete.restype = ctypes.c_int
        d.ms_ready_flags.argtypes = [ctypes.c_void_p]
        d.ms_ready_flags.restype = ctypes.c_int
        d.ms_set_options.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int]
        if hasattr(d, 'ms_load_pro'):
            d.ms_load_pro.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
            d.ms_load_pro.restype = ctypes.c_int
        if hasattr(d, 'ms_set_pro_mode'):
            d.ms_set_pro_mode.argtypes = [ctypes.c_void_p, ctypes.c_int]
            d.ms_set_pro_mode.restype = ctypes.c_int
        d.ms_en_is_valid.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        d.ms_en_is_valid.restype = ctypes.c_int
        d.ms_en_find_fix.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_int]
        d.ms_en_find_fix.restype = ctypes.c_int
        d.ms_en_complete.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_int]
        d.ms_en_complete.restype = ctypes.c_int


    @_serialized
    def set_pro_mode(self, enabled: bool, pro_path: Path | None = None) -> bool:
        if not getattr(self, '_ptr', None) or not hasattr(self._dll, 'ms_set_pro_mode'):
            self.pro_active = False
            return False
        if pro_path is not None:
            self.pro_path = Path(pro_path)
            self.pro_available = self.pro_path.exists()
            self.pro_size_mb = (self.pro_path.stat().st_size / 1048576.0) if self.pro_available else 0.0
        if enabled:
            if not self.pro_loaded and self.pro_path.exists() and hasattr(self._dll, 'ms_load_pro'):
                self.pro_loaded = bool(self._dll.ms_load_pro(self._ptr, str(self.pro_path).encode('utf-8')))
            self.pro_active = bool(self._dll.ms_set_pro_mode(self._ptr, 1)) if self.pro_loaded else False
        else:
            self._dll.ms_set_pro_mode(self._ptr, 0)
            self.pro_active = False
        return self.pro_active

    @_serialized
    def set_options(self, eyo: bool = False, grammar: bool = True, multi_word: bool = True) -> None:
        self.eyo_enabled = bool(eyo)
        self.grammar_enabled = bool(grammar)
        self.multi_word_enabled = bool(multi_word)
        if getattr(self, '_ptr', None):
            self._dll.ms_set_options(self._ptr, int(self.eyo_enabled), int(self.grammar_enabled), int(self.multi_word_enabled))

    @_serialized
    def close(self) -> None:
        if getattr(self, '_ptr', None):
            self._dll.ms_free(self._ptr)
            self._ptr = None

    def __del__(self):
        self.close()

    @_serialized
    def is_valid_word(self, w: str) -> bool:
        return bool(self._dll.ms_is_valid(self._ptr, w.encode('utf-8')))

    @_serialized
    def word_freq(self, w: str) -> int:
        return int(self._dll.ms_freq(self._ptr, w.encode('utf-8')))

    @_serialized
    def score_word(self, w: str) -> float:
        return float(self._dll.ms_score_word(self._ptr, w.encode('utf-8')))

    def _load_user(self) -> None:
        if not self.user_path or not self.user_path.exists():
            return
        for line in self.user_path.read_text(encoding='utf-8').splitlines():
            w = line.strip()
            if w:
                self._user_words.add(_norm(w))
                self._dll.ms_learn_word(self._ptr, w.encode('utf-8'))

    @_serialized
    def learn_word(self, word: str) -> None:
        nw = _norm(word.strip())
        if not nw:
            return
        self._user_words.add(nw)
        self._dll.ms_learn_word(self._ptr, nw.encode('utf-8'))
        if self.user_path:
            existing = set(self.get_user_words())
            if nw not in existing:
                try:
                    with self.user_path.open('a', encoding='utf-8') as f:
                        f.write(nw + '\n')
                except Exception:
                    pass

    def get_user_words(self) -> list[str]:
        if not self.user_path or not self.user_path.exists():
            return []
        words, seen = [], set()
        for line in self.user_path.read_text(encoding='utf-8').splitlines():
            w = line.strip()
            if w and w not in seen:
                seen.add(w)
                words.append(w)
        return words

    def has_exception(self, word: str) -> bool:
        return bool(self._user_words) and _norm(word) in self._user_words

    @_serialized
    def remove_user_word(self, word: str) -> None:
        nw = _norm(word.strip())
        words = [w for w in self.get_user_words() if _norm(w) != nw]
        if self.user_path:
            try:
                self.user_path.write_text('\n'.join(words) + ('\n' if words else ''), encoding='utf-8')
            except Exception:
                pass
        self._user_words.discard(nw)
        self._dll.ms_unlearn_word(self._ptr, nw.encode('utf-8'))

    @_serialized
    def reset(self) -> None:
        self.line = ''
        self.suggestion = ''
        self.offering = False
        self.hold_until = 0.0
        self.hold_line = ''
        self._last_word_fix = None
        self._prev_word_fix = None
        if getattr(self, '_ptr', None) and hasattr(self._dll, 'ms_reset_ambig'):
            self._dll.ms_reset_ambig(self._ptr)

    def _current_word(self) -> str:
        i = len(self.line)
        while i > 0 and is_ru_char(self.line[i - 1]):
            i -= 1
        return self.line[i:]

    @_serialized
    def ignore_session_word(self, word: str) -> None:
        nw = _norm(word.strip())
        if nw:
            self._session_ignored.add(nw)

    @_serialized
    def _find_fix(self, word: str, prefix: str | None = None) -> dict | None:
        nlow = _norm(word)
        if nlow in self._session_ignored or is_living_ru_word(nlow):
            return None
        if self.memory and self.memory.is_known_personal(nlow):
            return None
        if prefix is None:
            prefix_before = self.line[:-len(word)] if len(self.line) >= len(word) else ''
        else:
            prefix_before = prefix
        t0 = time.perf_counter()
        n = self._dll.ms_find_fix(self._ptr, prefix_before.encode('utf-8'), word.encode('utf-8'), self._buf, 256)
        self.last_infer_ms = (time.perf_counter() - t0) * 1000.0
        if n > 0:
            raw = self._buf.value.decode('utf-8', errors='ignore')
            if '|' in raw:
                new_w, conf_s = raw.rsplit('|', 1)
                return {'oldWord': word, 'newWord': new_w, 'conf': int(conf_s)}
        return None

    def _check_post_pair(self, w: str, corrected: str, *, preview_line=None) -> dict | None:
        line = self.line if preview_line is None else preview_line
        prefix = line[:-len(w)]
        if not prefix.endswith(' '):
            return None
        before = prefix.rstrip(' ')
        if not before.strip():
            return None
        gap = prefix[len(before):]
        prev_raw = before.split()[-1]
        if not line.endswith(prev_raw + gap + w):
            return None
        nw = _norm(corrected)
        old = prev_raw + gap + w
        if self.eyo_enabled and prev_raw.lower() == 'все' and hasattr(self._dll, 'ms_vsyo'):
            conf = self._dll.ms_vsyo(before.encode(), corrected.encode())
            if conf:
                rep = prev_raw[:-1] + ('Ё' if prev_raw[-1].isupper() else 'ё')
                return {'oldWord': old, 'newWord': rep + gap + corrected, 'conf': conf}

        # 2. Retrospective 'одеть <одежда>' -> 'надеть <одежда>'
        if not self.grammar_enabled:
            return None
        clothes = {
            'куртку', 'шапку', 'пальто', 'кофту', 'штаны', 'кроссовки', 'очки', 'маску',
            'футболку', 'джинсы', 'свитер', 'платье', 'рубашку', 'туфли', 'ботинки',
            'перчатки', 'наушники', 'костюм', 'пиджак', 'носки', 'шорты', 'кепку',
            'шубу', 'кеды', 'толстовку', 'худи', 'ремень', 'галстук', 'кольцо', 'часы', 'одежду',
        }
        odet_map = {
            'одеть': 'надеть', 'одел': 'надел', 'одела': 'надела', 'одели': 'надели',
            'одену': 'надену', 'оденешь': 'наденешь', 'оденет': 'наденет',
            'оденем': 'наденем', 'одень': 'надень', 'оденьте': 'наденьте',
        }
        if nw not in clothes:
            return None
        rep = odet_map.get(_norm(prev_raw))
        if not rep:
            return None
        if prev_raw.isupper():
            rep = rep.upper()
        elif prev_raw[0].isupper():
            rep = rep[0].upper() + rep[1:]
        return {'oldWord': old, 'newWord': rep + gap + corrected, 'conf': 99}

    def _check_space_pair(self, w: str) -> dict | None:
        if not hasattr(self._dll, 'ms_fix_space_pair'):
            return None
        prefix = self.line[:-len(w)]
        if not prefix.endswith(' '):
            return None
        before = prefix.rstrip(' ')
        gap = prefix[len(before):]
        if gap != ' ' or not before:
            return None
        prev_disp = ''
        prev_raw = ''
        pref_before_prev = ''
        if self._last_word_fix:
            raw_old, fixed_new = self._last_word_fix
            if before.endswith(fixed_new) and (len(before) == len(fixed_new) or not is_ru_char(before[len(before) - len(fixed_new) - 1])):
                prev_disp = fixed_new
                prev_raw = raw_old
                pref_before_prev = before[:-len(fixed_new)]
        if not prev_disp:
            i = len(before)
            while i > 0 and is_ru_char(before[i - 1]):
                i -= 1
            prev_disp = before[i:]
            prev_raw = prev_disp
            pref_before_prev = before[:i]
        if not prev_disp:
            return None
        if self.memory and self.memory.is_known_personal(_norm(w)):
            return None
        t0 = time.perf_counter()
        n = self._dll.ms_fix_space_pair(
            self._ptr,
            pref_before_prev.encode('utf-8'),
            prev_disp.encode('utf-8'),
            prev_raw.encode('utf-8'),
            w.encode('utf-8'),
            self._buf,
            256,
        )
        self.last_infer_ms = (time.perf_counter() - t0) * 1000.0
        if n > 0:
            raw = self._buf.value.decode('utf-8', errors='ignore')
            if '|' in raw:
                new_pair, conf_s = raw.rsplit('|', 1)
                if prev_disp.isupper() and w.isupper():
                    new_pair = new_pair.upper()
                elif prev_disp[0].isupper():
                    new_pair = new_pair[0].upper() + new_pair[1:]
                return {'oldWord': prev_disp + gap + w, 'newWord': new_pair, 'conf': int(conf_s)}
        return None

    def _check_recheck_prev(self, w: str, corrected: str) -> dict | None:
        if not hasattr(self._dll, 'ms_recheck_prev'):
            return None
        prefix = self.line[:-len(w)]
        if not prefix.endswith(' '):
            return None
        before = prefix.rstrip(' ')
        gap = prefix[len(before):]
        if gap != ' ' or not before:
            return None
        prev_disp = ''
        pref_before_prev = ''
        if self._prev_word_fix:
            _, fixed_new = self._prev_word_fix
            if before.endswith(fixed_new) and (len(before) == len(fixed_new) or not is_ru_char(before[len(before) - len(fixed_new) - 1])):
                prev_disp = fixed_new
                pref_before_prev = before[:-len(fixed_new)]
        if not prev_disp:
            i = len(before)
            while i > 0 and is_ru_char(before[i - 1]):
                i -= 1
            prev_disp = before[i:]
            pref_before_prev = before[:i]
        if not prev_disp:
            return None
        n = self._dll.ms_recheck_prev(
            self._ptr,
            pref_before_prev.encode('utf-8'),
            prev_disp.encode('utf-8'),
            corrected.encode('utf-8'),
            self._buf,
            256,
        )
        if n > 0:
            raw = self._buf.value.decode('utf-8', errors='ignore')
            if '|' in raw:
                new_prev, conf_s = raw.rsplit('|', 1)
                if prev_disp.isupper() and len(prev_disp) >= 2:
                    new_prev = new_prev.upper()
                elif prev_disp[0].isupper():
                    new_prev = new_prev[0].upper() + new_prev[1:]
                return {
                    'oldWord': prev_disp + gap + w,
                    'newWord': new_prev + gap + corrected,
                    'conf': int(conf_s),
                }
        return None

    def _can_fix_on_punct(self, w: str, ch: str) -> bool:
        if not w:
            return False
        if ch == '.' and len(w) < 4:
            return False
        start = len(self.line) - len(w)
        if start > 0 and self.line[start - 1] not in (' ', '\t', '\n', '(', '"', '«', '—', '-'):
            return False
        return True

    @_serialized
    def on_char(self, ch: str) -> dict:
        self.offering = False
        self.suggestion = ''
        self.hold_until = 0.0
        fix = None
        is_punct = ch in (',', '.', '!', '?', ';', ':')
        if ch == ' ' or is_punct:
            w = self._current_word()
            allow = bool(w) and (ch == ' ' or self._can_fix_on_punct(w, ch))
            if allow:
                space_fix = self._check_space_pair(w)
                if space_fix:
                    fix = space_fix
                    self._last_word_fix = None
                    if hasattr(self._dll, 'ms_reset_ambig'):
                        self._dll.ms_reset_ambig(self._ptr)
                else:
                    fix = self._find_fix(w)
                    if fix and w.isupper():
                        fix['newWord'] = fix['newWord'].upper()
                    elif fix and w[0].isupper():
                        fix['newWord'] = fix['newWord'][0].upper() + fix['newWord'][1:]
                    corrected = fix['newWord'] if fix else w
                    self._prev_word_fix = self._last_word_fix
                    self._last_word_fix = (w, corrected) if (fix and ch == ' ') else None
                    recheck = self._check_recheck_prev(w, corrected)
                    if recheck:
                        if fix:
                            recheck['conf'] = min(recheck['conf'], fix['conf'])
                        fix = recheck
                    else:
                        pair = self._check_post_pair(w, corrected)
                        if pair:
                            if fix:
                                pair['conf'] = min(pair['conf'], fix['conf'])
                            fix = pair
                final_w = fix['newWord'] if fix else w
                if fix:
                    old_len = len(fix['oldWord'])
                    self.line = self.line[:-old_len] + final_w
                if self.memory:
                    parts = self.line.strip().split()
                    prev_w = parts[-2] if len(parts) >= 2 else ''
                    self.memory.observe(prev_w, parts[-1] if parts else final_w, fixed=bool(fix))
            else:
                self._last_word_fix = None
            if is_punct:
                self._last_word_fix = None
                if hasattr(self._dll, 'ms_reset_ambig'):
                    self._dll.ms_reset_ambig(self._ptr)
            self.line = (self.line + ch)[-128:]
        else:
            self.line = (self.line + ch)[-128:]
        return {'fix': fix, 'offering': False, 'suggestion': ''}

    @_serialized
    def on_backspace(self) -> None:
        self.line = self.line[:-1]
        self.offering = False
        self.suggestion = ''
        self.hold_until = 0.0

    @_serialized
    def on_pause(self) -> dict:
        w = self._current_word()
        if not w and self.line.endswith(' ') and self.memory:
            prev_parts = self.line.strip().split()
            if prev_parts:
                pm_w, pm_p = self.memory.predict_next(prev_parts[-1])
                if pm_w and pm_p >= 0.45:
                    self.suggestion = pm_w
                    self.offering = True
                    self.last_conf = int(round(pm_p * 100))
                    return {'offering': True, 'suggestion': pm_w, 'ctx': '', 'conf': self.last_conf, 'ms': 0.1, 'next': self.last_top_next, 'next_word': True}

        t0 = time.perf_counter()
        n = self._dll.ms_complete(self._ptr, self.line.encode('utf-8'), w.encode('utf-8'), self._buf, 256)
        self.last_infer_ms = (time.perf_counter() - t0) * 1000.0
        if n > 0:
            raw = self._buf.value.decode('utf-8', errors='ignore')
            parts = raw.split('|')
            if len(parts) >= 4:
                kind, sug, conf_s, top_s = parts[0], parts[1], parts[2], parts[3]
                if top_s:
                    top3 = []
                    for item in top_s.split(','):
                        if ':' in item:
                            ch, pc = item.split(':', 1)
                            top3.append((ch, int(pc)))
                    if top3:
                        self.last_top_next = top3
                if sug:
                    self.suggestion = sug
                    self.offering = True
                    self.last_conf = int(conf_s)
                    return {
                        'offering': True, 'suggestion': sug, 'ctx': '' if kind == 'N' else w,
                        'conf': self.last_conf, 'ms': self.last_infer_ms, 'next': self.last_top_next,
                        'next_word': (kind == 'N'),
                    }
        self.offering = False
        self.suggestion = ''
        return {'offering': False, 'suggestion': '', 'ctx': w, 'next': self.last_top_next}

    @_serialized
    def predict_next_keys(self) -> list[tuple[str, int]]:
        """Fast read-only top-3 next-key prediction for live RGB (does not touch offering/HUD)."""
        if not self.line.strip():
            return []
        w = self._current_word()
        if len(w) == 1:
            fb = _RU_FIRST_NEXT.get(w.lower())
            if fb:
                return fb
        n = self._dll.ms_complete(self._ptr, self.line.encode('utf-8'), w.encode('utf-8'), self._buf, 256)
        if n > 0:
            parts = self._buf.value.decode('utf-8', errors='ignore').split('|')
            if len(parts) >= 4 and parts[3]:
                top3 = []
                for item in parts[3].split(','):
                    if ':' in item:
                        ch, pc = item.split(':', 1)
                        try:
                            top3.append((ch, int(pc)))
                        except ValueError:
                            pass
                if top3:
                    self.last_top_next = top3
                    return top3
        return []

    @_serialized
    def on_tab(self) -> dict:
        if self.offering and self.suggestion:
            accepted = self.suggestion
            self.line = (self.line + accepted)[-128:]
            self.offering = False
            self.suggestion = ''
            return {'swallow': True, 'accepted': accepted}
        return {'swallow': False, 'accepted': ''}

    @_serialized
    def revert_line(self, new_word: str, old_word: str, delim: str = ' ') -> None:
        self._last_word_fix = None
        self._prev_word_fix = None
        if getattr(self, '_ptr', None) and hasattr(self._dll, 'ms_reset_ambig'):
            self._dll.ms_reset_ambig(self._ptr)
        suf = new_word + delim
        if self.line.endswith(suf):
            self.line = (self.line[:-len(suf)] + old_word + delim)[-128:]

    @_serialized
    def on_enter(self, guard_enabled: bool = True) -> dict:
        self.offering = False
        self.suggestion = ''
        if not guard_enabled:
            self.reset()
            return {'swallow': False, 'holding': False}
        now = time.monotonic()
        reason = None
        if SECRET_RE.search(self.line):
            reason = 'secret'
        elif self.tone_guard_enabled and self.guard_lm.ready:
            sc = float(self._dll.ms_guard_score(self._ptr, self.line.encode('utf-8')))
            if sc >= self.guard_threshold:
                reason = 'грубость'
        if reason:
            if self.hold_until > now and self.hold_line == self.line:
                self.reset()
                return {'swallow': False, 'holding': False, 'sendAnyway': True}
            self.hold_until = now + self.hold_sec
            self.hold_line = self.line
            return {'swallow': True, 'holding': True, 'holdReason': reason}
        self.reset()
        return {'swallow': False, 'holding': False}


class NativeEnglishEngine:
    """100% original native Rust English engine (EnCore v1 SwiGLU+RoPE, zero Node.js)."""

    def __init__(self, ru_parent: NativeRussianEngine):
        self._ru = ru_parent
        self._lock = ru_parent._lock
        self._buf = ctypes.create_string_buffer(256)
        self.line = ''
        self.suggestion = ''
        self.offering = False
        self.hold_until = 0.0
        self.hold_line = ''
        self.hold_sec = 3.0
        self.last_top_next: list[tuple[str, int]] = []
        self.last_infer_ms: float = 0.0
        self.last_conf: int = 0

    @_serialized
    def reset(self) -> None:
        self.line = ''
        self.suggestion = ''
        self.offering = False
        self.hold_until = 0.0
        self.hold_line = ''
        self._last_word_fix = None
        self._prev_word_fix = None
        if getattr(self, '_ptr', None) and hasattr(self._dll, 'ms_reset_ambig'):
            self._dll.ms_reset_ambig(self._ptr)

    def _current_word(self) -> str:
        i = len(self.line) - 1
        while i >= 0 and self.line[i].isascii() and self.line[i].isalpha():
            i -= 1
        return self.line[i + 1:]

    @_serialized
    def find_fix(self, word: str, prefix: str = '') -> dict | None:
        """Read-only English typo check without mutating line buffer (used by LayoutSwitcher)."""
        if not word or len(word) < 3 or self._ru.has_exception(word) or word.lower()=='tolk':
            return None
        n = self._ru._dll.ms_en_find_fix(
            self._ru._ptr, prefix.encode('utf-8'), word.encode('utf-8'), self._buf, 256
        )
        if n > 0:
            raw = self._buf.value.decode('utf-8', errors='ignore')
            if '|' in raw:
                new_w, conf_s = raw.rsplit('|', 1)
                return {'oldWord': word, 'newWord': new_w, 'conf': int(conf_s)}
        return None

    @_serialized
    def on_char(self, ch: str) -> dict:
        self.offering = False
        self.suggestion = ''
        self.hold_until = 0.0
        fix = None
        is_en_delim = ch in (' ', '!', '?')
        if is_en_delim:
            w = self._current_word()
            start = len(self.line) - len(w)
            clean_left = (start == 0 or self.line[start - 1] in (' ', '\t', '\n', '(', '"'))
            if w and len(w) >= (3 if ch == ' ' else 4) and clean_left and not self._ru.has_exception(w) and w.lower()!='tolk':
                prefix_before = self.line[:-len(w)] if len(self.line) >= len(w) else ''
                t0 = time.perf_counter()
                n = self._ru._dll.ms_en_find_fix(
                    self._ru._ptr, prefix_before.encode('utf-8'), w.encode('utf-8'), self._buf, 256
                )
                self.last_infer_ms = (time.perf_counter() - t0) * 1000.0
                if n > 0:
                    raw = self._buf.value.decode('utf-8', errors='ignore')
                    if '|' in raw:
                        new_w, conf_s = raw.rsplit('|', 1)
                        fix = {'oldWord': w, 'newWord': new_w, 'conf': int(conf_s)}
                        self.line = self.line[:-len(w)] + new_w
            self.line = (self.line + ch)[-128:]
        else:
            self.line = (self.line + ch)[-128:]
        return {'fix': fix, 'offering': False, 'suggestion': ''}

    @_serialized
    def on_backspace(self) -> None:
        self.line = self.line[:-1]
        self.offering = False
        self.suggestion = ''
        self.hold_until = 0.0

    @_serialized
    def on_pause(self) -> dict:
        w = self._current_word()
        t0 = time.perf_counter()
        n = self._ru._dll.ms_en_complete(
            self._ru._ptr, self.line.encode('utf-8'), w.encode('utf-8'), self._buf, 256
        )
        self.last_infer_ms = (time.perf_counter() - t0) * 1000.0
        if n > 0:
            raw = self._buf.value.decode('utf-8', errors='ignore')
            parts = raw.split('|')
            if len(parts) >= 4:
                _kind, sug, conf_s, top_s = parts[0], parts[1], parts[2], parts[3]
                if top_s:
                    top3 = [(it.split(':', 1)[0], int(it.split(':', 1)[1])) for it in top_s.split(',') if ':' in it]
                    if top3:
                        self.last_top_next = top3
                if sug:
                    self.suggestion = sug
                    self.offering = True
                    self.last_conf = int(conf_s)
                    return {
                        'offering': True, 'suggestion': sug, 'ctx': w,
                        'conf': self.last_conf, 'ms': self.last_infer_ms, 'next': self.last_top_next,
                    }
        self.offering = False
        self.suggestion = ''
        return {'offering': False, 'suggestion': '', 'ctx': w, 'next': self.last_top_next}

    @_serialized
    def predict_next_keys(self) -> list[tuple[str, int]]:
        """Fast read-only top-3 next-key prediction for live RGB (does not touch offering/HUD)."""
        if not self.line.strip():
            return []
        w = self._current_word()
        n = self._ru._dll.ms_en_complete(
            self._ru._ptr, self.line.encode('utf-8'), w.encode('utf-8'), self._buf, 256
        )
        if n > 0:
            parts = self._buf.value.decode('utf-8', errors='ignore').split('|')
            if len(parts) >= 4 and parts[3]:
                top3 = []
                for it in parts[3].split(','):
                    if ':' in it:
                        ch, pc = it.split(':', 1)
                        try:
                            top3.append((ch, int(pc)))
                        except ValueError:
                            pass
                if top3:
                    self.last_top_next = top3
                    return top3
        return []

    @_serialized
    def on_tab(self) -> dict:
        if self.offering and self.suggestion:
            accepted = self.suggestion
            self.line = (self.line + accepted)[-128:]
            self.offering = False
            self.suggestion = ''
            return {'swallow': True, 'accepted': accepted}
        return {'swallow': False, 'accepted': ''}

    @_serialized
    def on_enter(self, guard_enabled: bool = True) -> dict:
        self.offering = False
        self.suggestion = ''
        if not guard_enabled:
            self.reset()
            return {'swallow': False, 'holding': False}
        now = time.monotonic()
        if SECRET_RE.search(self.line):
            if self.hold_until > now and self.hold_line == self.line:
                self.reset()
                return {'swallow': False, 'holding': False, 'sendAnyway': True}
            self.hold_until = now + self.hold_sec
            self.hold_line = self.line
            return {'swallow': True, 'holding': True, 'holdReason': 'secret'}
        self.reset()
        return {'swallow': False, 'holding': False}
