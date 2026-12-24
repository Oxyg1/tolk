<p align="center">
  <a href="https://huggingface.co/spaces/Pulse114/tolk">
    <img src="marketing/social-preview-1280x640.png" alt="TOLK — Local RU+EN Neural Keyboard in Rust AVX2 and WebAssembly" width="100%" />
  </a>
</p>

<h1 align="center">TOLK.</h1>

<p align="center">
  <strong>100% local Russian + English neural keyboard for Windows and the browser.</strong><br/>
  Fixes typos, layout, and contextual grammar in <b>0.84 ms</b> on CPU — fully offline, <b>0 bytes sent to network</b>.
</p>

<p align="center">
  <a href="https://github.com/Oxyg1/tolk/releases/latest">
    <img src="https://img.shields.io/badge/Download_Windows-v1.1.1-FF582B?style=for-the-badge&logo=windows11&logoColor=white" alt="Download for Windows" />
  </a>
  <a href="https://huggingface.co/spaces/Pulse114/tolk">
    <img src="https://img.shields.io/badge/Live_Demo-Browser_WASM-007950?style=for-the-badge&logo=webassembly&logoColor=white" alt="Live Browser Demo" />
  </a>
  <a href="SECURITY.md">
    <img src="https://img.shields.io/badge/Privacy-0_Bytes_Sent-171816?style=for-the-badge" alt="0 Bytes Sent" />
  </a>
  <a href="LICENSE">
    <img src="https://img.shields.io/badge/License-AGPLv3-2D312F?style=for-the-badge" alt="GNU AGPLv3 License" />
  </a>
</p>

<p align="center">
  <a href="README.md">🇷🇺 Русский</a> &nbsp;·&nbsp; <b>English</b>
  &nbsp;&nbsp;|&nbsp;&nbsp;
  <a href="#see-it-in-action">Demo</a> ·
  <a href="#features">Features</a> ·
  <a href="#privacy">0 Bytes Sent</a> ·
  <a href="#install">Install</a> ·
  <a href="#benchmarks">Benchmarks</a> ·
  <a href="#architecture">Architecture</a>
</p>

<br/>

> [!TIP]
> **Try it right now with zero install** — all 4 custom INT8 models run inside your browser tab via Rust WebAssembly (`0` external requests):
> **[huggingface.co/spaces/Pulse114/tolk](https://huggingface.co/spaces/Pulse114/tolk)**

---

<a id="see-it-in-action"></a>
## See It in Action

No cloud APIs, no lag, no subscriptions. TOLK runs across every Windows app (Telegram, browsers, email, IDEs, Word) with your **regular keyboard**.

<table>
  <tr>
    <td width="50%" align="center" valign="top">
      <img src="docs/assets/demo-layout.gif" alt="Layout switch without Backspace" width="100%" /><br/>
      <strong>Layout Switch Without Backspace</strong><br/>
      <sub><code>Ghbdtn</code> → <code>Привет</code> on Space. Zero false switches on <code>git push</code>, URLs, or code.</sub>
    </td>
    <td width="50%" align="center" valign="top">
      <img src="docs/assets/demo-typo.gif" alt="Neural typo repair in 0.84 ms on CPU" width="100%" /><br/>
      <strong>Neural Typo Repair (0.84 ms CPU)</strong><br/>
      <sub><code>Спсаибо</code> → <code>Спасибо</code>, merged words, and shifted spaces with physical key geometry.</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center" valign="top">
      <img src="docs/assets/demo-context.gif" alt="Context-aware Russian morphology" width="100%" /><br/>
      <strong>Understands Context, Not Just a Dictionary</strong><br/>
      <sub><code>пять минту</code> → <code>минут</code>, <code>одну минту</code> → <code>минуту</code>. Handles <code>-тся/-ться</code> and <code>всё/все</code>.</sub>
    </td>
    <td width="50%" align="center" valign="top">
      <img src="docs/assets/demo-guard.gif" alt="Enter Guard blocking API keys" width="100%" /><br/>
      <strong>Enter Guard (Local DLP)</strong><br/>
      <sub>Holds <code>Enter</code> when a line contains API keys, passwords, cards, or harsh tone.</sub>
    </td>
  </tr>
</table>

<p align="center">
  <img src="docs/assets/demo-tab.gif" alt="Tab phrase completion" width="70%" /><br/>
  <strong>Tab Phrase Completion</strong><br/>
  <sub>Completes word endings and 2–3 words ahead in Russian and English (<code>доброе → утро</code>, <code>see you tomor → row</code>).</sub>
</p>

<details>
  <summary><b>How the neural network chooses between «минут» and «минуту»</b></summary>
  <br/>
  <p align="center">
    <img src="docs/assets/card-mintu.png" alt="Candidate scoring for МИНТУ: минут vs минуту" width="84%" />
  </p>
  <p align="center">
    <sub>Character-level <b>RuCore v3</b> scores each letter while 6-layer contextual <b>RuPhrase v3</b> weighs attention across the phrase. Inspect all 6 layers and 4 attention heads interactively in the <a href="https://huggingface.co/spaces/Pulse114/tolk#inside">browser lab</a>.</sub>
  </p>
</details>

---

<a id="features"></a>
## Features

<table>
  <tr>
    <td width="50%" valign="top">
      <strong>Neural Typo &amp; Space-Shift Repair</strong><br/>
      Fixes 1–2 edit typos (<code>препятвсия → препятствия</code>), merged words (<code>какдела → как дела</code>), shifted spaces (<code>он не знае тгде → он не знает где</code>), and Russian grammar (<code>-тся/-ться</code>, <code>всё/все</code>, <code>одеть/надеть</code>). One <code>Backspace</code> reverts and teaches your local dictionary.
    </td>
    <td width="50%" valign="top">
      <strong>Open-Source Punto Switcher Replacement</strong><br/>
      <code>100%</code> EN→RU layout recall with <code>0.00%</code> false switches on <code>git commit</code>, <code>docker</code>, URLs, and <code>@mentions</code>. Convert any line or selection via <code>Ctrl+Shift+L</code> or <code>Pause</code>.
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <strong>Enter Guard &amp; App Guard</strong><br/>
      Blocks accidental sends of API keys (<code>sk-</code>, <code>ghp_</code>, <code>AIza</code>), passwords, PINs, and card numbers. Auto-pauses inside password fields (<code>UIA CurrentIsPassword</code>), terminals, and IDEs.
    </td>
    <td width="50%" valign="top">
      <strong>Live Per-Key RGB Prediction</strong><br/>
      Highlights the top-3 predicted next keys on every keystroke (<code>0.3–1.9 ms</code>). Includes a zero-dependency native Windows HID driver for Sonix keyboards (tested on <b>AJAZZ AK980</b>, USB &amp; 2.4G) plus <b>OpenRGB SDK</b> fallback.
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <strong>Works in Every Windows App</strong><br/>
      Uses your regular desktop or laptop keyboard. Also includes an offline <b>Chrome / Edge / Brave</b> MV3 extension (<code>5.05 MB</code>, zero network permissions).
    </td>
    <td width="50%" valign="top">
      <strong>Shareable Stats Card (PNG)</strong><br/>
      Export a local <code>1200×630</code> PNG card from Settings showing typos fixed, layouts saved, secrets held, and verified <code>0 bytes sent</code>.
    </td>
  </tr>
</table>

---

<a id="privacy"></a>
## 100% Local — Verify 0 Bytes Sent in 30 Seconds

<p align="center">
  <img src="docs/assets/card-architecture.png" alt="TOLK 100% local architecture — 0 bytes sent to network" width="88%" />
</p>

> [!IMPORTANT]
> Never trust a keyboard assistant on faith. Block `Tolk.exe` outbound in Windows Firewall with one PowerShell command — **every feature continues working identically with zero errors:**

```powershell
New-NetFirewallRule -DisplayName "Block Tolk Outbound" -Direction Outbound -Program "C:\Tolk\Tolk.exe" -Action Block
```

See [`SECURITY.md`](SECURITY.md) for the full local data perimeter.

---

<a id="install"></a>
## Install (Windows 10/11 x64, AVX2+)

| Option | Download | Best For |
|---|---|---|
| **1-Click Installer** *(Recommended)* | [**`Tolk-Setup-v1.1.1-x64.exe`**](https://github.com/Oxyg1/tolk/releases/latest) | Installs in ~1 s to `%LOCALAPPDATA%\Tolk`, no admin needed |
| **Portable ZIP** | [**`Tolk-Windows-x64-Portable.zip`**](https://github.com/Oxyg1/tolk/releases/latest) | Unzip and run `Tolk.exe` without installing |
| **Chrome / Edge / Brave** | [**`Tolk-Chrome-Extension.zip`**](https://github.com/Oxyg1/tolk/releases/latest) | Offline MV3 extension (`5.05 MB`, see [`browser-extension/README.md`](browser-extension/README.md)) |
| **Tolk Pro v5 Pack** *(Optional)* | [**`Tolk-Pro-Model-v5.zip`**](https://github.com/Oxyg1/tolk/releases/latest) | 24K-BPE model (`16.4 MB`, `0% <UNK>`) — drop `ru_phrase_pro.bin` into Settings folder |

<details>
  <summary><b>WinGet / Scoop &amp; Build from Source (Rust + Python)</b></summary>
  <br/>

  - Manifests: [`packaging/winget/Oxyg1.Tolk.yaml`](packaging/winget/Oxyg1.Tolk.yaml) and [`packaging/scoop/tolk.json`](packaging/scoop/tolk.json).
  - Build native Rust AVX2 core &amp; release bundle:

  ```powershell
  cd native/rust_core
  $env:RUSTFLAGS = "-C target-cpu=x86-64-v3"
  cargo build --release --lib
  cd ../..
  python build_release.py
  ```
</details>

---

<a id="benchmarks"></a>
## Reproducible Benchmarks

Full methodology, negative controls, and known weak spots live in [`QUALITY.md`](QUALITY.md).

| Capability | **TOLK (Rust AVX2)** | Punto Switcher | Windows 11 Autocorrect |
|---|:---:|:---:|:---:|
| 100% offline & open-source | **✓ (0 bytes sent)** | Closed source | OS telemetry |
| Typo repair + right context *(2,000, Pro v5)* | **97.70% recall / 97.99% prec** | — | Basic dictionary |
| Typo repair *(3,000 held-out, Pro v5)* | **96.43% recall / 96.95% prec** | — | Basic dictionary |
| Hard double typos *(1,600 long words, Pro v5)* | **88.56% recall / 93.04% prec** | — | — |
| Merged words *(800: `какдела → как дела`)* | **95.88% recall / 97.46% prec** | — | — |
| Shifted & split spaces *(600: `знае тгде`, `дум аю`)* | **96.0% recall / 0.00% FP** | — | — |
| False edits on clean RU / IT / slang text | **0.00%** | Frequently breaks code | Frequent misfires |
| EN↔RU layout switch (`ghbdtn → привет`) | **100.0% (0% EN FP)** | ✓ | — |
| Contextual `-тся/-ться` and `всё/все` | **`-тся`: 91.5% / `всё`: 72.0% (0 FP)** | — | — |
| Tab phrase prediction + Enter Guard | **✓ (`1.26 ms`, Guard 0% FP)** | — | — |

---

<a id="architecture"></a>
## Architecture (100% Custom-Trained Weights)

Zero cloud dependencies, zero `Node.js` — native **`tolk_core.dll`** (`686 KB`, `x86-64-v3 AVX2`) and browser **`tolk.wasm`** (`208.8 KB` gzipped).

| Model | Role | Architecture | Weight | CPU |
|---|---|---|---:|---:|
| **RuCore v3** | RU char-level typo scoring & next-key | 8-layer SwiGLU + RoPE (`3.55M`) | `3.54 MB` INT8 | `0.3–1.2 ms` |
| **RuPhrase v3** *(Standard)* | RU phrases (2–3 words) + context + native `ё` | 6-layer SwiGLU + RoPE (`15.3M`, 42K) | `15.8 MB` INT8 | `1.2 ms` |
| **RuPhrase Pro v5** *(Opt.)* | RU 24K-BPE transformer (**0% `<UNK>`**, ctx 96) | 8-layer SwiGLU + RoPE (`23.4M`, Q6-QAT) | `17.66 MB` NRP3 | `1.26 ms` |
| **RuGuard** | Local secret & tone guard | 524K hashed 3/4-gram INT8 | `512 KB` | `< 0.1 ms` |
| **EnCore v1** | EN completion & QWERTY autofix | 5-layer SwiGLU + RoPE (`536K`) | `545 KB` | `0.6–0.8 ms` |

> Inspired by [makes-sense/keyboard](https://huggingface.co/spaces/makes-sense/keyboard), completely re-engineered and trained from scratch in Rust for Russian morphology, keyboard physics, mixed EN/RU coding workflows, and local secret protection.

---

<p align="center">
  <a href="https://huggingface.co/spaces/Pulse114/tolk">Live Demo</a> ·
  <a href="https://github.com/Oxyg1/tolk/releases/latest">Windows Releases</a> ·
  <a href="QUALITY.md">Benchmarks</a> ·
  <a href="SECURITY.md">Security</a> ·
  <a href="CONTRIBUTING.md">Contributing</a> ·
  <a href="LICENSE">AGPL-3.0</a> ·
  <a href="COMMERCIAL_LICENSE.md">Commercial License</a>
</p>
