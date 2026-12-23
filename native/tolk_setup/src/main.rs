//! Tolk 1-Click Zero-Admin Windows Installer (native Rust, 0 external deps).
//! Embeds Tolk-Windows-x64.zip, extracts to %LOCALAPPDATA%\Tolk (or TOLK_INSTALL_DIR),
//! creates Start Menu & Desktop shortcuts, and launches Tolk.exe immediately.
#![windows_subsystem = "windows"]

use std::env;
use std::fs;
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
    let _ = run_hidden("powershell.exe", &["-NoProfile", "-WindowStyle", "Hidden", "-Command", &script]);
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

fn extract_zip(zip_path: &Path, dest_parent: &Path) -> bool {
    let z = zip_path.to_string_lossy().to_string();
    let d = dest_parent.to_string_lossy().to_string();
    // Fast built-in Windows 10/11 tar.exe (~0.4s)
    if run_hidden("tar.exe", &["-xf", &z, "-C", &d]) {
        if dest_parent.join("Tolk").join("Tolk.exe").exists() {
            return true;
        }
    }
    // Fallback: PowerShell Expand-Archive
    let ps = format!(
        "Expand-Archive -LiteralPath '{}' -DestinationPath '{}' -Force",
        z.replace('\'', "''"),
        d.replace('\'', "''")
    );
    run_hidden("powershell.exe", &["-NoProfile", "-WindowStyle", "Hidden", "-Command", &ps])
        && dest_parent.join("Tolk").join("Tolk.exe").exists()
}

fn create_shortcuts(app_dir: &Path) {
    let exe = app_dir.join("Tolk.exe").to_string_lossy().replace('\'', "''");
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
    let _ = run_hidden("powershell.exe", &["-NoProfile", "-WindowStyle", "Hidden", "-Command", &ps]);
}

fn main() {
    let test_only = env::var("TOLK_SETUP_DRY").ok().as_deref() == Some("1");
    let parent = install_dir();
    if let Err(e) = fs::create_dir_all(&parent) {
        msg_err(&format!("Не удалось создать папку установки: {e}"));
        return;
    }

    if !test_only {
        let _ = run_hidden("taskkill.exe", &["/F", "/IM", "Tolk.exe"]);
        std::thread::sleep(std::time::Duration::from_millis(250));
    }

    let tmp_zip = env::temp_dir().join(format!("tolk_setup_{}.zip", std::process::id()));
    if let Err(e) = fs::write(&tmp_zip, PAYLOAD_ZIP) {
        msg_err(&format!("Не удалось распаковать архив во временную папку: {e}"));
        return;
    }

    let ok = extract_zip(&tmp_zip, &parent);
    let _ = fs::remove_file(&tmp_zip);
    if !ok {
        msg_err("Ошибка распаковки Tolk. Попробуйте Tolk-Windows-x64-Portable.zip.");
        return;
    }

    let app_dir = parent.join("Tolk");
    let exe = app_dir.join("Tolk.exe");
    if !test_only {
        create_shortcuts(&app_dir);
        let _ = Command::new(&exe).current_dir(&app_dir).spawn();
    }
}
