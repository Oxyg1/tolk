# Tolk Viral Launch Kit (Ready-to-Post Playbook)

All metrics and sizes below are exact, verified measurements from `QUALITY.md` and `release/SHA256SUMS.txt` (updated automatically after Pro v5 final benchmark).

---

## 1. Show HN (Hacker News)

**Title (exact, under 80 chars, no hype adjectives):**
`Show HN: Tolk – 100% local RU+EN neural keyboard in Rust SIMD & WASM (0 bytes sent)`

**URL:**
`https://huggingface.co/spaces/Pulse114/tolk` *(or GitHub repo `https://github.com/Oxyg1/tolk`)*

**First Comment (post immediately after submission):**
> Hi HN! I built **Tolk**, a 100% offline Russian + English neural keyboard for Windows 10/11 and WebAssembly, originally inspired by `makes-sense/keyboard` and rebuilt from scratch in Rust (AVX2 + WASM) for Russian morphology, typos, layout switching, and secret protection.
>
> **Why it exists:**
> Typing fast in Russian + English on desktop is painful: layout switchers like Punto Switcher are closed-source and break CLI commands, while cloud AI typing tools send every keystroke off-device.
>
> **What runs locally on CPU (~1.2 ms median):**
> - **4 custom-trained INT8 models** (`RuCore v3`, `RuPhrase v3` / optional `RuPhrase Pro v5` BPE transformer, `EnCore v1`, `RuGuard`) compiled into a single Rust DLL (`tolk_core.dll`) and browser `tolk.wasm`.
> - **Typo + Space-Shift + Context repair:** handles 1–2 edit typos, merged words (`какдела -> как дела`), shifted spaces (`знае тгде -> знает где`), `-тся/-ться`, `всё/все`, and EN↔RU layout mistakes (`ghbdtn -> привет`) without mangling `git commit` or code.
> - **Enter Guard:** intercepts accidental pasting/sending of API keys (`sk-`, `ghp_`, `AIza`), PINs, or card numbers before `Enter` fires; flashes keyboard red via OpenRGB.
>
> **Verify 0 bytes to network in 30 seconds:**
> Block `Tolk.exe` outbound in Windows Firewall (`New-NetFirewallRule -Direction Outbound -Program "C:\Tolk\Tolk.exe" -Action Block`) — every feature continues working identically.
>
> Live browser demo (zero external CDN requests, self-hosted fonts + Rust WASM): https://huggingface.co/spaces/Pulse114/tolk
> Source & full reproducible benchmarks (`QUALITY.md`): https://github.com/Oxyg1/tolk
>
> Happy to dive into INT8 QAT, AVX2 matrix kernels, abstention gates, or Russian BPE tokenization in the comments!

---

## 2. Habr (RU Engineering Deep-Dive)

**Заголовок:**
`Как я собрал локальный нейро-Т9 для Windows и браузера на Rust (4 INT8-модели, 1.2 мс, 0 байт в сеть)`

**Структура статьи (готовый костяк для публикации во вторник–четверг в 10:00 МСК):**
1. **Боль и постановка задачи:** почему закрытый Punto ломает `git`, облачные ИИ-клавиатуры сливают переписки, а русский язык с падежами, «ё», `-тся/-ться`, раскладкой `ghbdtn` и сленгом на порядок сложнее английского.
2. **Архитектура движка:** 4 собственные INT8-нейросети в одном Rust-бинарнике (`tolk_core.dll` с AVX2 SIMD и `tolk.wasm` в браузере):
   - Посимвольный `RuCore v3` (SwiGLU + RoPE)
   - Фразовый `RuPhrase v3` и отдельный BPE-пакет `RuPhrase Pro` (0% `<UNK>`)
   - Фильтр `RuGuard` + детектор секретов `Enter Guard`
   - Компактный `EnCore v1`
3. **Математика качества без ложных срабатываний:** почему 99% точности упирается не в «ещё слои», а в `abstention.rs` (гейты воздержания), правый контекст (`right_ctx.rs`), сдвиг пробелов (`space_fix.rs`) и чистку словаря от скрытых опечаток.
4. **Квантование и скорость:** как уместить инференс в `~1.2 мс` на обычном CPU (INT8 per-row + QAT + SIMD), и как проверить честные «0 байт в сеть» за 30 секунд через `New-NetFirewallRule`.
5. **Живое демо прямо в браузере (WASM) + открытый код + честная таблица `QUALITY.md`** (включая слабые места, а не только рекорды).
6. **Призыв к комьюнити:** PR под OpenRGB-раскладки, macOS/Linux-бэкенд и браузерное расширение.

---

## 3. Reddit (Tailored Posts — Zero Copy-Paste Spam!)

### A. `r/rust` (Engineering & SIMD/WASM Focus)
- **Title:** `I built a 100% offline RU+EN neural keyboard in Rust (AVX2 + WASM, 4 INT8 SwiGLU/RoPE models, ~1.2 ms CPU)`
- **Body:** Focus on the Rust architecture: zero-dependency `tolk_core` crate compiling to both `cdylib` (`x86-64-v3` AVX2) and `wasm32-unknown-unknown`, quantized matrix-vector kernels, BPE + char-level neural candidate scoring, abstention gates (`abstention.rs`), and reproducible benchmark suite (`QUALITY.md`). Include the 30-second Windows Firewall verification command and link to `https://github.com/Oxyg1/tolk` + browser WASM demo.

### B. `r/LocalLLaMA` (Small Specialist Models & INT8 QAT Focus)
- **Title:** `Tiny specialist models beat cloud LLMs for typing: 4 custom INT8 models on CPU (~1.2 ms, 0 bytes sent, browser WASM demo)`
- **Body:** Share training lessons from `RuCore v3` + `RuPhrase Pro` (24K BPE, 8-layer SwiGLU/RoPE, EMA + bit-exact INT8 QAT): why abstention gates and clean lexicon hygiene gained more real-world recall than blindly scaling parameters, plus exact held-out benchmark deltas and interactive browser demo.

### C. `r/MechanicalKeyboards` (OpenRGB + Hardware Visuals — Attach `tolk-launch-16x9.mp4`!)
- **Title:** `Made my RGB mechanical keyboard highlight the top-3 neural-predicted next keys in real time (and flash red if I try to send an API key)`
- **Body:** Short, visual-first post with the studio video / photo. Explain how Tolk connects to OpenRGB SDK locally (~1.2 ms on CPU, 0 bytes to network): orange lights up the 3 highest-probability next keys, green lights up `Tab` when a phrase completion is ready, and red pulses `Enter` when Enter Guard catches a secret or password.

### D. `r/selfhosted` & `r/privacy` (Zero-Network DLP Focus)
- **Title:** `Tolk: open-source offline neural keyboard & Enter Guard (blocks accidental API-key/password sends) — verify 0 network bytes with 1 Firewall rule`
- **Body:** Lead with the 30-second `New-NetFirewallRule` outbound block proof, `AppGuard` pausing in password managers/terminals, and local-only `SHA256SUMS.txt` builds.

### E. `r/Windows11` (Practical Punto Switcher Replacement)
- **Title:** `Built an open-source, offline replacement for Punto Switcher + PC T9 on Windows 11 (fixes typos, layout, shifted spaces, won't break git)`
- **Body:** Practical user-focused post with `tolk-readme-demo.gif` showing `ghbdtn -> привет`, `знае тгде -> знает где`, `git commit` untouched, and Portable `.zip` / WinGet / Scoop installation.

---

## 4. X / Twitter Thread (Post Video Native — Put Link ONLY in Reply #2!)

- **Tweet 1 (Attach `tolk-launch-16x9.mp4` — NO external URL so reach isn't throttled!):**
  > I trained 4 tiny INT8 neural networks from scratch and compiled them into Rust SIMD + WebAssembly to build a 100% offline keyboard assistant.
  >
  > - Fixes complex typos & layout mistakes in ~1.2 ms on CPU
  > - Blocks accidental API key / password sends on Enter
  > - Highlights predicted keys via OpenRGB
  > - Literally 0 bytes sent to the network
  >
  > Thread on how it works (and live browser demo below):
- **Tweet 2 (Reply with links):**
  > Try the live Rust WebAssembly engine right in your browser (self-hosted fonts, 0 external requests):
  > https://huggingface.co/spaces/Pulse114/tolk
  >
  > Open-source repo & Windows release:
  > https://github.com/Oxyg1/tolk
- **Tweet 3 (30s Firewall Proof):**
  > Never trust a keyboard utility on faith. Run this one PowerShell command to block `Tolk.exe` outbound in Windows Firewall:
  > `New-NetFirewallRule -DisplayName "Block Tolk" -Direction Outbound -Program "C:\Tolk\Tolk.exe" -Action Block`
  > Every single feature keeps working without a single error.

---

## 5. Short-Form Video Queue (`marketing/videos/`)

| File | Format | Hook (Frame 0) | Best Channels |
|---|---|---|---|
| `tolk-launch-16x9.mp4` | 1920×1080 · 60fps · 30s | Real hardware shot + 6-scene product film | X, YouTube, Product Hunt, Habr embed |
| `short-01-api-leak-9x16.mp4` | 1080×1920 · 60fps · 15s | `ЧУТЬ НЕ СЛИЛ API-КЛЮЧ В РАБОЧИЙ ЧАТ` | TikTok, Reels, YouTube Shorts, VK Clips |
| `short-02-punto-killer-9x16.mp4` | 1080×1920 · 60fps · 15s | `УБИЙЦА PUNTO SWITCHER НА НЕЙРОСЕТЯХ` | TikTok, Reels, YouTube Shorts, Telegram |
| `short-03-double-typos-9x16.mp4` | 1080×1920 · 60fps · 15s | `НЕЙРО-Т9 ДЛЯ ПК ЗА 1.2 МС` | TikTok, Reels, YouTube Shorts, Pikabu |
| `tolk-readme-demo.mp4` / `.gif` | 1280×720 / 860px | 4-row instant proof loop | GitHub README, Reddit, Telegram |

---

## 6. RU Communities & Developer Newsletters

- **Telegram IT / AI channels:** pitch `short-01-api-leak-9x16.mp4` + Firewall proof + direct browser WASM link (`hf.co/spaces/Pulse114/tolk`).
- **Pikabu (`Лига программистов`) / DTF / VC.ru:** story angle «Сделал бесплатный оффлайн-аналог Punto Switcher с локальным ИИ, который не сливает пароли и не ломает код».
- **Global Dev Newsletters (submit 24h after Show HN):**
  - **Console.dev** (`console.dev/submit`) — emphasize Rust SIMD + WASM + 0-byte network proof + open benchmarks.
  - **Changelog News / This Week in Rust** (`this-week-in-rust.org`) — submit under *Project/Tooling Updates* & *Crate of the Week* candidate.
  - **Awesome Lists PRs:** `awesome-rust` (Applications / Utilities), `awesome-selfhosted` (or `awesome-privacy`), `awesome-wasm`.
- **Code Signing (eliminate Windows SmartScreen warning):** apply to **SignPath Foundation** (`signpath.org` — free OV code signing for open-source projects with public GitHub Actions reproducible builds!).
