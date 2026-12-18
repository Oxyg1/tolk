# Security & Privacy Policy

Tolk runs a Windows low-level keyboard hook (`WH_KEYBOARD_LL`) solely to deliver local autocomplete, typo fixing, layout switching, and Enter Guard.

## Zero Network Guarantee
- **0 bytes sent to any server**: Tolk never makes outbound HTTP, HTTPS, DNS, or telemetry calls.
- **No cloud API keys**: all 4 neural models (`RuCore v2`, `RuPhrase v2`, `EnCore v1`, `RuGuard`) run locally on CPU via `tolk_core.dll` (Windows) or `tolk.wasm` (browser).
- **Password & Secret Safety**:
  - `AppGuard` automatically pauses in password fields (`UIA CurrentIsPassword`), terminals (`cmd`, `powershell`, `wt`), password managers (`1Password`, `Bitwarden`, `KeePass`), and IDEs.
  - `Enter Guard` blocks accidental sending of PINs, passwords, card numbers, and API keys (`sk-`, `ghp_`, `AIza`).
- **Verifiable Builds**: every release ships with `SHA256SUMS.txt` and full reproducible source (`python build_release.py`).
