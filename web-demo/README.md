---
title: "Tolk | Local RU+EN Neural Keyboard"
emoji: "⌨️"
colorFrom: red
colorTo: gray
sdk: static
app_file: index.html
pinned: false
license: mit
---

# Tolk: Local RU + EN Neural Keyboard (WebAssembly Demo)

100% local, zero-server Russian + English AI typing assistant compiled from pure Rust to WebAssembly (`325 KB`) with four original INT8 SwiGLU+RoPE Transformers:

- **RuCore v2** (`1.1 MB`, 6-layer SwiGLU+RoPE char Transformer)
- **RuPhrase v2** (`10.7 MB`, 6-layer SwiGLU+RoPE 24K-word Transformer with native `ё`)
- **RuGuard** (`4 KB`, INT8 toxicity + secret Enter Guard)
- **EnCore v1** (`545 KB`, 5-layer SwiGLU+RoPE English char Transformer)

Everything runs inside your browser tab at ~1–3 ms per keystroke. Zero text leaves your device. Inspired by [makes-sense/keyboard](https://huggingface.co/spaces/makes-sense/keyboard).
