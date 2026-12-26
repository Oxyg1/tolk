"""Build standalone 100%-original Windows release (Tolk.exe + Tolk-Windows-x64.zip + SHA256SUMS.txt)
using portable x86-64-v3 (AVX2) Rust DLL, zero Node.js, zero third-party weights."""
import hashlib
import os
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
SRC = BASE / 'src'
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
    # Rebuild the offline interface before compiling the native shell.
    project = BASE / 'native' / 'pearl'
    subprocess.run([sys.executable, 'bundle.py'], cwd=project, check=True)
    env = dict(os.environ)
    env.pop('RUSTFLAGS', None)
    subprocess.run(['cargo','build','--release','--locked'],cwd=project,env=env,check=True)
    # Clean legacy KlavaAI release artifacts if present
    for old in (REL / 'KlavaAI', REL / 'KlavaAI-Windows-x64.zip'):
        if old.is_dir():
            shutil.rmtree(old, ignore_errors=True)
        elif old.exists():
            old.unlink(missing_ok=True)

    cmd = [
        sys.executable, '-m', 'PyInstaller',
        '--noconfirm', '--clean', '--console', '--onedir',
        '--name', 'TolkRuntime',
        '--paths', str(SRC),
        '--icon', str(SRC / 'tolk.ico'),
        '--distpath', str(BASE / 'build_pearl'),
        '--workpath', str(BASE / 'build_pyi'),
        '--specpath', str(BASE / 'build_pyi'),
        '--add-data', f'{SRC / "tolk.ico"};.',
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
    cmd.append(str(SRC / 'app.py'))

    print('Building standalone Tolk.exe (portable AVX2, 100% original RU+EN weights)...', flush=True)
    subprocess.run(cmd, check=True)

    app_dir = REL / 'Tolk'
    # Stage from a fresh PyInstaller directory, never include a local profile.
    runtime = BASE / 'build_pearl' / 'TolkRuntime'
    if app_dir.exists():
        if app_dir.is_symlink() or app_dir.resolve() != REL.resolve()/'Tolk':
            raise RuntimeError('Unexpected release directory')
        shutil.rmtree(app_dir)
    shutil.copytree(runtime,app_dir)
    shutil.copy2(project/'target'/'release'/'tolk-pearl.exe',app_dir/'Tolk.exe')
    shutil.copy2(project/'ui'/'tabler-LICENSE.txt',app_dir/'Tabler-LICENSE.txt')
    ver_m = re.search(r"^APP_VERSION = '([^']+)'", (SRC / 'updater.py').read_text('utf-8'), re.M)
    notes_name = f"RELEASE_NOTES_v{ver_m[1]}.md" if ver_m else 'RELEASE_NOTES_v1.3.2.md'
    for src_doc in (BASE / 'README.md', BASE / 'LICENSE', BASE / 'docs' / 'QUALITY.md', BASE / 'docs' / 'releases' / notes_name):
        if src_doc.exists():
            shutil.copy2(src_doc, app_dir / src_doc.name)

    subprocess.run([str(app_dir/'Tolk.exe'),'--self-test'],check=True,timeout=60)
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
