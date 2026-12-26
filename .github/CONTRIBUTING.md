# Contributing to Tolk

Thank you for helping build a 100% local, zero-telemetry Russian + English neural keyboard!

## Core Engineering Standards

1. **Zero network calls**: No HTTP/HTTPS/DNS/telemetry code in the runtime (`native/rust_core/`, `app.py`, `ru_engine_native.py`, `web-demo/`). Every feature must continue working with `Tolk.exe` blocked in Windows Firewall.
2. **Measurable quality**: Every engine or model change must pass the reproducible Rust + Python test suite without degrading clean-text false positives (`0.00%` FP target) or median latency.
3. **Human-reviewed PRs**: AI-assisted coding is fine, but unsolicited, unverified bulk-generated PRs that break tests or ignore architecture conventions will be closed. Please test locally and include benchmark output in your PR description.

## Running Tests Locally

```powershell
# 1. Rust core unit tests
cd native/rust_core
cargo test --release --lib

# 2. Abstention & safety regression tests
cd ../..
python -m unittest pro.test_abstentions

# 3. Full typo, space-shift, layout & grammar benchmarks
python pro/bench_pro_vs_std.py
python train/bench_space_shift.py

# 4. WebAssembly smoke & quality check
node train/test_wasm_quality.mjs
```

## Good First Issues

- **New OpenRGB keyboard layouts**: Add key-coordinate maps in `rgb_engine.py` / `rgb_keyboard_ui.py` for 65%, 75%, TKL, and ISO layouts.
- **Additional `AppGuard` profiles**: Submit process/window-title heuristics for password managers, SSH clients, and game anti-cheat compatibility.
- **Domain lexicon expansions**: Add missing modern Russian technical/everyday words (with zero typos) in `train/expand_valid_modern.py`.
- **macOS / Linux input backends**: Abstract `win_input.py` behind a clean platform trait so the existing Rust `tolk_core` library can run natively on macOS (`CGEventTap`) and Linux (`evdev`/Wayland).
- **Browser extension wrapper**: Package the existing `tolk.wasm` module into a MV3 Chrome/Firefox content script with 0 host permissions.

## Pull Request Checklist

- [ ] `cargo test --release --lib` passes
- [ ] `python -m unittest pro.test_abstentions` passes
- [ ] No new network calls or external CDN assets added
- [ ] Benchmark delta reported in PR body (for engine/model PRs)
