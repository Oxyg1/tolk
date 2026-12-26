# Tolk v1.0.0 — Local RU + EN Neural Keyboard

First public release of **Tolk** — a 100% offline Russian + English AI typing assistant powered by 4 original INT8 SwiGLU+RoPE Transformers compiled to portable Rust AVX2 (`380 KB`) and WebAssembly (`325 KB`).

## Highlights
- **0.3 ms typo autofix** (`90.1%` recall / `92.9%` precision across 1,000 real-sentence typos; `0.00%` false fixes on slang, IT terms, and profanity).
- **Neural EN ↔ RU layout switcher**: `ghbdtn → привет` (`99.6%` recall, `0.00%` English FP) + `Ctrl+Shift+L` / `Pause` full-line conversion preserving URLs and `@mentions`.
- **Dual-scale Tab autocomplete**: mid-word completions and 2–3 word Russian phrases (`доброе → утро`, `на самом → деле`) + original English `EnCore v1` (`see you tomor → row`).
- **Smart `ё`-fikator & Russian grammar**: 3,641 unambiguous `ё` forms + neural `всё`/`все` context, `одеть/надеть`, `компания/кампания`, hyphens (`что-то`, `по-моему`, `всё-таки`).
- **Enter Guard & OpenRGB SDK**: catches PINs, cards, passwords, API keys, and toxic lines before sending; lights top-3 predicted keys on OpenRGB keyboards.
- **Portable Windows build**: `x86-64-v3` (AVX2) DLL works across Intel & AMD Windows 10/11 PCs with zero Python or Node.js dependencies.

## Downloads
- `Tolk-Windows-x64.zip` — unzip and launch `Tolk/Tolk.exe`.
- Verify checksums against `SHA256SUMS.txt`.
