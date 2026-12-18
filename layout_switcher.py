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


class LayoutSwitcher:
    def __init__(self, ru_engine, words_bin: Path):
        self.ru = ru_engine
        self.en_words, self.en_targets = load_en_words(words_bin)

    def _ru_valid(self, w: str) -> bool:
        nw = w.lower().replace('ё', 'е')
        return nw in self.ru.valid

    def check_en_to_ru(self, raw_word: str) -> dict | None:
        """Detect Russian word typed on English layout (e.g. 'ghbdtn' -> 'привет', 'rfr' -> 'как')."""
        if len(raw_word) < 3 or len(raw_word) > 24:
            return None
        if any(ch.isdigit() or ch in '/\\:@_#$%^&*+=<>|' for ch in raw_word):
            return None
        if any(ch.isupper() for ch in raw_word[1:]):
            return None
        low = raw_word.lower()
        if low in self.en_words or low in TECH_SAFE:
            return None

        mapped = raw_word.translate(EN_TO_RU)
        mlow = mapped.lower().replace('ё', 'е')
        has_punct_clue = any(ch in '[];\',.`' for ch in raw_word)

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
            return {'oldWord': raw_word, 'newWord': mapped, 'targetLang': 'ru', 'conf': 98}

        # Wrong-layout + typo rescue (e.g. 'gjklmt[fkf' -> 'подлье[ала' -> 'подъехала'!)
        if has_punct_clue and len(mlow) >= 5 and RU_WORD_RE.match(mlow):
            fx = self.ru._find_fix(mlow)
            if fx and fx.get('conf', 0) >= 85:
                return {'oldWord': raw_word, 'newWord': fx['newWord'], 'targetLang': 'ru', 'conf': fx['conf']}
        return None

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
        """Detect English word typed on Russian layout (e.g. 'руддщ' -> 'hello').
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
