<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/cover-ru-dark.png" />
    <img src="docs/assets/cover-ru.png" alt="TOLK исправляет опечатки при наборе. «Спсаибо» превращается в «Спасибо»." width="100%" />
  </picture>
</p>

<p align="center">
  <a href="https://github.com/Oxyg1/tolk/releases/latest"><b>Скачать для Windows</b></a> &nbsp; · &nbsp;
  <a href="https://huggingface.co/spaces/Pulse114/tolk"><b>Демо</b></a> &nbsp; · &nbsp;
  <a href="docs/README.en.md">English</a>
</p>

**TOLK — это Т9 со смартфона для ПК на Windows.**  
Это **не очередной аналог Punto Switcher**: главная фича здесь — локальная нейросетевая автокоррекция и дописывание фраз по **Tab**. Печатайте на полной скорости в Telegram, браузере, Word или почте: модель на вашем CPU сама поправляет промахи по клавишам, перестановки, слипшиеся слова и падежи по контексту за `0,84 мс` — полностью оффлайн.

> Смена раскладки (`Ghbdtn → Привет`) тоже встроена — как удобный бонус, чтобы не держать на ПК две программы.

<p align="center">
  <a href="#установка">Установка</a> ·
  <a href="#возможности">Функции</a> ·
  <a href="#приватность">Pearl</a> ·
  <a href="#бенчмарки">Тесты</a> ·
  <a href="#архитектура">Модели</a>
</p>

<a id="как-это-работает"></a>
## Как это работает на деле

<table>
  <tr>
    <td width="50%" align="center" valign="top">
      <img src="docs/assets/demo-typo.gif" alt="Нейро-исправление опечаток за 0,84 мс" width="100%" /><br/>
      <strong>Опечатки за 0,84 мс на CPU</strong><br/>
      <sub><code>Спсаибо</code> → <code>Спасибо</code>, склейки и сдвиги пробела с учётом геометрии клавиш. Откат — один <code>Backspace</code>.</sub>
    </td>
    <td width="50%" align="center" valign="top">
      <img src="docs/assets/demo-context.gif" alt="Контекстная морфология и грамматика" width="100%" /><br/>
      <strong>Понимает контекст, а не словарь</strong><br/>
      <sub><code>пять минту</code> → <code>минут</code>, <code>одну минту</code> → <code>минуту</code>. Различает <code>-тся/-ться</code> и <code>всё/все</code>.</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center" valign="top">
      <img src="docs/assets/demo-tab.gif" alt="Дополнение фраз по Tab" width="100%" /><br/>
      <strong>Дополнение фраз по Tab</strong><br/>
      <sub>Дописывает окончания и следующие слова на русском и английском (<code>доброе → утро</code>, <code>на самом → деле</code>).</sub>
    </td>
    <td width="50%" align="center" valign="top">
      <img src="docs/assets/demo-guard.gif" alt="Enter Guard защита от утечки секретов" width="100%" /><br/>
      <strong>Enter Guard (локальный анти-слив)</strong><br/>
      <sub>Удерживает <code>Enter</code>, если в строке API-ключ, пароль, PIN-код, карта или резкий тон.</sub>
    </td>
  </tr>
</table>

<p align="center">
  <img src="docs/assets/demo-layout.gif" alt="Бонус: переключение раскладки без Backspace" width="66%" /><br/>
  <strong>Бонус: смена раскладки без Backspace</strong><br/>
  <sub><code>Ghbdtn</code> → <code>Привет</code> одним пробелом, не ломая <code>git push</code>, URL и код — отдельный Punto Switcher больше не нужен.</sub>
</p>

<details>
<summary><b>Как нейросеть выбирает между «минут» и «минуту»? (схема)</b></summary>

<p align="center">
  <img src="docs/assets/card-mintu.png" alt="Контекст, опечатка и результат в двух фразах со словом «минту»." width="100%" />
</p>

В [интерактивной демонстрации](https://huggingface.co/spaces/Pulse114/tolk#inside) можно посмотреть, как RuCore оценивает буквы, а RuPhrase учитывает соседние слова.

</details>

---

<a id="возможности"></a>
## Возможности

<table>
  <tr>
    <td width="50%" valign="top">
      <strong>Т9 для ПК: нейро-автофикс и контекст</strong><br/>
      Главная фича TOLK — исправляет 1–2 ошибки (<code>препятвсия → препятствия</code>), склейки (<code>какдела → как дела</code>), сдвиги пробела (<code>он не знае тгде → он не знает где</code>), падежи и грамматику (<code>пять минут / одну минуту</code>, <code>-тся/-ться</code>, <code>всё/все</code>), дописывает слова по <b>Tab</b> и включает <b>Типограф</b> (<code>"" → «»</code>, <code>-- → —</code>). Один <code>Backspace</code> откатывает правку.
    </td>
    <td width="50%" valign="top">
      <strong>Бонус: умная смена раскладки</strong><br/>
      Чтобы не держать отдельный Punto Switcher: <code>100%</code> точности EN→RU и <code>0,00%</code> ложных срабатываний на <code>git commit</code>, <code>docker</code>, URL и <code>@упоминаниях</code>. Принудительная конвертация строки или выделения — <code>Ctrl+Shift+L</code> или <code>Pause</code>.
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
      <strong>Для Windows и браузеров</strong><br/>
      Подойдёт обычная клавиатура ПК или ноутбука. Плюс есть оффлайн-расширение для <b>Chrome / Edge / Brave</b> (<code>5,05 МБ</code>, ноль сетевых прав).
    </td>
    <td width="50%" valign="top">
      <strong>Карточка статистики Pearl (PNG)</strong><br/>
      Кнопка <code>Карточка PNG</code> локально рендерит <code>2400×1260</code> карточку в активной светлой или тёмной теме Pearl: число исправлений, спасённые раскладки, подсказки, остановки Enter Guard и оценку сэкономленного времени.
    </td>
  </tr>
</table>

---

<a id="приватность"></a>
## Локальная обработка и Pearl

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/pearl-dark.png" />
    <img src="docs/assets/pearl-light.png" alt="Окно TOLK Pearl с пробным набором и быстрыми настройками исправлений, раскладки и подсказок." width="100%" />
  </picture>
</p>

<p align="center">
  <a href="docs/assets/pearl-light.png">Светлая тема</a> ·
  <a href="docs/assets/pearl-dark.png">Тёмная тема</a>
</p>

Запустите `Tolk.exe`. Окно Pearl использует Rust и WebView2. Если WebView2 недоступен, Tolk откроет классическое окно. Оставьте `TolkRuntime.exe` и папку `_internal` рядом с программой. После закрытия окна клавиатура продолжит работу в трее.

Обработка текста происходит на устройстве. Проверка обновлений обращается к GitHub. Автоматическая проверка выключена по умолчанию. Подробности в [SECURITY.md](.github/SECURITY.md).

---

<a id="установка"></a>
## Установка (Windows 10/11 x64, AVX2+)

| Вариант | Что скачать | Кому подойдёт |
|---|---|---|
| **Установщик в 1 клик** *(рекомендуется)* | [**`Tolk-Setup-v1.3.4-x64.exe`**](https://github.com/Oxyg1/tolk/releases/latest) | Установка в `%LOCALAPPDATA%\Tolk` без прав администратора |
| **Portable ZIP** | [**`Tolk-Windows-x64-Portable.zip`**](https://github.com/Oxyg1/tolk/releases/latest) | Распаковать и запустить `Tolk.exe` без установки |
| **Chrome / Edge / Brave** | [**`Tolk-Chrome-Extension.zip`**](https://github.com/Oxyg1/tolk/releases/latest) | Оффлайн MV3-расширение (`5,05 МБ`, см. [`browser-extension/README.md`](browser-extension/README.md)) |
| **Пакет Tolk Pro v5** *(опционально)* | [**`Tolk-Pro-Model-v5.zip`**](https://github.com/Oxyg1/tolk/releases/latest) | 24K-BPE модель (`16,4 МБ`, `0% <UNK>`) — ставится в 1 клик прямо в приложении (кнопка `Установить Pro`) |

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
  python packaging/build_release.py
  ```
</details>

---

<a id="бенчмарки"></a>
## Воспроизводимые бенчмарки

Методика, контрольные выборки и честный разбор слабых мест опубликованы в [`docs/QUALITY.md`](docs/QUALITY.md).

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

---

<p align="center">
  <a href="https://huggingface.co/spaces/Pulse114/tolk">Живое демо</a> ·
  <a href="https://github.com/Oxyg1/tolk/releases/latest">Релизы Windows</a> ·
  <a href="docs/QUALITY.md">Бенчмарки</a> ·
  <a href=".github/SECURITY.md">Безопасность</a> ·
  <a href=".github/CONTRIBUTING.md">Участие</a> ·
  <a href="LICENSE">AGPL-3.0</a> ·
  <a href="docs/COMMERCIAL_LICENSE.md">Коммерческая лицензия</a>
</p>
