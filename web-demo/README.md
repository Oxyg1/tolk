---
title: "Tolk | Local RU+EN Neural Keyboard"
emoji: "⌨️"
colorFrom: red
colorTo: gray
sdk: static
app_file: index.html
pinned: false
license: agpl-3.0
---

# Tolk: Local RU + EN Neural Keyboard (WebAssembly Lab)

100% local, zero-server Russian + English AI typing assistant compiled from pure Rust to WebAssembly with three INT8 Transformers, a tone classifier, a candidate ranker and a contextual ё model.

- **RuCore v3** (`3.54 MB`, 8-layer SwiGLU+RoPE char Transformer, `3.55M` params, `val_bpc = 1.747`)
- **RuPhrase v3** (`15.8 MB`, 6-layer SwiGLU+RoPE `42K`-word Transformer with native `ё`, `15.3M` params)
- **EnCore v1** (`545 KB`, 5-layer SwiGLU+RoPE English char Transformer)
- **RuGuard** (`512 KiB`, INT8 tone classifier with separate secret detection rules)

## Inside this interactive Space
- **Live Neural X-Ray**: real token IDs, Shannon entropy `H` (bits), next-character softmax bars, next-word KV-cache probabilities, candidate competition score table (`Phys` + `Core` + `Phrase`), and live `RuGuard` meter.
- **Dual-mode 65% RGB Keyboard**: Top-3 + Tab/Guard mode OR full 33-key live Softmax Heatmap (mirroring Windows OpenRGB SDK).
- **Interactive Architecture & JCUKEN Physics Matrix**: click any of 6 Rust pipeline stages and hover any key to inspect real Euclidean neighbor distances (`r <= 1.38`).
- **6 Live Context Duels**: execute 12 tricky Russian/bilingual pairs (`всё/все`, `-тся/-ться`, `одеть/надеть`, `кампания/компания`, `ghbdtn`/`пшерги`, Enter Guard) live in WebAssembly.

Zero text leaves your device. Inspired by [makes-sense/keyboard](https://huggingface.co/spaces/makes-sense/keyboard).
