# Security & Privacy Policy

Tolk uses a Windows low-level keyboard hook (`WH_KEYBOARD_LL`) solely to deliver local neural autocomplete, typo fixing, EN/RU layout switching, and Enter Guard secret protection.

## Windows app and network boundaries

Tolk.exe hosts the Pearl UI in a local WebView2 window. TolkRuntime.exe runs the existing keyboard, tray and device integration with the local Rust model. They communicate using inherited process pipes. Pearl has no listening web server. The UI bundles fonts and images and disables network connections in its page policy.

Text inference runs offline. Optional release checks and downloads contact GitHub (and Hugging Face mirror for the optional Pro v5 model download, verified against a pinned SHA-256) from the runtime. Automatic checks are off by default. OpenRGB can connect to its local SDK endpoint. WebView2 is a Microsoft system component with its own servicing behavior. A firewall rule for Tolk.exe alone does not cover the background process or WebView2.

## Local Data Perimeter

- **All neural weights run locally on CPU** via `tolk_core.dll` (AVX2 Rust) or `tolk.wasm` (browser).
- **No cloud API keys, no account, no analytics**.
- **Personal dictionary & local memory** (`personal_memory.json`) stay strictly in `%APPDATA%\Tolk` (or your portable folder), can be disabled in Settings, and wiped with one click.
- **No keylogging & RAM-only event log by default**: Tolk keeps only a short rolling context window in RAM (cleared on `Enter`, window switch, click, or idle) and never writes raw keystrokes to disk. As of `v1.2.3`, writing `debug.log` to disk is **disabled by default** (`debug_log_to_disk: false`): the UI event log lives strictly in a 50-entry RAM buffer and disappears on exit, and any leftover `debug.log` is safely removed on startup. Disk logging is opt-in only for troubleshooting.

## Password & Secret Protection

- **`AppGuard`** automatically pauses Tolk in Windows UIA password fields (`CurrentIsPassword`), terminals (`cmd`, `powershell`, `wt`, `mintty`), password managers (`1Password`, `Bitwarden`, `KeePass`), and configured IDEs.
- **`Enter Guard`** intercepts `Enter` locally when the current buffer matches PINs, passwords, card numbers, or API keys (`sk-`, `ghp_`, `AIza`, etc.) and requires a double-Enter confirmation within the hold window.

## Reproducible Builds & Reporting Vulnerabilities

Every official release ships with `SHA256SUMS.txt` and full source code (`python build_release.py`).
If you discover a security or privacy issue, please report it privately via **GitHub Security Advisories** (`Security -> Advisories -> Report a vulnerability`) rather than opening a public issue.
