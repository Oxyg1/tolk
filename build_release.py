"""Build standalone 100%-original Windows release (Tolk.exe + Tolk-Windows-x64.zip + SHA256SUMS.txt)
using portable x86-64-v3 (AVX2) Rust DLL, zero Node.js, zero third-party weights."""
import hashlib
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

BASE = Path(__file__).resolve().parent
ENG = BASE / 'engine'
REL = BASE / 'release'

ORIGINAL_ASSETS = [
    'tolk_core.dll',
    'ru_core_nat.bin',
    'ru_phrase_nat.bin',
    'ru_valid_hash.bin',
    'ru_dict_nat.bin',
    'ru_eyo_nat.bin',
    'ru_guard.bin',
    'en_core_nat.bin',
    'en_dict_nat.bin',
    'en_50k.txt',
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    REL.mkdir(parents=True, exist_ok=True)
    # Clean legacy KlavaAI release artifacts if present
    for old in (REL / 'KlavaAI', REL / 'KlavaAI-Windows-x64.zip'):
        if old.is_dir():
            shutil.rmtree(old, ignore_errors=True)
        elif old.exists():
            old.unlink(missing_ok=True)

    cmd = [
        sys.executable, '-m', 'PyInstaller',
        '--noconfirm', '--clean', '--windowed', '--onedir',
        '--name', 'Tolk',
        '--icon', str(BASE / 'tolk.ico'),
        '--distpath', str(REL),
        '--workpath', str(BASE / 'build_pyi'),
        '--specpath', str(BASE / 'build_pyi'),
        '--add-data', f'{BASE / "tolk.ico"};.',
        '--exclude-module', 'numpy',
        '--exclude-module', 'torch',
        '--exclude-module', 'scipy',
        '--exclude-module', 'cv2',
        '--exclude-module', 'matplotlib',
        '--exclude-module', 'pandas',
        '--hidden-import', 'comtypes.gen',
        '--hidden-import', 'comtypes.client',
        '--hidden-import', 'pystray._win32',
        '--hidden-import', 'ajazz_ak980',
        '--hidden-import', 'stats_card',
        '--hidden-import', 'updater',
    ]
    for fname in ORIGINAL_ASSETS:
        src = ENG / fname
        assert src.exists(), f'Missing asset: {src}'
        cmd += ['--add-data', f'{src};engine']
    cmd.append(str(BASE / 'app.py'))

    print('Building standalone Tolk.exe (portable AVX2, 100% original RU+EN weights)...', flush=True)
    subprocess.run(cmd, check=True)

    app_dir = REL / 'Tolk'
    for doc in ('README.md', 'LICENSE', 'QUALITY.md'):
        p = BASE / doc
        if p.exists():
            shutil.copy2(p, app_dir / doc)

    zip_path = REL / 'Tolk-Windows-x64.zip'
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for p in app_dir.rglob('*'):
            if p.is_file():
                zf.write(p, p.relative_to(REL))

    exe_path = app_dir / 'Tolk.exe'
    sums = [
        f'{sha256_file(exe_path)}  Tolk/Tolk.exe',
        f'{sha256_file(zip_path)}  Tolk-Windows-x64.zip',
        f'{sha256_file(ENG / "tolk_core.dll")}  tolk_core.dll',
        f'{sha256_file(BASE / "web-demo" / "assets" / "tolk.wasm")}  tolk.wasm',
    ]
    (REL / 'SHA256SUMS.txt').write_text('\n'.join(sums) + '\n', encoding='utf-8')

    exe_mb = exe_path.stat().st_size / 1048576
    dir_mb = sum(p.stat().st_size for p in app_dir.rglob('*') if p.is_file()) / 1048576
    zip_mb = zip_path.stat().st_size / 1048576
    print(f'RELEASE READY: {exe_path} ({exe_mb:.1f} MB exe | {dir_mb:.1f} MB folder | {zip_mb:.1f} MB ZIP)', flush=True)
    print('\n'.join(sums), flush=True)


if __name__ == '__main__':
    main()
