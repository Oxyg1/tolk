"""Neural Layout Switcher (EN <-> RU) — 'Убийца Punto Switcher'.
Converts accidental wrong-layout words like 'ghbdtn -> привет' and 'руддщ -> hello'
verified by our Russian Transformer + English/Tech protection so code, URLs, and CLI
commands are NEVER broken."""
import ctypes
import re
from pathlib import Path

EN_CHARS = "`qwertyuiop[]asdfghjkl;'zxcvbnm,.~QWERTYUIOP{}ASDFGHJKL:\"ZXCVBNM<>"
RU_CHARS = "ёйцукенгшщзхъфывапролджэячсмитьбюЁЙЦУКЕНГШЩЗХЪФЫВАПРОЛДЖЭЯЧСМИТЬБЮ"
EN_TO_RU = str.maketrans(EN_CHARS, RU_CHARS)
RU_TO_EN = str.maketrans(RU_CHARS, EN_CHARS)
# Full Windows ANSI <-> Russian JCUKEN bijection including punctuation keys (/ -> ., ? -> ,, & -> ?, ^ -> :, $ -> ;)
EN_TO_RU_LINE = str.maketrans(EN_CHARS + "/?&^$", RU_CHARS + ".,?:;")
RU_TO_EN_LINE = str.maketrans(RU_CHARS + ".,?:;", EN_CHARS + "/?&^$")

EN_WORD_RE = re.compile(r'^[a-zA-Z]{2,}$')
RU_WORD_RE = re.compile(r'^[а-яА-ЯёЁ]{2,}$')

# Tech / CLI / code / brand tokens that must NEVER be layout-converted to Russian
TECH_SAFE = {
    'git', 'npm', 'npx', 'pip', 'uv', 'ssh', 'scp', 'ftp', 'http', 'https', 'www', 'com', 'org', 'net', 'io', 'ru',
    'localhost', 'sudo', 'chmod', 'chown', 'grep', 'awk', 'sed', 'curl', 'wget', 'ping', 'netstat', 'taskkill',
    'cmd', 'exe', 'dll', 'bat', 'ps1', 'vbs', 'msi', 'zip', 'rar', 'tar', 'gz', 'png', 'jpg', 'jpeg', 'webp', 'svg',
    'mp3', 'mp4', 'pdf', 'txt', 'md', 'csv', 'xml', 'json', 'yaml', 'yml', 'toml', 'ini', 'env', 'log', 'cfg', 'bin',
    'html', 'css', 'scss', 'js', 'ts', 'jsx', 'tsx', 'py', 'pyw', 'rs', 'cpp', 'hpp', 'java', 'kt', 'go', 'php', 'sql',
    'api', 'sdk', 'cli', 'gui', 'hud', 'ui', 'ux', 'ai', 'ml', 'llm', 'gpu', 'cpu', 'ram', 'ssd', 'hdd', 'usb', 'rgb',
    'qmk', 'via', 'wasm', 'cuda', 'torch', 'numpy', 'scipy', 'venv', 'conda', 'docker', 'k8s', 'nginx', 'redis', 'mongo',
    'postgres', 'sqlite', 'react', 'vite', 'next', 'node', 'deno', 'bun', 'rust', 'cargo', 'gcc', 'clang', 'cmake',
    'github', 'gitlab', 'figma', 'notion', 'slack', 'discord', 'telegram', 'chrome', 'firefox', 'edge', 'steam', 'nvidia',
    'ryzen', 'intel', 'amd', 'rtx', 'gtx', 'win', 'ctrl', 'alt', 'tab', 'esc', 'del', 'ins', 'home', 'end', 'shift',
    'true', 'false', 'null', 'none', 'void', 'int', 'str', 'bool', 'dict', 'list', 'def', 'cls', 'self', 'var', 'let',
    'const', 'func', 'async', 'await', 'return', 'import', 'export', 'from', 'class', 'print', 'echo', 'dir', 'mkdir',
    'rmdir', 'copy', 'move', 'type', 'exit', 'quit', 'help', 'test', 'build', 'start', 'stop', 'init', 'push', 'pull',
    'commit', 'branch', 'merge', 'clone', 'fetch', 'stash', 'diff', 'status', 'check', 'run', 'dev', 'prod', 'main',
    'master', 'src', 'dist', 'out', 'tmp', 'temp', 'var', 'opt', 'etc', 'usr', 'lib', 'app', 'bot', 'admin', 'root',
    'user', 'pass', 'login', 'auth', 'token', 'key', 'hash', 'uuid', 'guid', 'regex', 'utf', 'ascii', 'hex', 'rgb',
    'fps', 'dpi', 'hdr', 'sdr', 'oled', 'lcd', 'hdmi', 'wifi', 'vpn', 'dns', 'tcp', 'udp', 'tls', 'ssl', 'jwt', 'cors',
    'lol', 'kek', 'gg', 'wp', 'ez', 'omg', 'wtf', 'idk', 'imo', 'imho', 'brb', 'afk', 'thx', 'pls', 'plz', 'bro', 'ok',
}

COMMON_EN = {
    'the', 'and', 'for', 'are', 'but', 'not', 'you', 'all', 'can', 'had', 'her', 'was', 'one', 'our', 'out', 'day',
    'get', 'has', 'him', 'his', 'how', 'man', 'new', 'now', 'old', 'see', 'two', 'way', 'who', 'boy', 'did', 'its',
    'let', 'put', 'say', 'she', 'too', 'use', 'that', 'with', 'have', 'this', 'will', 'your', 'from', 'they', 'know',
    'want', 'been', 'good', 'much', 'some', 'time', 'very', 'when', 'come', 'here', 'just', 'like', 'long', 'make',
    'many', 'more', 'only', 'over', 'such', 'take', 'than', 'them', 'well', 'were', 'what', 'about', 'after', 'again',
    'also', 'back', 'because', 'before', 'could', 'every', 'first', 'found', 'great', 'hello', 'world', 'thanks',
    'please', 'sorry', 'tomorrow', 'today', 'night', 'morning', 'evening', 'maybe', 'never', 'always', 'still',
    'think', 'where', 'which', 'while', 'would', 'write', 'right', 'wrong', 'ready', 'start', 'check', 'works',
    'working', 'keyboard', 'model', 'train', 'training', 'python', 'windows', 'linux', 'macos', 'screen', 'sound',
    'video', 'music', 'photo', 'image', 'files', 'folder', 'update', 'install', 'setup', 'config', 'settings',
    'server', 'client', 'local', 'cloud', 'space', 'hugging', 'face', 'openai', 'google', 'gemini', 'claude',
}

WM_INPUTLANGCHANGEREQUEST = 0x0050
HKL_EN = 0x04090409
HKL_RU = 0x04190419


def switch_window_layout(lang: str) -> None:
    """Switch active foreground window keyboard layout between 'ru' and 'en'."""
    try:
        user32 = ctypes.windll.user32
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return
        target = HKL_RU if lang == 'ru' else HKL_EN
        user32.PostMessageW(hwnd, WM_INPUTLANGCHANGEREQUEST, 0, target)
    except Exception:
        pass


def load_en_words(en_dict_path: Path) -> tuple[set[str], set[str]]:
    """Return (en_shield_50k, en_targets_top3k).
    50k protects English words from false EN->RU switches;
    top3k ensures obscure words like 'nene' NEVER hijack Russian typos like 'туту'."""
    shield = set(COMMON_EN) | set(TECH_SAFE)
    targets = set(COMMON_EN) | set(TECH_SAFE)
    if en_dict_path.exists():
        idx = 0
        with en_dict_path.open('r', encoding='utf-8', errors='ignore') as f:
            for line in f:
                parts = line.strip().split()
                if not parts:
                    continue
                w = parts[0].lower()
                if len(w) >= 2 and w.isalpha():
                    shield.add(w)
                    if idx < 3000 and len(w) >= 4:
                        targets.add(w)
                    idx += 1
    return shield, targets


def _damerau_levenshtein(a: str, b: str) -> int:
    la, lb = len(a), len(b)
    if abs(la - lb) > 2:
        return abs(la - lb)
    d = [[0] * (lb + 1) for _ in range(la + 1)]
    for i in range(la + 1):
        d[i][0] = i
    for j in range(lb + 1):
        d[0][j] = j
    for i in range(1, la + 1):
        for j in range(1, lb + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + cost)
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                d[i][j] = min(d[i][j], d[i - 2][j - 2] + 1)
    return d[la][lb]


def _match_case(mapped: str, new_word: str) -> str:
    if not mapped or not new_word:
        return new_word
    if len(mapped) >= 2 and mapped.isupper():
        return new_word.upper()
    if mapped[0].isupper() and new_word[0].islower():
        return new_word[0].upper() + new_word[1:]
    return new_word


def _split_en_wrappers(raw_word: str) -> tuple[str, str, str]:
    """Strip non-JCUKEN outer wrappers like '(' or trailing '!', '?', ')', '/' while preserving JCUKEN letters."""
    lead = ''
    trail = ''
    core = raw_word
    while core and core[0] in '(':
        lead += core[0]
        core = core[1:]
    while core and core[-1] in '!?)/':
        trail = core[-1] + trail
        core = core[:-1]
    return lead, core, trail


def _map_en_trail(trail: str) -> str:
    """Convert trailing EN-layout Russian punctuation ('/' -> '.', '?' -> ',') while keeping '!' / ')'."""
    out = []
    for ch in trail:
        if ch == '/':
            out.append('.')
        elif ch == '?':
            out.append(',')
        else:
            out.append(ch)
    return ''.join(out)


class LayoutSwitcher:
    def __init__(self, ru_engine, words_bin: Path, en_engine=None):
        self.ru = ru_engine
        self.en = en_engine
        self.en_words, self.en_targets = load_en_words(words_bin)

    def _ru_valid(self, w: str) -> bool:
        nw = w.lower().replace('ё', 'е')
        return nw in self.ru.valid

    def _ru_prefix(self) -> str:
        line = getattr(self.ru, 'line', '') or ''
        return line if (line and line[-1].isspace()) else ''

    def check_en_to_ru(self, raw_word: str) -> dict | None:
        """Detect Russian word typed on English layout (e.g. 'ghbdtn' -> 'привет', 'ghjljk;fq' -> 'продолжай')."""
        lead, core, trail = _split_en_wrappers(raw_word)
        if len(core) < 3 or len(core) > 24:
            return None
        # Allow ':'/'<'/'>' inside ALL-CAPS words (uppercase Ж/Б/Ю on RU layout), block URLs/paths/handles.
        is_all_caps = all(not c.isalpha() or c.isupper() for c in core) and any(c.isalpha() for c in core)
        bad_chars = '/\\@_#$%^&*+=|' if is_all_caps else '/\\:@_#$%^&*+=<>|'
        if any(ch.isdigit() or ch in bad_chars for ch in core):
            return None
        if not is_all_caps and any(ch.isupper() for ch in core[1:]):
            return None
        low = core.lower()
        if low in self.en_words or low in TECH_SAFE:
            return None

        mapped = core.translate(EN_TO_RU)
        mlow = mapped.lower().replace('ё', 'е')
        has_punct_clue = any(ch in "[];',.`:{}<>\"" for ch in core)
        ru_trail = _map_en_trail(trail)

        if RU_WORD_RE.match(mlow) and self._ru_valid(mlow):
            fr = self.ru.freq.get(mlow, 0)
            if len(mlow) == 3 and not has_punct_clue and fr < 800:
                return None
            if len(mlow) < 6 and self.ru.lm and self.ru.lm.ready:
                lp = self.ru.lm.score_candidates('', [mlow]).get(mlow, -99.0)
                avg_lp = lp / max(len(mlow) + 1, 1)
                min_lp = -3.2 if len(mlow) == 4 and fr < 20 else -3.6
                if avg_lp < min_lp and fr < 300:
                    return None
            elif len(mlow) == 4 and not has_punct_clue and fr < 20:
                return None
            return {'oldWord': raw_word, 'newWord': lead + mapped + ru_trail, 'targetLang': 'ru', 'conf': 98}

        # Wrong-layout + typo rescue when word contains unmistakable JCUKEN punctuation keys
        if has_punct_clue and len(mlow) >= 4 and RU_WORD_RE.match(mlow):
            fx = self.ru._find_fix(mlow, prefix=self._ru_prefix())
            if fx:
                cand = fx['newWord'].lower().replace('ё', 'е')
                dist = _damerau_levenshtein(mlow, cand)
                max_d = 2 if len(mlow) >= 5 else 1
                min_c = 82 if len(mlow) >= 5 else 88
                if cand != mlow and dist <= max_d and fx.get('conf', 0) >= min_c:
                    return {
                        'oldWord': raw_word,
                        'newWord': lead + _match_case(mapped, fx['newWord']) + ru_trail,
                        'targetLang': 'ru',
                        'conf': fx['conf'],
                    }
        return None

    def check_en_to_ru_fuzzy(self, raw_word: str) -> dict | None:
        """Rescue Russian words typed on EN layout WITH 1 typo (e.g. 'ghbdnt' -> 'привет',
        'yjhvfknyj' -> 'нормально'). Called AFTER English autofix found no English fix."""
        if len(raw_word) < 4 or len(raw_word) > 24:
            return None
        if any(ch.isdigit() or ch in '/\\:@_#$%^&*+=<>|' for ch in raw_word):
            return None
        if any(ch.isupper() for ch in raw_word[1:]):
            return None
        low = raw_word.lower()
        if low in self.en_words or low in TECH_SAFE:
            return None
        # Block repeated short slang/gibberish like 'frfr', 'haha', 'keke'
        if len(low) == 4 and low[:2] == low[2:]:
            return None
        if self.en is not None and self.en.find_fix(low):
            return None

        mapped = raw_word.translate(EN_TO_RU)
        mlow = mapped.lower().replace('ё', 'е')
        if not RU_WORD_RE.match(mlow):
            return None
        fx = self.ru._find_fix(mlow, prefix=self._ru_prefix())
        if not fx:
            return None
        cand = fx['newWord'].lower().replace('ё', 'е')
        if cand == mlow or len(cand) < 4:
            return None
        if _damerau_levenshtein(mlow, cand) != 1:
            return None
        conf = fx.get('conf', 0)
        fr = self.ru.freq.get(cand, 0)
        if len(mlow) == 4:
            ok = conf >= 92 and fr >= 600
        elif len(mlow) == 5:
            ok = conf >= 88 and fr >= (400 if len(cand) == 4 else 100)
        else:
            ok = conf >= 85 and fr >= 25
        if not ok:
            return None
        return {
            'oldWord': raw_word,
            'newWord': _match_case(mapped, fx['newWord']),
            'targetLang': 'ru',
            'conf': conf,
        }

    def check_ru_to_en_priority(self, raw_word: str) -> dict | None:
        """High-confidence RU -> EN switch for unmistakable tech/common words (e.g. 'пшерги' -> 'github')
        BEFORE 2-edit Russian deletion guesses can hijack them into 'перми'."""
        if len(raw_word) < 4 or len(raw_word) > 20:
            return None
        low = raw_word.lower().replace('ё', 'е')
        if self._ru_valid(low):
            return None
        mapped = raw_word.translate(RU_TO_EN)
        mlow = mapped.lower()
        if not EN_WORD_RE.match(mlow):
            return None
        if mlow in TECH_SAFE or mlow in COMMON_EN:
            return {'oldWord': raw_word, 'newWord': mapped, 'targetLang': 'en', 'conf': 98}
        return None

    def check_ru_to_en(self, raw_word: str, in_ru_sentence: bool = False) -> dict | None:
        """Detect English word typed on Russian layout (exact or 1-typo, e.g. 'руддщ' / 'руддщц' -> 'hello').
        Never hijacks Russian typos like 'туту -> nene'."""
        min_len = 5 if in_ru_sentence else 4
        if len(raw_word) < min_len or len(raw_word) > 20:
            return None
        low = raw_word.lower().replace('ё', 'е')
        if self._ru_valid(low):
            return None
        mapped = raw_word.translate(RU_TO_EN)
        mlow = mapped.lower()
        if not EN_WORD_RE.match(mlow):
            return None
        if mlow in self.en_targets and len(mlow) >= min_len:
            return {'oldWord': raw_word, 'newWord': mapped, 'targetLang': 'en', 'conf': 96}
        # 1-edit RU -> EN rescue (called only after Russian autofix found NO Russian fix)
        if self.en is not None and len(mlow) >= (6 if in_ru_sentence else 5):
            ef = self.en.find_fix(mlow)
            if ef:
                cand = ef['newWord'].lower()
                if cand != mlow and cand in self.en_targets and ef.get('conf', 0) >= 85 and _damerau_levenshtein(mlow, cand) == 1:
                    return {
                        'oldWord': raw_word,
                        'newWord': _match_case(mapped, ef['newWord']),
                        'targetLang': 'en',
                        'conf': ef['conf'],
                    }
        return None

    def convert_selection(self, text: str) -> tuple[str, str]:
        """Smart whole-line / selection layout conversion (EN <-> RU), preserving URLs & code tokens."""
        if not text:
            return '', ''
        lat = sum(1 for c in text if 'a' <= c.lower() <= 'z')
        cyr = sum(1 for c in text if ('а' <= c.lower() <= 'я') or c.lower() == 'ё')
        target = 'ru' if lat >= cyr else 'en'
        table = EN_TO_RU_LINE if target == 'ru' else RU_TO_EN_LINE

        parts = re.split(r'(\s+)', text)
        out = []
        for p in parts:
            if not p or p.isspace():
                out.append(p)
            elif p.startswith(('http://', 'https://', 'www.', '@', '#')) or ('@' in p and '.' in p):
                out.append(p)
            else:
                out.append(p.translate(table))
        return ''.join(out), target
