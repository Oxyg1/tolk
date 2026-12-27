<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/cover-en-dark.png" />
    <img src="assets/cover-en.png" alt="TOLK corrects typos as you type. Thnaks becomes Thanks." width="100%" />
  </picture>
</p>

<p align="center">
  <a href="https://github.com/Oxyg1/tolk/releases/latest"><b>Get TOLK for Windows</b></a> &nbsp; · &nbsp;
  <a href="https://huggingface.co/spaces/Pulse114/tolk"><b>Demo</b></a> &nbsp; · &nbsp;
  <a href="../README.md">Русский</a>
</p>

**TOLK brings smartphone-style T9 and neural autocorrect to Windows PCs.**  
It is **not another Punto Switcher clone**: the core feature is 100% local neural autocorrect and **Tab** phrase completion. Type at full speed in Telegram, browsers, Word, or email while the local CPU model repairs key misses, transpositions, merged words, and context-dependent grammar in `0.84 ms` — completely offline.

> Smart layout switching (`Ghbdtn → Привет`) is included as a bonus, so you don't need a second utility.

<p align="center">
  <a href="#install">Install</a> ·
  <a href="#features">Features</a> ·
  <a href="#privacy">Pearl</a> ·
  <a href="#benchmarks">Benchmarks</a> ·
  <a href="#architecture">Models</a>
</p>

<a id="see-it-in-action"></a>
## See It in Action

<table>
  <tr>
    <td width="50%" align="center" valign="top">
      <img src="assets/demo-typo.gif" alt="Neural typo correction in 0.84 ms" width="100%" /><br/>
      <strong>Typos fixed in 0.84 ms on CPU</strong><br/>
      <sub><code>Спсаибо</code> → <code>Спасибо</code>, merged words &amp; shifted spaces using keyboard geometry. One <code>Backspace</code> undoes.</sub>
    </td>
    <td width="50%" align="center" valign="top">
      <img src="assets/demo-context.gif" alt="Context-aware morphology and grammar" width="100%" /><br/>
      <strong>Understands context, not a flat dictionary</strong><br/>
      <sub><code>пять минту</code> → <code>минут</code>, <code>одну минту</code> → <code>минуту</code>. Handles Russian cases and grammar.</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center" valign="top">
      <img src="assets/demo-tab.gif" alt="Tab phrase completion" width="100%" /><br/>
      <strong>Tab phrase completion</strong><br/>
      <sub>Predicts word endings and next words in Russian and English (<code>доброе → утро</code>, <code>на самом → деле</code>).</sub>
    </td>
    <td width="50%" align="center" valign="top">
      <img src="assets/demo-guard.gif" alt="Enter Guard secret leak protection" width="100%" /><br/>
      <strong>Enter Guard (local leak shield)</strong><br/>
      <sub>Holds <code>Enter</code> when a line contains an API key, password, PIN, card number, or harsh tone.</sub>
    </td>
  </tr>
</table>

<p align="center">
  <img src="assets/demo-layout.gif" alt="Bonus: layout switching without Backspace" width="66%" /><br/>
  <strong>Bonus: layout switch without Backspace</strong><br/>
  <sub><code>Ghbdtn</code> → <code>Привет</code> on Space while keeping <code>git push</code>, URLs, and code untouched — no separate Punto Switcher needed.</sub>
</p>

<details>
<summary><b>How the model chooses between «минут» and «минуту»</b></summary>

<p align="center">
  <img src="assets/card-mintu-en.png" alt="Two sentences with the same typo and their context-dependent corrections." width="100%" />
</p>

[Explore the model](https://huggingface.co/spaces/Pulse114/tolk#inside) to see how RuCore evaluates letters and RuPhrase uses surrounding words.

</details>

---

<a id="features"></a>
## Features

<table>
  <tr>
    <td width="50%" valign="top">
      <strong>Smartphone T9 for PC: Neural Autocorrect &amp; Context</strong><br/>
      The core feature — fixes 1–2 edit typos (<code>препятвсия → препятствия</code>), merged words (<code>какдела → как дела</code>), shifted spaces (<code>он не знае тгде → он не знает где</code>), context grammar (<code>пять минут / одну минуту</code>, <code>-тся/-ться</code>, <code>всё/все</code>), <b>Tab</b> phrase completion, and Russian <b>Typograph</b> (<code>"" → «»</code>, <code>-- → —</code>). One <code>Backspace</code> reverts.
    </td>
    <td width="50%" valign="top">
      <strong>Bonus: Smart Layout Switching</strong><br/>
      Replaces Punto Switcher without installing a second app: <code>100%</code> EN→RU layout recall with <code>0.00%</code> false switches on <code>git commit</code>, <code>docker</code>, URLs, and <code>@mentions</code>. Convert any line or selection via <code>Ctrl+Shift+L</code> or <code>Pause</code>.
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
      <strong>Windows and Browser Support</strong><br/>
      Uses your regular desktop or laptop keyboard. Also includes an offline <b>Chrome / Edge / Brave</b> MV3 extension (<code>5.05 MB</code>, zero network permissions).
    </td>
    <td width="50%" valign="top">
      <strong>Pearl Stats Card (PNG)</strong><br/>
      Export a local <code>2400×1260</code> Pearl PNG card in light or dark theme showing typos fixed, layouts saved, completions, Enter Guard holds, and estimated time &amp; keystrokes saved.
    </td>
  </tr>
</table>

---

<a id="privacy"></a>
## Local processing and Pearl

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/pearl-dark.png" />
    <img src="assets/pearl-light.png" alt="The TOLK Pearl window with a typing preview, automatic correction, layout switching and Tab suggestions." width="100%" />
  </picture>
</p>

<p align="center">
  <a href="assets/pearl-light.png">Light theme</a> ·
  <a href="assets/pearl-dark.png">Dark theme</a>
</p>

Launch `Tolk.exe`. The Pearl shell uses Rust and WebView2. Without WebView2 the classic settings window remains available. Keep `TolkRuntime.exe` and `_internal` alongside the launcher. Closing the window keeps the keyboard running in the system tray.

Inference stays on the device. Checking for updates contacts GitHub. Automatic checks are disabled by default. See [SECURITY.md](../.github/SECURITY.md).

---

<a id="install"></a>
## Install (Windows 10/11 x64, AVX2+)

| Option | Download | Best For |
|---|---|---|
| **1-Click Installer** *(Recommended)* | [**`Tolk-Setup-v1.3.4-x64.exe`**](https://github.com/Oxyg1/tolk/releases/latest) | Installs to `%LOCALAPPDATA%\Tolk`, no admin needed |
| **Portable ZIP** | [**`Tolk-Windows-x64-Portable.zip`**](https://github.com/Oxyg1/tolk/releases/latest) | Unzip and run `Tolk.exe` without installing |
| **Chrome / Edge / Brave** | [**`Tolk-Chrome-Extension.zip`**](https://github.com/Oxyg1/tolk/releases/latest) | Offline MV3 extension (`5.05 MB`, see [`browser-extension/README.md`](../browser-extension/README.md)) |
| **Tolk Pro v5 Pack** *(Optional)* | [**`Tolk-Pro-Model-v5.zip`**](https://github.com/Oxyg1/tolk/releases/latest) | 24K-BPE model (`16.4 MB`, `0% <UNK>`) — 1-click install right inside the app (`Install Pro`) |

<details>
  <summary><b>WinGet / Scoop &amp; Build from Source (Rust + Python)</b></summary>
  <br/>

  - Manifests: [`packaging/winget/Oxyg1.Tolk.yaml`](../packaging/winget/Oxyg1.Tolk.yaml) and [`packaging/scoop/tolk.json`](../packaging/scoop/tolk.json).
  - Build native Rust AVX2 core &amp; release bundle:

  ```powershell
  cd native/rust_core
  $env:RUSTFLAGS = "-C target-cpu=x86-64-v3"
  cargo build --release --lib
  cd ../..
  python packaging/build_release.py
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
  <a href="../.github/SECURITY.md">Security</a> ·
  <a href="../.github/CONTRIBUTING.md">Contributing</a> ·
  <a href="../LICENSE">AGPL-3.0</a> ·
  <a href="COMMERCIAL_LICENSE.md">Commercial License</a>
</p>
