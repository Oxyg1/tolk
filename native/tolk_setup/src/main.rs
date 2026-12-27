//! Tolk 1-Click Zero-Admin Windows Installer (native Rust, 0 external deps).
//! Embeds Tolk-Windows-x64.zip, extracts to %LOCALAPPDATA%\Tolk (or TOLK_INSTALL_DIR),
//! creates Start Menu & Desktop shortcuts, and launches Tolk.exe immediately.
#![windows_subsystem = "windows"]

use std::env;
use std::fs;
use std::io::{self, Cursor};
use std::os::windows::process::CommandExt;
use std::path::{Path, PathBuf};
use std::process::Command;

const CREATE_NO_WINDOW: u32 = 0x0800_0000;
const PAYLOAD_ZIP: &[u8] = include_bytes!("../../../release/Tolk-Windows-x64.zip");

fn run_hidden(prog: &str, args: &[&str]) -> bool {
    Command::new(prog)
        .args(args)
        .creation_flags(CREATE_NO_WINDOW)
        .status()
        .map(|s| s.success())
        .unwrap_or(false)
}

fn msg_err(text: &str) {
    let escaped = text.replace('\'', "''");
    let script = format!(
        "Add-Type -AssemblyName PresentationFramework; [System.Windows.MessageBox]::Show('{escaped}','Tolk Setup','OK','Error') | Out-Null"
    );
    let _ = run_hidden(
        "powershell.exe",
        &["-NoProfile", "-WindowStyle", "Hidden", "-Command", &script],
    );
}

fn install_dir() -> PathBuf {
    if let Ok(custom) = env::var("TOLK_INSTALL_DIR") {
        if !custom.trim().is_empty() {
            return PathBuf::from(custom);
        }
    }
    let base = env::var("LOCALAPPDATA")
        .or_else(|_| env::var("USERPROFILE"))
        .unwrap_or_else(|_| ".".to_string());
    PathBuf::from(base)
}

fn files_equal(a: &Path, b: &Path) -> bool {
    let (Ok(ma), Ok(mb)) = (fs::metadata(a), fs::metadata(b)) else {
        return false;
    };
    if ma.len() != mb.len() {
        return false;
    }
    matches!((fs::read(a), fs::read(b)), (Ok(ba), Ok(bb)) if ba == bb)
}

fn cleanup_stale_backups(dir: &Path) {
    let Ok(entries) = fs::read_dir(dir) else { return };
    for entry in entries.flatten() {
        let p = entry.path();
        if p.is_dir() {
            cleanup_stale_backups(&p);
        } else if p.extension().and_then(|s| s.to_str()) == Some("tolk-old") {
            let _ = fs::remove_file(&p);
        }
    }
}

fn install_file(src: &Path, dst: &Path) -> Result<(), String> {
    if let Some(parent) = dst.parent() {
        fs::create_dir_all(parent).map_err(|e| format!("mkdir {}: {e}", parent.display()))?;
    }
    let mut last_err = String::new();
    for attempt in 0..25 {
        match fs::rename(src, dst) {
            Ok(()) => return Ok(()),
            Err(e) => {
                if dst.exists() && files_equal(src, dst) {
                    let _ = fs::remove_file(src);
                    return Ok(());
                }
                if dst.exists() && attempt == 3 {
                    let mut bak_name = dst.file_name().unwrap_or_default().to_os_string();
                    bak_name.push(".tolk-old");
                    let bak = dst.with_file_name(bak_name);
                    let _ = fs::remove_file(&bak);
                    if fs::rename(dst, &bak).is_ok() && fs::rename(src, dst).is_ok() {
                        let _ = fs::remove_file(&bak);
                        return Ok(());
                    }
                }
                last_err = format!("replace {}: {e}", dst.display());
                std::thread::sleep(std::time::Duration::from_millis(100));
            }
        }
    }
    Err(last_err)
}

fn move_tree(src: &Path, dst: &Path) -> Result<(), String> {
    fs::create_dir_all(dst).map_err(|e| format!("mkdir {}: {e}", dst.display()))?;
    let entries = fs::read_dir(src).map_err(|e| format!("readdir {}: {e}", src.display()))?;
    for entry in entries {
        let entry = entry.map_err(|e| format!("entry {}: {e}", src.display()))?;
        let from = entry.path();
        let to = dst.join(entry.file_name());
        if from.is_dir() {
            move_tree(&from, &to)?;
        } else {
            install_file(&from, &to)?;
        }
    }
    Ok(())
}

fn extract_embedded_zip(dest_parent: &Path) -> Result<(), String> {
    let staging = dest_parent.join(format!(".tolk-staging-{}", std::process::id()));
    let _ = fs::remove_dir_all(&staging);
    fs::create_dir_all(&staging).map_err(|e| format!("mkdir {}: {e}", staging.display()))?;
    let res = (|| -> Result<(), String> {
        let mut archive = zip::ZipArchive::new(Cursor::new(PAYLOAD_ZIP))
            .map_err(|e| format!("open zip: {e}"))?;
        for i in 0..archive.len() {
            let mut entry = archive.by_index(i).map_err(|e| format!("entry {i}: {e}"))?;
            let Some(rel) = entry.enclosed_name() else {
                return Err(format!("unsafe zip entry: {}", entry.name()));
            };
            let out_path = staging.join(rel);
            if entry.is_dir() {
                fs::create_dir_all(&out_path)
                    .map_err(|e| format!("mkdir {}: {e}", out_path.display()))?;
            } else {
                if let Some(parent) = out_path.parent() {
                    fs::create_dir_all(parent)
                        .map_err(|e| format!("mkdir {}: {e}", parent.display()))?;
                }
                let mut out_file = fs::File::create(&out_path)
                    .map_err(|e| format!("create {}: {e}", out_path.display()))?;
                io::copy(&mut entry, &mut out_file)
                    .map_err(|e| format!("write {}: {e}", out_path.display()))?;
            }
        }
        cleanup_stale_backups(&dest_parent.join("Tolk"));
        move_tree(&staging, dest_parent)
    })();
    let _ = fs::remove_dir_all(&staging);
    res
}

fn create_shortcuts(app_dir: &Path) {
    let exe = app_dir
        .join("Tolk.exe")
        .to_string_lossy()
        .replace('\'', "''");
    let wd = app_dir.to_string_lossy().replace('\'', "''");
    let ico = app_dir.join("_internal").join("tolk.ico");
    let icon_loc = if ico.exists() {
        ico.to_string_lossy().replace('\'', "''")
    } else {
        exe.clone()
    };
    let ps = format!(
        "$ws = New-Object -ComObject WScript.Shell; \
         $dirs = @([Environment]::GetFolderPath('Desktop'), \
                   (Join-Path ([Environment]::GetFolderPath('Programs')) 'Tolk')); \
         foreach ($dir in $dirs) {{ \
           if (-not (Test-Path $dir)) {{ New-Item -ItemType Directory -Path $dir -Force | Out-Null }}; \
           $sc = $ws.CreateShortcut((Join-Path $dir 'Tolk.lnk')); \
           $sc.TargetPath = '{exe}'; \
           $sc.WorkingDirectory = '{wd}'; \
           $sc.IconLocation = '{icon_loc}'; \
           $sc.Description = 'Tolk Local Neural Keyboard'; \
           $sc.Save(); \
         }}"
    );
    let _ = run_hidden(
        "powershell.exe",
        &["-NoProfile", "-WindowStyle", "Hidden", "-Command", &ps],
    );
}

fn fail(text: &str) -> ! {
    eprintln!("tolk_setup error: {text}");
    if env::var("TOLK_SETUP_DRY").ok().as_deref() != Some("1") {
        msg_err(text);
    }
    std::process::exit(1)
}

// The updater exits asynchronously. Never stop unrelated portable installations.
fn wait_for_exit(dir: &Path) -> bool {
    use std::os::windows::fs::OpenOptionsExt;
    for _ in 0..100 {
        let released = [
            "Tolk.exe",
            "TolkRuntime.exe",
            "_internal/engine/tolk_core.dll",
            "_internal/python311.dll",
            "_internal/VCRUNTIME140.dll",
        ]
        .iter()
        .all(|name| {
            let p = dir.join(name);
            !p.exists()
                || fs::OpenOptions::new()
                    .read(true)
                    .write(true)
                    .share_mode(0)
                    .open(p)
                    .is_ok()
        });
        if released {
            return true;
        }
        std::thread::sleep(std::time::Duration::from_millis(100));
    }
    false
}

fn main() {
    let test_only = env::var("TOLK_SETUP_DRY").ok().as_deref() == Some("1");
    let parent = install_dir();
    if let Err(e) = fs::create_dir_all(&parent) {
        fail(&format!("Не удалось создать папку установки: {e}"));
    }
    if !wait_for_exit(&parent.join("Tolk")) {
        fail("Закройте Tolk через меню в трее и повторите установку.");
    }
    if let Err(e) = extract_embedded_zip(&parent) {
        fail(&format!("Ошибка распаковки Tolk ({e}). Попробуйте Tolk-Windows-x64-Portable.zip."));
    }

    let app_dir = parent.join("Tolk");
    let exe = app_dir.join("Tolk.exe");
    if !exe.is_file()
        || !app_dir.join("TolkRuntime.exe").is_file()
        || !app_dir.join("_internal/engine/tolk_core.dll").is_file()
    {
        fail("Распакованы не все файлы Tolk. Повторите установку.");
    }
    if !test_only {
        create_shortcuts(&app_dir);
        if Command::new(&exe).current_dir(&app_dir).spawn().is_err() {
            fail("Tolk установлен. Запустите Tolk.exe из папки установки.");
        }
    }
}
