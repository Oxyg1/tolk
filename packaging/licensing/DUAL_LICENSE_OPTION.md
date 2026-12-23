# Dual-Licensing & Commercial Protection Decision Pack (Morning Sign-Off)

> **Important:** The repository's current `LICENSE` file (`MIT`) was **intentionally left unchanged** overnight because changing an open-source license is a legal decision that requires the owner's explicit confirmation.

## Why Consider Dual Licensing Before a Viral Launch

Right now, `LICENSE` is pure **MIT**, which allows any corporation to legally embed `tolk_core.dll`, `tolk.wasm`, and your trained INT8/Q-compressed neural weights into closed-source commercial SaaS or enterprise software without paying a cent or sharing improvements.

If you plan to pursue **B2B Enterprise DLP** (`Tolk Enterprise`) or **WASM/Rust SDK OEM licensing**, the proven open-source pattern is **Dual Licensing (Open-Core)**:

| Component | Community / Open-Source License | Commercial / OEM License |
|---|---|---|
| Rust Core Engine (`native/rust_core/`, `tolk.wasm`) | **GNU AGPLv3** (100% free & auditable for personal use and open-source apps; SaaS/web embedding must open-source or buy a license) | Commercial SDK / OEM license (no AGPL copyleft, priority support, SLA) |
| Trained Neural Weights (`engine/*.bin`, `ru_phrase_pro.bin`) | **CC BY-NC-SA 4.0** (free for personal, research & non-commercial use) | Commercial runtime & fine-tuning rights included with OEM/Enterprise seat |
| Desktop UI Glue (`app.py`, `settings_ui.py`, `packaging/`) | **Apache-2.0** or **AGPLv3** | Included |

## How to Activate in 2 Minutes (If You Approve)

1. Replace root `LICENSE` with GNU AGPLv3 (`LICENSE-AGPL-3.0.txt`) and add `LICENSE-MODELS.txt` (CC BY-NC-SA 4.0 for `*.bin` weights).
2. Add a short `COMMERCIAL_LICENSE.md` with your contact email (`enterprise@...` or Telegram `@...`) stating:
   - Personal & open-source use remains 100% free forever.
   - Commercial closed-source embedding (`tolk.wasm` SDK, B2B `.msi` deployment, custom Enter Guard DLP rules) is licensed per-org / OEM.
3. Add a single line in `README.md` under `## License`:
   `Dual-licensed under AGPLv3 (free for personal & open-source use) and Commercial OEM/Enterprise License.`

## Keep MIT If Instead...

You want maximum frictionless GitHub adoption, corporate PRs, and aim primarily for **reputation / acqui-hire / grants** or **paid macOS B2C Pro app** built on top of an MIT core.
