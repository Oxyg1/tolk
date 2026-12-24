<p align="center">
  <img src="marketing/social-preview-1280x640.png" alt="Tolk: локальная русско-английская нейро-клавиатура на Rust AVX2 и WebAssembly" width="100%" />
</p>

<p align="center">
  <a href="README.md">English</a> · <b>🇷🇺 Русская версия</b> ·
  <a href="https://huggingface.co/spaces/Pulse114/tolk">Живое демо в браузере (WASM)</a> ·
  <a href="https://github.com/Oxyg1/tolk/releases/latest">Скачать для Windows</a> ·
  <a href="QUALITY.md">Бенчмарки (QUALITY.md)</a>
</p>

# Tolk

**100% локальная русско-английская нейро-клавиатура для Windows 10/11 и браузера (WebAssembly).**
Ноль облачных запросов, ноль телеметрии, ноль `Node.js` — 4 собственные INT8-нейросети, скомпилированные в нативный **Rust AVX2** (`tolk_core.dll`) и **WebAssembly** (`tolk.wasm`).

> Вдохновлено проектом [makes-sense/keyboard](https://huggingface.co/spaces/makes-sense/keyboard), полностью переосмыслено и обучено с нуля под сложную морфологию, раскладки и живой сленг русского языка (+ собственный компактный английский трансформер).

---

## Как это работает на деле

<table>
  <tr>
    <td width="50%" align="center">
      <img src="docs/assets/demo-layout.gif" alt="Раскладка без Backspace" width="100%" /><br/>
      <b>Раскладка без Backspace</b><br/>
      <sub><code>Ghbdtn</code> → <code>Привет</code> одним нажатием пробела</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/assets/demo-typo.gif" alt="Опечатки за 0,84 мс" width="100%" /><br/>
      <b>Опечатки за 0,84 мс на CPU</b><br/>
      <sub><code>Спсаибо</code> → <code>Спасибо</code> прямо при наборе</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="docs/assets/demo-context.gif" alt="Понимание контекста фразы" width="100%" /><br/>
      <b>Контекст и грамматика</b><br/>
      <sub><code>пять минту</code> → <code>минут</code> · <code>одну минту</code> → <code>минуту</code></sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/assets/demo-guard.gif" alt="Enter Guard блокирует утечку API-ключа" width="100%" /><br/>
      <b>Enter Guard (локальная защита)</b><br/>
      <sub>Ловит API-ключи, пароли и резкий тон до нажатия Enter</sub>
    </td>
  </tr>
</table>

<p align="center">
  <img src="docs/assets/demo-tab.gif" alt="Дополнение фраз по Tab" width="72%" />
</p>

> **Попробовать прямо сейчас в браузере (0 внешних запросов, локальные шрифты + Rust WASM):** [huggingface.co/spaces/Pulse114/tolk](https://huggingface.co/spaces/Pulse114/tolk)

---

## Что умеет Tolk

- **Нейро-автофикс опечаток и пробелов (`~1.2 мс` на CPU):** исправляет 1–2 ошибки с учётом геометрии `ЙЦУКЕН`/`QWERTY`, склейки (`какдела -> как дела`), сдвиги пробела (`он не знае тгде -> он не знает где`), контекст `-тся/-ться`, `всё/все` и `одеть/надеть`. Один `Backspace` откатывает правку и добавляет слово в личный словарь.
- **Открытая замена Punto Switcher (`0.00%` ложных на английском):** переводит `ghbdtn rfr ltkf -> привет как дела` на лету, не ломая `git commit`, `docker`, URL и `@упоминания`. Конвертация целой строки или выделения — `Ctrl+Shift+L` или `Pause`.
- **Фразовое автодополнение по `Tab`:** дописывает окончания и 2–3 слова вперёд (`доброе -> утро`, `на самом -> деле`, `see you tomor -> row`).
- **Enter Guard и App Guard (локальный анти-слив):** придерживает `Enter`, если в строке есть API-ключ (`sk-`, `ghp_`, `AIza`), PIN, пароль или номер карты, и автоматически ставит паузу в полях пароля, терминалах и IDE.
- **Живая поклавишная RGB-подсветка (нативный HID + OpenRGB):** подсвечивает топ-3 предсказанные следующие клавиши прямо в процессе набора (`0.3–1.9 мс` без ожидания паузы). Встроен **нативный Windows HID-драйвер для закрытых клавиатур на контроллерах Sonix** (проверено на **AJAZZ AK980** — USB Real-time RAM `~25–30 мс` и 2.4G Wireless `~165 мс`, без OpenRGB, с автовосстановлением вашей подсветки при выходе) + автоматический fallback на **OpenRGB SDK**.
- **Карточка статистики PNG:** кнопка `Карточка PNG` в окне настроек локально сохраняет `1200×630` картинку с вашей статистикой и отметкой `0 байт отправлено в сеть`.

---

## Проверьте 0 байт в сеть за 30 секунд

<p align="center">
  <img src="docs/assets/card-architecture.png" alt="Архитектура Tolk — 0 байт отправлено в сеть" width="88%" />
</p>

Любому перехватчику клавиатуры нельзя верить на слово. Заблокируйте `Tolk.exe` в Брандмауэре Windows одной командой PowerShell:

```powershell
New-NetFirewallRule -DisplayName "Block Tolk Outbound" -Direction Outbound -Program "C:\Tolk\Tolk.exe" -Action Block
```

Все функции Tolk продолжат работать в полном объёме без единой ошибки. Подробности периметра безопасности — в [`SECURITY.md`](SECURITY.md).

---

## Установка на Windows 10/11 (x64, AVX2+)

- **В 1 клик (рекомендуется, без прав админа):** зайдите в [GitHub Releases](https://github.com/Oxyg1/tolk/releases/latest), скачайте и запустите **`Tolk-Setup-v1.1.0-x64.exe`** — установится за ~1 секунду в `%LOCALAPPDATA%\Tolk`, создаст ярлык и сразу запустит Tolk.
- **Portable `.zip` (без установки):** скачайте `Tolk-Windows-x64-Portable.zip`, распакуйте и запустите `Tolk\Tolk.exe`.
- **Отдельный пакет Tolk Pro v5 (`Tolk-Pro-Model-v5.zip`, `16.4 МБ`):** положите `ru_phrase_pro.bin` в «Папку настроек» (`%APPDATA%\Tolk`) или рядом с `Tolk.exe` и включите **Модель Pro**.
- **Манифесты WinGet и Scoop:** [`packaging/winget/Oxyg1.Tolk.yaml`](packaging/winget/Oxyg1.Tolk.yaml) и [`packaging/scoop/tolk.json`](packaging/scoop/tolk.json).
- **Сборка из исходников:** `python build_release.py` (чексуммы в `SHA256SUMS.txt`).

---

## Воспроизводимые бенчмарки

Полная методика, контрольные выборки и честный список слабых мест — в [`QUALITY.md`](QUALITY.md).

| Возможность | **Tolk (Rust AVX2)** | Punto Switcher | Автозамена Windows 11 |
|---|---|---|---|
| 100% оффлайн и открытый код | **Да (0 байт в сеть)** | Закрытый код | Телеметрия ОС |
| Нейро-автофикс + правый контекст (2 000, Pro v5) | **97.70% recall / 97.99% prec** (`0` ухудшений) | Нет | Базовый словарь |
| Нейро-автофикс (3 000 опечаток, Pro v5) | **96.43% recall / 96.95% prec** | Нет | Базовый словарь |
| Сложные двойные опечатки (1 600 слов, Pro v5) | **88.56% recall / 93.04% prec** | Нет | Нет |
| Склеенные слова (`какдела -> как дела`, 800) | **95.88% recall / 97.46% prec** | Нет | Нет |
| Сдвиг и разрыв пробела (`знае тгде`, `дум аю`, 600) | **96.0% recall / 0.00% FP** (`0/2 052`) | Нет | Нет |
| Ложные правки на чистом тексте / IT / сленге | **0.00%** | Часто ломает код | Постоянно меняет слова |
| Нейро-раскладка `ghbdtn -> привет` | **100.0% (`250/250`, 0% EN FP)** | Есть | Нет |
| Контекст `-тся/-ться` и `всё/все` | **`-тся`: 91.5% / 100% · `всё`: 72.0% / 0 FP** | Нет | Нет |
| Фразы по `Tab` + Enter Guard | **Да (`KSR 12.62%`, `p50 1.26 мс`, Guard 0% FP)** | Нет | Нет |

---

## Архитектура (100% свои веса)

| Модель | Назначение | Архитектура | Файл весов | Задержка CPU |
|---|---|---|---|---|
| **RuCore v3** | RU посимвольный скоринг и следующая клавиша | 8-layer SwiGLU + RoPE (`3.55M`) | `3.54 МБ` INT8 | `0.3–1.2 мс` |
| **RuPhrase v3** *(Standard)* | RU фразы 2–3 слова + `rank.rs` + `vsyo.rs` | 6-layer SwiGLU + RoPE (`15.3M`, 42K) | `15.8 МБ` INT8 | `1.2 мс` |
| **RuPhrase Pro v5** *(Отдельный пакет)* | RU 24K-BPE трансформер (**0% `<UNK>`**, ctx 96) | 8-layer SwiGLU + RoPE (`23.4M`, EMA + Q6-QAT) | **`17.66 МБ` NRP3 (−24%)** | `1.26 мс` |
| **RuGuard** | RU фильтр грубости и секретов | 524K-dim hashed 3/4-gram INT8 | `512 КБ` | `< 0.1 мс` |
| **EnCore v1** | EN автодополнение и QWERTY-автофикс | 5-layer SwiGLU + RoPE (`536K`) | `545 КБ` | `0.6–0.8 мс` |

Нативное ядро на Rust: `tolk_core.dll` (`686 КБ`, x86-64-v3 AVX2) и `tolk.wasm` (`657.6 КБ` raw / **`208.8 КБ` gzip**).
Оффлайн-расширение **Chrome / Edge / Brave MV3** (`5.05 МБ`, без сетевых прав, работает на Windows/macOS/Linux): см. [`browser-extension/README.md`](browser-extension/README.md).

---

## Вклад в проект и лицензия

- Будем рады PR! См. [`CONTRIBUTING.md`](CONTRIBUTING.md) и [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md).
- Безопасность и локальный периметр: [`SECURITY.md`](SECURITY.md).
- Лицензия: [`LICENSE`](LICENSE) (MIT).
