# Security & Privacy Policy

Tolk uses a Windows low-level keyboard hook (`WH_KEYBOARD_LL`) solely to deliver local neural autocomplete, typo fixing, EN/RU layout switching, and Enter Guard secret protection.

## Zero Network Guarantee (Verify in 30 Seconds)

Any keyboard utility deserves skepticism. Tolk makes **0 outbound HTTP, HTTPS, DNS, WebSocket, or telemetry requests** from both the Windows app and the WebAssembly demo.

Verify this yourself on Windows by blocking `Tolk.exe` in Windows Firewall:

```powershell
New-NetFirewallRule -DisplayName "Block Tolk Outbound" -Direction Outbound -Program "C:\Tolk\Tolk.exe" -Action Block
```

Tolk continues operating at 100% capability (autofix, layout switch, Tab phrase completion, Enter Guard, OpenRGB) with zero errors.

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
