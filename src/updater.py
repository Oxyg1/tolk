"""Tolk Zero-Telemetry GitHub Releases Updater.
Strict offline-by-default: makes ZERO network connections unless the user explicitly clicks
'Check for updates' or opts in to daily release checks in settings.
Verifies SHA-256 checksums before executing any downloaded Windows setup binary.
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
import zipfile
from pathlib import Path

APP_VERSION = '1.3.5'
GITHUB_REPO = 'Oxyg1/tolk'
RELEASES_API = f'https://api.github.com/repos/{GITHUB_REPO}/releases/latest'
RELEASES_PAGE = f'https://github.com/{GITHUB_REPO}/releases/latest'
PRO_MODEL_URL = f'https://github.com/{GITHUB_REPO}/releases/latest/download/Tolk-Pro-Model-v5.zip'
PRO_MODEL_FALLBACK_URL = 'https://huggingface.co/Pulse114/tolk-weights/resolve/main/ru_phrase_pro.bin'
PRO_MODEL_SHA256 = '2870286872f50d53a755b3f1fdadac71ece48f755b9b17d399f825fe38717dcc'
PRO_MODEL_MAX_BYTES = 32 * 1024 * 1024
AUTO_CHECK_INTERVAL_SEC = 86400  # 24h when user opts in

_ALLOWED_HOSTS = (
    'api.github.com',
    'github.com',
    'objects.githubusercontent.com',
    'release-assets.githubusercontent.com',
)
_PRO_ALLOWED_HOSTS = _ALLOWED_HOSTS + (
    'huggingface.co',
    'hf.co',
    'cdn-lfs.huggingface.co',
    'cdn-lfs-us-1.huggingface.co',
    'xethub.hf.co',
)
_VER_RE = re.compile(r'(\d+)\.(\d+)\.(\d+)')


def parse_version(tag: str) -> tuple[int, int, int]:
    m = _VER_RE.search(str(tag or ''))
    if not m:
        return (0, 0, 0)
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)))


def is_newer_version(remote_tag: str, local_version: str = APP_VERSION) -> bool:
    return parse_version(remote_tag) > parse_version(local_version)


def _is_trusted_url(url: str, allowed_hosts: tuple[str, ...] = _ALLOWED_HOSTS) -> bool:
    try:
        p = urllib.parse.urlparse(url)
        if p.scheme != 'https' or not p.hostname:
            return False
        host = p.hostname.lower()
        return any(host == h or host.endswith('.' + h) for h in allowed_hosts)
    except Exception:
        return False


def _http_get_bytes(url: str, timeout: float = 12.0, max_bytes: int = 2 * 1024 * 1024) -> bytes:
    if not _is_trusted_url(url):
        raise ValueError(f'Untrusted update URL: {url}')
    req = urllib.request.Request(
        url,
        headers={
            'User-Agent': f'Tolk/{APP_VERSION}',
            'Accept': 'application/vnd.github+json',
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        if not _is_trusted_url(resp.geturl()):
            raise ValueError('Untrusted redirect target')
        data = resp.read(max_bytes + 1)
        if len(data) > max_bytes:
            raise ValueError('Response exceeded size limit')
        return data


def _extract_sha256_from_sums(sums_text: str, filename: str) -> str:
    target = filename.lower()
    for line in sums_text.splitlines():
        parts = line.strip().split()
        if len(parts) >= 2 and re.fullmatch(r'[0-9a-fA-F]{64}', parts[0]):
            name = parts[-1].lstrip('*').split('/')[-1].lower()
            if name == target:
                return parts[0].lower()
    return ''


def _clean_spawn_env() -> dict[str, str]:
    """Strip PyInstaller DLL/runtime overrides before spawning an external installer."""
    env = os.environ.copy()
    for key in ('_MEIPASS', '_MEIPASS2', 'PYTHONHOME', 'PYTHONPATH', 'TCL_LIBRARY', 'TK_LIBRARY'):
        env.pop(key, None)
    try:
        app_root = os.path.normcase(os.path.realpath(str(Path(sys.executable).resolve().parent)))
    except Exception:
        app_root = ''
    if app_root and 'PATH' in env:
        kept = []
        for entry in env['PATH'].split(os.pathsep):
            if not entry:
                continue
            try:
                norm = os.path.normcase(os.path.realpath(entry))
                if norm == app_root or norm.startswith(app_root + os.sep):
                    continue
            except Exception:
                pass
            kept.append(entry)
        env['PATH'] = os.pathsep.join(kept)
    return env


def _select_setup_asset(assets: list[dict]) -> tuple[dict | None, dict | None]:
    setup, sums = None, None
    for a in assets or []:
        name = str(a.get('name', ''))
        low = name.lower()
        if low == 'sha256sums.txt':
            sums = a
        elif low.endswith('.exe') and 'setup' in low:
            if setup is None or 'x64' in low:
                setup = a
    return setup, sums


class ReleaseUpdater:
    """Thread-safe release checker and SHA-256-verified 1-click updater."""

    def __init__(self, current_version: str = APP_VERSION, is_frozen: bool = False,
                 on_available=None, on_shutdown=None, on_log=None):
        self.current_version = current_version
        self.is_frozen = is_frozen
        self._on_available = on_available
        self._on_shutdown = on_shutdown
        self._on_log = on_log
        self._lock = threading.Lock()
        self._state = 'idle'  # idle | checking | up_to_date | available | downloading | verifying | launching | error
        self._latest_tag = ''
        self._release_url = RELEASES_PAGE
        self._setup_url = ''
        self._setup_name = ''
        self._setup_size = 0
        self._setup_sha256 = ''
        self._sums_url = ''
        self._progress = 0
        self._message = ''

    def _log(self, msg: str) -> None:
        if self._on_log:
            try:
                self._on_log(msg)
            except Exception:
                pass

    def snapshot(self) -> dict:
        with self._lock:
            return {
                'version': self.current_version,
                'state': self._state,
                'latest_tag': self._latest_tag,
                'release_url': self._release_url,
                'setup_name': self._setup_name,
                'progress': self._progress,
                'message': self._message,
            }

    def check_async(self, manual: bool = True) -> bool:
        with self._lock:
            if self._state in ('checking', 'downloading', 'verifying', 'launching'):
                return False
            self._state = 'checking'
            self._message = 'Проверка GitHub...'
            self._progress = 0
        threading.Thread(target=self._run_check, args=(manual,), daemon=True, name='tolk-update-check').start()
        return True

    def _run_check(self, manual: bool) -> None:
        try:
            raw = _http_get_bytes(RELEASES_API, timeout=10.0)
            rel = json.loads(raw.decode('utf-8'))
            tag = str(rel.get('tag_name', '')).strip()
            html_url = str(rel.get('html_url', RELEASES_PAGE)).strip()
            if not _is_trusted_url(html_url):
                html_url = RELEASES_PAGE
            setup, sums = _select_setup_asset(rel.get('assets') or [])
            sha = ''
            if setup:
                dig = str(setup.get('digest') or '').strip().lower()
                if dig.startswith('sha256:') and len(dig) == 71:
                    sha = dig[7:]
            newer = bool(tag) and is_newer_version(tag, self.current_version)
            with self._lock:
                self._latest_tag = tag
                self._release_url = html_url
                self._setup_url = str(setup.get('browser_download_url', '')) if setup else ''
                self._setup_name = str(setup.get('name', '')) if setup else ''
                self._setup_size = int(setup.get('size', 0) or 0) if setup else 0
                self._setup_sha256 = sha
                self._sums_url = str(sums.get('browser_download_url', '')) if sums else ''
                if newer:
                    self._state = 'available'
                    self._message = f'Доступна {tag}'
                else:
                    self._state = 'up_to_date'
                    self._message = f'Актуальная · v{self.current_version}'
            self._log(f'UPDATE_CHECK: current=v{self.current_version} latest={tag} newer={newer}')
            if newer and self._on_available:
                self._on_available(tag, html_url)
        except Exception as e:
            self._log(f'UPDATE_ERR: {e}')
            with self._lock:
                self._state = 'error' if manual else 'idle'
                self._message = 'Нет связи с GitHub' if manual else ''

    def install_async(self) -> bool:
        with self._lock:
            if self._state != 'available':
                return False
            url, name, size, sha, sums_url, page, tag = (
                self._setup_url, self._setup_name, self._setup_size,
                self._setup_sha256, self._sums_url, self._release_url, self._latest_tag,
            )
            if not url or not _is_trusted_url(url):
                webbrowser.open(page)
                return False
            self._state = 'downloading'
            self._progress = 0
            self._message = 'Загрузка 0%...'
        threading.Thread(
            target=self._run_install,
            args=(url, name, size, sha, sums_url, page, tag),
            daemon=True,
            name='tolk-update-dl',
        ).start()
        return True

    def _run_install(self, url: str, name: str, total: int, expected_sha: str,
                     sums_url: str, page: str, tag: str) -> None:
        dest = None
        try:
            if not expected_sha and sums_url and _is_trusted_url(sums_url):
                sums_txt = _http_get_bytes(sums_url, timeout=10.0).decode('utf-8', errors='ignore')
                expected_sha = _extract_sha256_from_sums(sums_txt, name)
            if not expected_sha:
                # Never execute an unverified binary — open official GitHub release page instead
                webbrowser.open(page)
                with self._lock:
                    self._state = 'available'
                    self._message = 'Открыт релиз на GitHub'
                return

            tmp_dir = Path(tempfile.gettempdir()) / f'tolk-update-{re.sub(r"[^0-9A-Za-z._-]", "", tag or "new")}'
            tmp_dir.mkdir(parents=True, exist_ok=True)
            safe_name = Path(name).name if name.lower().endswith('.exe') else 'Tolk-Setup-x64.exe'
            dest = tmp_dir / safe_name

            req = urllib.request.Request(url, headers={'User-Agent': f'Tolk/{self.current_version}'})
            h = hashlib.sha256()
            got = 0
            with urllib.request.urlopen(req, timeout=30.0) as resp:
                if not _is_trusted_url(resp.geturl()):
                    raise ValueError('Untrusted download redirect')
                clen = int(resp.headers.get('Content-Length') or total or 0)
                with dest.open('wb') as out:
                    while True:
                        chunk = resp.read(131072)
                        if not chunk:
                            break
                        out.write(chunk)
                        h.update(chunk)
                        got += len(chunk)
                        if clen > 0:
                            pct = min(99, int(got * 100 // clen))
                            with self._lock:
                                self._progress = pct
                                self._message = f'Загрузка {pct}%...'

            with self._lock:
                self._state = 'verifying'
                self._progress = 100
                self._message = 'Проверка SHA-256...'
            actual_sha = h.hexdigest().lower()
            if actual_sha != expected_sha.lower():
                dest.unlink(missing_ok=True)
                raise ValueError(f'SHA-256 mismatch: {actual_sha[:12]} != {expected_sha[:12]}')

            with self._lock:
                self._state = 'launching'
                self._message = 'Запуск установщика...'
            self._log(f'UPDATE_INSTALL: verified SHA-256 for {dest.name}, launching')
            cflags = 0
            if os.name == 'nt':
                cflags = getattr(subprocess, 'DETACHED_PROCESS', 0) | getattr(subprocess, 'CREATE_NEW_PROCESS_GROUP', 0)
            subprocess.Popen(
                [str(dest)],
                cwd=str(tmp_dir),
                env=_clean_spawn_env(),
                creationflags=cflags,
                close_fds=True,
            )
            if self._on_shutdown:
                time.sleep(0.25)
                self._on_shutdown()
        except Exception as e:
            if dest and dest.exists():
                try:
                    dest.unlink(missing_ok=True)
                except Exception:
                    pass
            self._log(f'UPDATE_DL_ERR: {e}')
            with self._lock:
                self._state = 'error'
                self._message = 'Ошибка загрузки'


class ProModelInstaller:
    """Thread-safe 1-click downloader & SHA-256 verifier for Tolk Pro v5."""

    def __init__(self, dest_dir: Path, current_version: str = APP_VERSION,
                 url: str = PRO_MODEL_URL, fallback_url: str = PRO_MODEL_FALLBACK_URL,
                 expected_sha256: str = PRO_MODEL_SHA256,
                 on_installed=None, on_log=None):
        self.dest_dir = Path(dest_dir)
        self.current_version = current_version
        self.urls = [u for u in (url, fallback_url) if u]
        self.expected_sha256 = expected_sha256.lower()
        self._on_installed = on_installed
        self._on_log = on_log
        self._lock = threading.Lock()
        self._state = 'idle'  # idle | downloading | verifying | loading | installed | error
        self._progress = 0
        self._message = ''

    def _log(self, msg: str) -> None:
        if self._on_log:
            try:
                self._on_log(msg)
            except Exception:
                pass

    def snapshot(self) -> dict:
        with self._lock:
            return {
                'state': self._state,
                'progress': self._progress,
                'message': self._message,
            }

    def install_async(self) -> bool:
        with self._lock:
            if self._state in ('downloading', 'verifying', 'loading'):
                return False
            self._state = 'downloading'
            self._progress = 0
            self._message = 'Загрузка Pro v5: 0%…'
        threading.Thread(target=self._run, daemon=True, name='tolk-pro-dl').start()
        return True

    def _download_one(self, url: str, dl_tmp: Path) -> bool:
        if not _is_trusted_url(url, _PRO_ALLOWED_HOSTS):
            raise ValueError('Untrusted Pro model URL')
        req = urllib.request.Request(url, headers={'User-Agent': f'Tolk/{self.current_version}'})
        got = 0
        with urllib.request.urlopen(req, timeout=20.0) as resp:
            if not _is_trusted_url(resp.geturl(), _PRO_ALLOWED_HOSTS):
                raise ValueError('Untrusted redirect target')
            clen = int(resp.headers.get('Content-Length') or 0)
            if clen > PRO_MODEL_MAX_BYTES:
                raise ValueError('Archive too large')
            with dl_tmp.open('wb') as out:
                while True:
                    chunk = resp.read(131072)
                    if not chunk:
                        break
                    got += len(chunk)
                    if got > PRO_MODEL_MAX_BYTES:
                        raise ValueError('Download exceeded size limit')
                    out.write(chunk)
                    if clen > 0:
                        pct = min(99, int(got * 100 // clen))
                        mb = got / 1048576.0
                        tot = clen / 1048576.0
                        with self._lock:
                            self._progress = pct
                            self._message = f'Загрузка Pro v5: {pct}% ({mb:.1f} / {tot:.1f} МБ)…'
        return url.lower().endswith('.zip')

    def _run(self) -> None:
        dl_tmp = None
        bin_tmp = None
        try:
            self.dest_dir.mkdir(parents=True, exist_ok=True)
            dl_tmp = self.dest_dir / 'Tolk-Pro-Model-v5.part'
            bin_tmp = self.dest_dir / 'ru_phrase_pro.bin.tmp'
            dest_bin = self.dest_dir / 'ru_phrase_pro.bin'

            is_zip = False
            last_err = None
            for i, url in enumerate(self.urls):
                try:
                    if i > 0:
                        with self._lock:
                            self._progress = 0
                            self._message = 'Переключение на зеркало…'
                    is_zip = self._download_one(url, dl_tmp)
                    last_err = None
                    break
                except Exception as e:
                    last_err = e
                    self._log(f'PRO_DL_TRY[{i}]: {e}')
            if last_err is not None:
                raise last_err

            with self._lock:
                self._state = 'verifying'
                self._progress = 100
                self._message = 'Проверка SHA-256 и распаковка…'

            h = hashlib.sha256()
            extracted = 0
            if is_zip:
                with zipfile.ZipFile(dl_tmp, 'r') as zf:
                    member = next(
                        (m for m in zf.infolist() if not m.is_dir() and m.filename.replace('\\', '/').endswith('ru_phrase_pro.bin')),
                        None,
                    )
                    if member is None or member.file_size <= 0 or member.file_size > PRO_MODEL_MAX_BYTES:
                        raise ValueError('ru_phrase_pro.bin missing or invalid in archive')
                    with zf.open(member, 'r') as src, bin_tmp.open('wb') as dst:
                        while True:
                            buf = src.read(131072)
                            if not buf:
                                break
                            extracted += len(buf)
                            if extracted > PRO_MODEL_MAX_BYTES:
                                raise ValueError('Extracted model exceeded size limit')
                            dst.write(buf)
                            h.update(buf)
            else:
                with dl_tmp.open('rb') as src, bin_tmp.open('wb') as dst:
                    while True:
                        buf = src.read(131072)
                        if not buf:
                            break
                        dst.write(buf)
                        h.update(buf)

            actual = h.hexdigest().lower()
            if actual != self.expected_sha256:
                raise ValueError(f'SHA-256 mismatch: {actual[:12]} != {self.expected_sha256[:12]}')

            os.replace(bin_tmp, dest_bin)
            bin_tmp = None

            with self._lock:
                self._state = 'loading'
                self._message = 'Подключение Pro v5…'

            ok = bool(self._on_installed(dest_bin)) if self._on_installed else True
            if not ok:
                raise RuntimeError('Не удалось активировать Pro-модель')

            self._log(f'PRO_INSTALL: verified SHA-256 and activated {dest_bin.name}')
            with self._lock:
                self._state = 'installed'
                self._progress = 100
                self._message = 'Модель Pro v5 подключена'
        except Exception as e:
            self._log(f'PRO_INSTALL_ERR: {e}')
            msg = 'Ошибка проверки файла' if 'SHA-256' in str(e) else 'Нет связи с сервером загрузки'
            with self._lock:
                self._state = 'error'
                self._message = msg
        finally:
            for tmp in (dl_tmp, bin_tmp):
                if tmp and tmp.exists():
                    try:
                        tmp.unlink(missing_ok=True)
                    except Exception:
                        pass
