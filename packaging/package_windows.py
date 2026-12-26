"""Assemble the upload directory locally. Does not publish or create a tag."""
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parent.parent
RELEASE = ROOT/'release'
DIST = ROOT/'dist'


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def run(*cmd, **kw):
    subprocess.run(cmd, check=True, **kw)


def validate(portable, installer):
    with tempfile.TemporaryDirectory(prefix='Tolk Проверка ') as target:
        temp=Path(target)
        parent=temp/'распаковка'
        profile=temp/'профиль'
        profile.mkdir()
        env=dict(os.environ,TOLK_SETUP_DRY='1',TOLK_INSTALL_DIR=str(parent),
                 LOCALAPPDATA=str(profile),APPDATA=str(profile))
        # Verify the actual embedded payload against the portable zip.
        with zipfile.ZipFile(portable) as files:
            assert files.testzip() is None
            paths=set(files.namelist())
            forbidden={'user_words.txt','config.json','stats.json','personal_memory.json','debug.log','open_ui.flag'}
            assert not any(Path(p).name.lower() in forbidden for p in paths)
            assert {'Tolk/Tolk.exe','Tolk/TolkRuntime.exe','Tolk/_internal/engine/tolk_core.dll'} <= paths
            files.extractall(temp/'portable')
            run(temp/'portable'/'Tolk'/'Tolk.exe','--self-test',env=env,timeout=60)
            run(installer,env=env,timeout=60)
            for name in paths:
                assert sha(parent/name)==sha(temp/'portable'/name),name
        # A second install must preserve custom files and model packs.
        probe=parent/'Tolk'/'engine'/'user-probe.txt'
        probe.parent.mkdir(exist_ok=True)
        probe.write_text('keep')
        run(installer,env=env,timeout=60)
        assert probe.read_text()=='keep'
        run(parent/'Tolk'/'Tolk.exe','--self-test',env=env,timeout=60)
        print('Portable, setup, repeat extraction, Cyrillic paths and WebView2 checks passed.')


def main():
    os.chdir(ROOT)
    version=re.search(r"^APP_VERSION = '([^']+)'",(ROOT/'src'/'updater.py').read_text('utf8'),re.M)[1]
    tag='v'+version
    if len(sys.argv)>1 and sys.argv[1]!=tag:
        raise SystemExit('Requested tag differs from APP_VERSION')
    setup=ROOT/'native'/'tolk_setup'
    for folder in (setup,ROOT/'native'/'pearl'):
        assert f'version = "{version}"' in (folder/'Cargo.toml').read_text('utf8')
    run(sys.executable,'train/test_native_quality.py')
    run(sys.executable,'train/test_pearl.py')
    run(sys.executable,'packaging/build_release.py')
    run(sys.executable,'browser-extension/build_extension.py')
    env=dict(os.environ)
    env.pop('RUSTFLAGS',None)
    run('cargo','build','--locked','--release',cwd=setup,env=env)
    DIST.mkdir(exist_ok=True)
    installer=DIST/f'Tolk-Setup-{tag}-x64.exe'
    alias=DIST/'Tolk-Setup-x64.exe'
    portable=DIST/'Tolk-Windows-x64-Portable.zip'
    pro=DIST/'Tolk-Pro-Model-v5.zip'
    extension=DIST/'Tolk-Chrome-Extension.zip'
    shutil.copyfile(setup/'target'/'release'/'tolk_setup.exe',installer)
    shutil.copyfile(installer,alias)
    shutil.copyfile(RELEASE/'Tolk-Windows-x64.zip',portable)
    shutil.copyfile(RELEASE/extension.name,extension)
    with zipfile.ZipFile(pro,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        z.write('engine/ru_phrase_pro.bin','engine/ru_phrase_pro.bin')
        z.writestr('README_PRO.txt','Tolk Pro v5\nCopy ru_phrase_pro.bin into %APPDATA%\\Tolk or extract the engine folder next to Tolk.exe. Restart Tolk and enable Pro under Suggestions.\n')
    for path in (extension,pro):
        with zipfile.ZipFile(path) as z:
            assert z.testzip() is None
    validate(portable,installer)
    sums=''.join(f'{sha(p)}  {p.name}\n' for p in (installer,alias,portable,pro,extension))
    (DIST/'SHA256SUMS.txt').write_text(sums,encoding='utf8')
    print(sums)


if __name__=='__main__':
    main()

