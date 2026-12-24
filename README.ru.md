<p align="center">
  <a href="https://huggingface.co/spaces/Pulse114/tolk">
    <img src="marketing/social-preview-1280x640.png" alt="TOLK — Локальная русско-английская нейроклавиатура на Rust AVX2 и WebAssembly" width="100%" />
  </a>
</p>

<h1 align="center">TOLK.</h1>

<p align="center">
  <strong>Локальная русско-английская нейроклавиатура для Windows и браузера.</strong><br/>
  Исправляет опечатки, раскладку и грамматику на лету за <b>0,84 мс</b> — полностью оффлайн, <b>0 Б в сеть</b>.
</p>

<p align="center">
  <a href="https://github.com/Oxyg1/tolk/releases/latest">
    <img src="https://img.shields.io/badge/Скачать_для_Windows-v1.2.3-FF582B?style=for-the-badge&logo=windows11&logoColor=white" alt="Скачать для Windows" />
  </a>
  <a href="https://huggingface.co/spaces/Pulse114/tolk">
    <img src="https://img.shields.io/badge/Живое_демо-в_браузере-007950?style=for-the-badge&logo=webassembly&logoColor=white" alt="Живое демо в браузере" />
  </a>
  <a href="SECURITY.md">
    <img src="https://img.shields.io/badge/Приватность-0_Б_в_сеть-171816?style=for-the-badge" alt="0 байт в сеть" />
  </a>
  <a href="LICENSE">
    <img src="https://img.shields.io/badge/Лицензия-AGPLv3-2D312F?style=for-the-badge" alt="GNU AGPLv3 License" />
  </a>
</p>

<p align="center">
  <b>🇷🇺 Русский</b> &nbsp;·&nbsp; <a href="README.en.md">English</a>
  &nbsp;&nbsp;|&nbsp;&nbsp;
  <a href="#как-это-работает">Как работает</a> ·
  <a href="#возможности">Возможности</a> ·
  <a href="#приватность">0 Б в сеть</a> ·
  <a href="#установка">Установка</a> ·
  <a href="#бенчмарки">Бенчмарки</a> ·
  <a href="#архитектура">Архитектура</a>
</p>

<br/>

> [!TIP]
> **Попробуйте прямо сейчас без установки** — все 4 нейросети запускаются в памяти вашей вкладки через Rust WebAssembly (`0` внешних запросов):
> **[huggingface.co/spaces/Pulse114/tolk](https://huggingface.co/spaces/Pulse114/tolk)**

---

<a id="как-это-работает"></a>
## Как это работает на деле

Никаких облачных API, задержек и подписок. TOLK работает поверх любого приложения Windows (Telegram, браузер, почта, IDE, Word) с вашей **обычной клавиатурой**.

<table>
  <tr>
    <td width="50%" align="center" valign="top">
      <img src="docs/assets/demo-layout.gif" alt="Переключение раскладки без Backspace" width="100%" /><br/>
      <strong>Раскладка без Backspace</strong><br/>
      <sub><code>Ghbdtn</code> → <code>Привет</code> одним нажатием пробела. Не ломает <code>git push</code>, URL и код.</sub>
    </td>
    <td width="50%" align="center" valign="top">
      <img src="docs/assets/demo-typo.gif" alt="Нейро-исправление опечаток за 0,84 мс" width="100%" /><br/>
      <strong>Опечатки за 0,84 мс на CPU</strong><br/>
      <sub><code>Спсаибо</code> → <code>Спасибо</code>, склейки и сдвиги пробела с учётом геометрии клавиш.</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center" valign="top">
      <img src="docs/assets/demo-context.gif" alt="Контекстная морфология и грамматика" width="100%" /><br/>
      <strong>Понимает контекст, а не словарь</strong><br/>
      <sub><code>пять минту</code> → <code>минут</code>, <code>одну минту</code> → <code>минуту</code>. Различает <code>-тся/-ться</code> и <code>всё/все</code>.</sub>
    </td>
    <td width="50%" align="center" valign="top">
      <img src="docs/assets/demo-guard.gif" alt="Enter Guard защита от утечки секретов" width="100%" /><br/>
      <strong>Enter Guard (локальный анти-слив)</strong><br/>
      <sub>Удерживает <code>Enter</code>, если в строке API-ключ, пароль, карта или резкий тон.</sub>
    </td>
  </tr>
</table>

<p align="center">
  <img src="docs/assets/demo-tab.gif" alt="Дополнение фраз по Tab" width="70%" /><br/>
  <strong>Дополнение фраз по Tab</strong><br/>
  <sub>Дописывает окончания и 2–3 слова вперёд на русском и английском (<code>доброе → утро</code>, <code>на самом → деле</code>).</sub>
</p>

<details>
  <summary><b>Как нейросеть выбирает между «минут» и «минуту»? (наглядная схема)</b></summary>
  <br/>
  <p align="center">
    <img src="docs/assets/card-mintu.png" alt="Разбор кандидатов МИНТУ: минут vs минуту" width="84%" />
  </p>
  <p align="center">
    <sub>Посимвольный трансформер <b>RuCore v3</b> оценивает каждую букву, а 6-слойный контекстный трансформер <b>RuPhrase v3</b> взвешивает связи между словами во фразе. Полный интерактивный разбор всех 6 слоёв и 4 голов внимания — в <a href="https://huggingface.co/spaces/Pulse114/tolk#inside">лаборатории в браузере</a>.</sub>
  </p>
</details>

---

<a id="возможности"></a>
## Возможности

<table>
  <tr>
    <td width="50%" valign="top">
      <strong>Нейро-автофикс и сдвиги пробела</strong><br/>
      Исправляет 1–2 ошибки (<code>препятвсия → препятствия</code>), склейки (<code>какдела → как дела</code>), сдвиги пробела (<code>он не знае тгде → он не знает где</code>) и контекст (<code>-тся/-ться</code>, <code>всё/все</code>, <code>одеть/надеть</code>). Один <code>Backspace</code> откатывает правку и обучает личный словарь.
    </td>
    <td width="50%" valign="top">
      <strong>Открытая замена Punto Switcher</strong><br/>
      <code>100%</code> точности EN→RU и <code>0,00%</code> ложных срабатываний на <code>git commit</code>, <code>docker</code>, URL и <code>@упоминаниях</code>. Принудительная конвертация строки или выделения — <code>Ctrl+Shift+L</code> или <code>Pause</code>.
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <strong>Enter Guard и App Guard</strong><br/>
      Блокирует случайную отправку API-ключей (<code>sk-</code>, <code>ghp_</code>, <code>AIza</code>), паролей, PIN-кодов и карт. Автоматически ставит паузу в полях паролей (<code>UIA CurrentIsPassword</code>), терминалах и IDE.
    </td>
    <td width="50%" valign="top">
      <strong>Живая поклавишная RGB-подсветка</strong><br/>
      Подсвечивает топ-3 следующих клавиши на каждом нажатии (<code>0,3–1,9 мс</code>). Встроен нативный Windows HID-драйвер для Sonix-клавиатур (проверено на <b>AJAZZ AK980</b>, USB и 2.4G, без OpenRGB) + fallback на <b>OpenRGB SDK</b>.
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <strong>Работает в любом окне Windows</strong><br/>
      Подойдёт обычная клавиатура ПК или ноутбука. Плюс есть оффлайн-расширение для <b>Chrome / Edge / Brave</b> (<code>5,05 МБ</code>, ноль сетевых прав).
    </td>
    <td width="50%" valign="top">
      <strong>Карточка статистики PNG</strong><br/>
      Кнопка <code>Карточка PNG</code> в настройках локально сохраняет <code>1200×630</code> картинку с числом исправлений, спасённых раскладок, удержанных секретов и пометкой <code>0 Б в сеть</code>.
    </td>
  </tr>
</table>

---

<a id="приватность"></a>
## 100% локально — проверьте 0 Б в сеть за 30 секунд

<p align="center">
  <img src="docs/assets/card-architecture.png" alt="Архитектура TOLK — 0 байт отправляется в сеть" width="88%" />
</p>

> [!IMPORTANT]
> Клавиатурному софту нельзя верить на слово. Заблокируйте исходящий трафик `Tolk.exe` в Брандмауэре Windows одной командой PowerShell — **каждая функция TOLK продолжит работать без единой ошибки:**

```powershell
New-NetFirewallRule -DisplayName "Block Tolk Outbound" -Direction Outbound -Program "C:\Tolk\Tolk.exe" -Action Block
```

Полное описание локального периметра данных и правил безопасности — в [`SECURITY.md`](SECURITY.md).

---

<a id="установка"></a>
## Установка (Windows 10/11 x64, AVX2+)

| Вариант | Что скачать | Кому подойдёт |
|---|---|---|
| **Установщик в 1 клик** *(рекомендуется)* | [**`Tolk-Setup-v1.2.3-x64.exe`**](https://github.com/Oxyg1/tolk/releases/latest) | Ставится за ~1 с в `%LOCALAPPDATA%\Tolk` без прав администратора |
| **Portable ZIP** | [**`Tolk-Windows-x64-Portable.zip`**](https://github.com/Oxyg1/tolk/releases/latest) | Распаковать и запустить `Tolk.exe` без установки |
| **Chrome / Edge / Brave** | [**`Tolk-Chrome-Extension.zip`**](https://github.com/Oxyg1/tolk/releases/latest) | Оффлайн MV3-расширение (`5,05 МБ`, см. [`browser-extension/README.md`](browser-extension/README.md)) |
| **Пакет Tolk Pro v5** *(опционально)* | [**`Tolk-Pro-Model-v5.zip`**](https://github.com/Oxyg1/tolk/releases/latest) | 24K-BPE модель (`16,4 МБ`, `0% <UNK>`) — положите `ru_phrase_pro.bin` в папку настроек |

<details>
  <summary><b>WinGet / Scoop и сборка из исходников (Rust + Python)</b></summary>
  <br/>

  - Готовые манифесты: [`packaging/winget/Oxyg1.Tolk.yaml`](packaging/winget/Oxyg1.Tolk.yaml) и [`packaging/scoop/tolk.json`](packaging/scoop/tolk.json).
  - Сборка нативного ядра Rust AVX2 и релиза:

  ```powershell
  cd native/rust_core
  $env:RUSTFLAGS = "-C target-cpu=x86-64-v3"
  cargo build --release --lib
  cd ../..
  python build_release.py
  ```
</details>

---

<a id="бенчмарки"></a>
## Воспроизводимые бенчмарки

Методика, контрольные выборки и честный разбор слабых мест опубликованы в [`QUALITY.md`](QUALITY.md).

| Возможность | **TOLK (Rust AVX2)** | Punto Switcher | Автозамена Windows 11 |
|---|:---:|:---:|:---:|
| 100% оффлайн и открытый код | **✓ (0 Б в сеть)** | Закрытый код | Телеметрия ОС |
| Нейро-автофикс + правый контекст *(2 000, Pro v5)* | **97,70% recall / 97,99% prec** | — | Базовый словарь |
| Нейро-автофикс *(3 000 опечаток, Pro v5)* | **96,43% recall / 96,95% prec** | — | Базовый словарь |
| Двойные опечатки *(1 600 длинных слов, Pro v5)* | **88,56% recall / 93,04% prec** | — | — |
| Склеенные слова *(800: `какдела → как дела`)* | **95,88% recall / 97,46% prec** | — | — |
| Сдвиг и разрыв пробела *(600: `знае тгде`, `дум аю`)* | **96,0% recall / 0,00% FP** | — | — |
| Ложные правки на чистом тексте / IT / сленге | **0,00%** | Ломает код | Частые ошибки |
| Нейро-раскладка (`ghbdtn → привет`) | **100,0% (0% EN FP)** | ✓ | — |
| Контекст `-тся/-ться` и `всё/все` | **`-тся`: 91,5% / `всё`: 72,0% (0 FP)** | — | — |
| Фразы по `Tab` + Enter Guard | **✓ (`1,26 мс`, Guard 0% FP)** | — | — |

---

<a id="архитектура"></a>
## Архитектура (100% собственные веса)

Ноль сторонних рантаймов и `Node.js` — нативное ядро **`tolk_core.dll`** (`686 КБ`, `x86-64-v3 AVX2`) и браузерный **`tolk.wasm`** (`208,8 КБ` gzip).

| Модель | Назначение | Архитектура | Вес | CPU |
|---|---|---|---:|---:|
| **RuCore v3** | RU посимвольный скоринг и прогноз клавиш | 8-layer SwiGLU + RoPE (`3,55M`) | `3,54 МБ` INT8 | `0,3–1,2 мс` |
| **RuPhrase v3** *(Standard)* | RU фразы (2–3 слова) + контекст + родная `ё` | 6-layer SwiGLU + RoPE (`15,3M`, 42K) | `15,8 МБ` INT8 | `1,2 мс` |
| **RuPhrase Pro v5** *(Опц.)* | RU 24K-BPE трансформер (**0% `<UNK>`**, ctx 96) | 8-layer SwiGLU + RoPE (`23,4M`, Q6-QAT) | `17,66 МБ` NRP3 | `1,26 мс` |
| **RuGuard** | Локальный анти-слив секретов и тона | 524K hashed 3/4-gram INT8 | `512 КБ` | `< 0,1 мс` |
| **EnCore v1** | EN автодополнение и QWERTY-автофикс | 5-layer SwiGLU + RoPE (`536K`) | `545 КБ` | `0,6–0,8 мс` |

> Вдохновлено проектом [makes-sense/keyboard](https://huggingface.co/spaces/makes-sense/keyboard), полностью переработано и обучено с нуля на Rust под морфологию, раскладки и сленг русского языка, смешанный EN/RU набор в коде и локальную защиту от утечек.

---

<p align="center">
  <a href="https://huggingface.co/spaces/Pulse114/tolk">Живое демо</a> ·
  <a href="https://github.com/Oxyg1/tolk/releases/latest">Релизы Windows</a> ·
  <a href="QUALITY.md">Бенчмарки</a> ·
  <a href="SECURITY.md">Безопасность</a> ·
  <a href="CONTRIBUTING.md">Участие</a> ·
  <a href="LICENSE">AGPL-3.0</a> ·
  <a href="COMMERCIAL_LICENSE.md">Коммерческая лицензия</a>
</p>
