# Tolk Chrome / Edge / Brave Extension (Manifest V3, 100% Offline)

Run Tolk's Rust WebAssembly neural keyboard directly inside standard `<textarea>` and text `<input>` fields on **Windows, macOS, and Linux** with **zero network permissions**.

## Privacy & Permissions
- `permissions`: `["storage"]` only (to save your local on/off toggles).
- **0 bytes sent to any server** — `tolk.wasm` and INT8 model weights are bundled inside the extension package (`5.05 MB` zipped).
- Automatically skips `<input type="password">` fields.

## Install Unpacked (30 Seconds)
1. Download and extract `Tolk-Chrome-Extension.zip` (or build locally via `python browser-extension/build_extension.py`).
2. Open `chrome://extensions` (or `edge://extensions`).
3. Enable **Developer mode**, click **Load unpacked**, and select the `Tolk-Chrome-Extension` folder.

## Features Included
- **EN ↔ RU layout repair** on Space (`ghbdtn` -> `привет`)
- **Neural typo fixer** on Space (`првиет` -> `привет`), with instant 1-key `Backspace` undo
- **Enter Guard** holding accidental `Enter` on API keys (`sk-proj-...`, `sk-ant-...`, `ghp_...`, `hf_...`, `AKIA...`), PINs, passwords, and card numbers (press `Enter` twice to confirm)
