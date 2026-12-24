<p align="center">
  <img src="marketing/social-preview-1280x640.png" alt="Tolk: Local RU+EN Neural Keyboard in Rust AVX2 and WebAssembly" width="100%" />
</p>

<p align="center">
  <b>English</b> · <a href="README.ru.md">🇷🇺 Русская версия</a> ·
  <a href="https://huggingface.co/spaces/Pulse114/tolk">Live Browser Demo (WASM)</a> ·
  <a href="https://github.com/Oxyg1/tolk/releases/latest">Download Windows</a> ·
  <a href="QUALITY.md">Benchmarks (QUALITY.md)</a>
</p>

# Tolk

**100% local Russian + English neural keyboard for Windows 10/11 and the browser (WebAssembly).**
Zero cloud APIs, zero telemetry, zero Node.js — 4 custom-trained INT8 neural networks running directly on CPU via native **Rust AVX2** (`tolk_core.dll`) and **WebAssembly** (`tolk.wasm`).

> Inspired by [makes-sense/keyboard](https://huggingface.co/spaces/makes-sense/keyboard), completely re-engineered and trained from scratch in Rust for Russian morphology, keyboard physics, mixed EN/RU coding workflows, and local secret protection.

---

## See It in Action

<table>
  <tr>
    <td width="50%" align="center">
      <img src="docs/assets/demo-layout.gif" alt="EN to RU layout switch without Backspace" width="100%" /><br/>
      <b>Layout Switch Without Backspace</b><br/>
      <sub><code>Ghbdtn</code> → <code>Привет</code> on Space</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/assets/demo-typo.gif" alt="Neural typo repair in 0.84 ms on CPU" width="100%" /><br/>
      <b>Neural Typo Repair (0.84 ms CPU)</b><br/>
      <sub><code>Спсаибо</code> → <code>Спасибо</code> on the fly</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="docs/assets/demo-context.gif" alt="Context-aware Russian morphology" width="100%" /><br/>
      <b>Context-Aware Grammar</b><br/>
      <sub><code>пять минту</code> → <code>минут</code> · <code>одну минту</code> → <code>минуту</code></sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/assets/demo-guard.gif" alt="Enter Guard blocking API key leaks" width="100%" /><br/>
      <b>Enter Guard (Local DLP)</b><br/>
      <sub>Holds API keys, passwords, and harsh tone before Enter</sub>
    </td>
  </tr>
</table>

<p align="center">
  <img src="docs/assets/demo-tab.gif" alt="Tab phrase completion" width="72%" />
</p>

> **Try it in your browser right now (0 external requests, self-hosted fonts + Rust WASM):** [huggingface.co/spaces/Pulse114/tolk](https://huggingface.co/spaces/Pulse114/tolk)

---

## Why Developers & Fast Typists Use Tolk

- **Neural Typo & Space-Shift Repair (`~1.2 ms` CPU):** fixes 1–2 edit typos (`препятвсия -> препятствия`), merged words (`какдела -> как дела`), shifted spaces (`он не знае тгде -> он не знает где`), and contextual Russian grammar (`-тся/-ться`, `всё/все`, `одеть/надеть`). One `Backspace` reverts any fix and teaches your local dictionary.
- **Open-Source Punto Switcher Replacement (`0.00%` EN false switches):** converts `ghbdtn rfr ltkf -> привет как дела` on the fly without breaking `git commit`, `docker`, URLs, or `@mentions`. Convert any full line or selection via `Ctrl+Shift+L` or `Pause`.
- **Tab Phrase Completion:** predicts word endings and 2–3 words ahead (`доброе -> утро`, `на самом -> деле`, `see you tomor -> row`).
- **Enter Guard & App Guard (Local DLP):** blocks accidental `Enter` when your input contains API keys (`sk-`, `ghp_`, `AIza`), PINs, passwords, or card numbers, and auto-pauses in password fields (`UIA CurrentIsPassword`), terminals, and IDEs.
- **Live Per-Key RGB Prediction (Native HID + OpenRGB):** highlights the top-3 predicted next keys in real time on every keystroke (`~0.3–1.9 ms` background prediction, zero pause wait). Includes a zero-dependency **native Windows HID driver for proprietary Sonix keyboards** (tested on **AJAZZ AK980** — USB real-time RAM `~25–30 ms` and 2.4G Wireless `~165 ms`, auto-restores stock lighting on exit, no OpenRGB required) plus automatic **OpenRGB SDK** fallback.
- **Built-In Shareable Stats Card:** export a local `1200×630` PNG snapshot of your typos fixed, layouts saved, and secrets held directly from Settings (`Карточка PNG`).

---

## Verify 0 Bytes Sent to Network in 30 Seconds

<p align="center">
  <img src="docs/assets/card-architecture.png" alt="Tolk 100% local architecture — 0 bytes sent to network" width="88%" />
</p>

Any keyboard tool deserves zero blind trust. Block `Tolk.exe` outbound in Windows Firewall with one PowerShell command:

```powershell
New-NetFirewallRule -DisplayName "Block Tolk Outbound" -Direction Outbound -Program "C:\Tolk\Tolk.exe" -Action Block
```

Every feature (neural autofix, layout switching, Tab phrases, Enter Guard, OpenRGB) continues working identically with zero errors. See [`SECURITY.md`](SECURITY.md) for the full local data perimeter.

---

## Install on Windows 10/11 (x64, AVX2+)

### Option 1: 1-Click Windows Installer (Recommended — No Admin Required)
Open [GitHub Releases](https://github.com/Oxyg1/tolk/releases/latest), download **`Tolk-Setup-v1.1.0-x64.exe`**, and double-click it. It installs to `%LOCALAPPDATA%\Tolk` in ~1 second, creates Start Menu & Desktop shortcuts, and launches Tolk immediately.
Prefer no install? Grab `Tolk-Windows-x64-Portable.zip` and run `Tolk\Tolk.exe`.
Optional **Tolk Pro v5** pack (`Tolk-Pro-Model-v5.zip`, `16.4 MB`): drop `ru_phrase_pro.bin` into Tolk's Settings folder (`Папка настроек`) or next to `Tolk.exe` and enable **Модель Pro**.

### Option 2: WinGet / Scoop Manifests
Ready-to-submit manifests live in [`packaging/winget/Oxyg1.Tolk.yaml`](packaging/winget/Oxyg1.Tolk.yaml) and [`packaging/scoop/tolk.json`](packaging/scoop/tolk.json).

### Option 3: Build from Source
```powershell
cd native/rust_core
$env:RUSTFLAGS = "-C target-cpu=x86-64-v3"
cargo build --release --lib
cd ../..
python build_release.py
```

---

## Reproducible Benchmarks (Held-Out Tests)

Full methodology, negative controls, and known weak spots live in [`QUALITY.md`](QUALITY.md).

| Capability | **Tolk (Rust AVX2)** | Punto Switcher | Windows 11 Autocorrect |
|---|---|---|---|
| 100% offline & open-source | **Yes (0 bytes to network)** | Closed source | OS telemetry |
| Typo repair (2,000 held-out + right context, Pro v5) | **97.70% recall / 97.99% prec** (`0` regressions) | No | Basic dictionary |
| Typo repair (3,000 held-out typos, Pro v5) | **96.43% recall / 96.95% prec** | No | Basic dictionary |
| Hard double typos (1,600 long words, Pro v5) | **88.56% recall / 93.04% prec** | No | No |
| Merged words (`какдела -> как дела`, 800) | **95.88% recall / 97.46% prec** | No | No |
| Shifted & split spaces (`знае тгде`, `дум аю`, 600) | **96.0% recall / 0.00% FP** (`0/2,052`) | No | No |
| False edits on clean RU / IT / slang text | **0.00%** | Frequently breaks code | Frequent misfires |
| EN↔RU layout switch (`ghbdtn -> привет`) | **100.0% (`250/250`, 0% EN FP)** | Yes | No |
| Contextual `-тся/-ться` and `всё/все` | **`-тся`: 91.5% / 100% · `всё`: 72.0% / 0 FP** | No | No |
| Tab phrase prediction + Enter Guard | **Yes (`KSR 12.62%`, `p50 1.26 ms`, Guard 0% FP)** | No | No |

---

## Model Architecture (100% Custom-Trained Weights)

| Model | Role | Architecture | Weight File | CPU Latency |
|---|---|---|---|---|
| **RuCore v3** | RU char-level typo scoring & next-key | 8-layer SwiGLU + RoPE (`3.55M`) | `3.54 MB` INT8 | `0.3–1.2 ms` |
| **RuPhrase v3** *(Standard)* | RU phrases (2–3 words) + `rank.rs` + `vsyo.rs` | 6-layer SwiGLU + RoPE (`15.3M`, 42K vocab) | `15.8 MB` INT8 | `1.2 ms` |
| **RuPhrase Pro v5** *(Optional pack)* | RU 24K-BPE transformer (**0% `<UNK>`**, ctx 96) | 8-layer SwiGLU + RoPE (`23.4M`, EMA + Q6-QAT) | **`17.66 MB` NRP3 (−24%)** | `1.26 ms` |
| **RuGuard** | RU rudeness & secret guard | 524K-dim hashed 3/4-gram INT8 | `512 KB` | `< 0.1 ms` |
| **EnCore v1** | EN completion & QWERTY autofix | 5-layer SwiGLU + RoPE (`536K`) | `545 KB` | `0.6–0.8 ms` |

Native Rust engine: `tolk_core.dll` (`686 KB`, x86-64-v3 AVX2) and `tolk.wasm` (`657.6 KB` raw / **`208.8 KB` gzipped**).
Cross-platform offline **Chrome / Edge / Brave MV3 Extension** (`5.05 MB`, zero network permissions): see [`browser-extension/README.md`](browser-extension/README.md).

---

## Contributing & License

- Contributions welcome! See [`CONTRIBUTING.md`](CONTRIBUTING.md) and [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md).
- Security & local perimeter: [`SECURITY.md`](SECURITY.md).
- License: [`LICENSE`](LICENSE) (MIT).
