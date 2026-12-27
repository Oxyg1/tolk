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

**TOLK — Т9 для ПК.**  
Автоисправление и подсказки слов на русском, как на смартфоне. Печатайте в чате, почте или документе на обычной клавиатуре. TOLK исправляет опечатки по пробелу и предлагает продолжение фразы. Нейросеть работает прямо на вашем компьютере, даже без интернета.

> Наберите `Увидимся заврта` и нажмите **Пробел**. Получится **Увидимся завтра**. Чтобы вернуть свой вариант, сразу нажмите **Backspace**.

<p align="center">
  <a href="#установка">Установка</a> ·
  <a href="#возможности">Функции</a> ·
  <a href="#приватность">Pearl</a> ·
  <a href="#бенчмарки">Тесты</a> ·
  <a href="#архитектура">Модели</a>
</p>

<a id="как-это-работает"></a>
## Как TOLK помогает при наборе

<table>
  <tr>
    <td width="50%" align="center" valign="top">
      <img src="docs/assets/demo-typo.gif" alt="Нейро-исправление опечаток за 0,84 мс" width="100%" /><br/>
      <strong>Исправляет опечатки по пробелу</strong><br/>
      <sub>Перепутали две буквы в слове <code>Спсаибо</code>? Нажмите пробел, и TOLK заменит его на <code>Спасибо</code>.</sub>
    </td>
    <td width="50%" align="center" valign="top">
      <img src="docs/assets/demo-context.gif" alt="Контекстная морфология и грамматика" width="100%" /><br/>
      <strong>«Минут» или «минуту»?</strong><br/>
      <sub>Одна опечатка, два исправления. После «пять» TOLK заменит <code>минту</code> на <code>минут</code>, а после «одну» — на <code>минуту</code>.</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center" valign="top">
      <img src="docs/assets/demo-tab.gif" alt="Дополнение фраз по Tab" width="100%" /><br/>
      <strong>Подсказывает следующее слово</strong><br/>
      <sub>После «Доброе» появится подсказка «утро». Нажмите <code>Tab</code>, чтобы принять её. Хотели написать «Доброе дело»? Просто продолжайте печатать.</sub>
    </td>
    <td width="50%" align="center" valign="top">
      <img src="docs/assets/demo-guard.gif" alt="Enter Guard защита от утечки секретов" width="100%" /><br/>
      <strong>Даёт время проверить сообщение</strong><br/>
      <sub>Если Enter Guard распознает в тексте PIN-код, номер карты или ключ API, он задержит нажатие <code>Enter</code>.</sub>
    </td>
  </tr>
</table>

<p align="center">
  <img src="docs/assets/demo-layout.gif" alt="Бонус: переключение раскладки без Backspace" width="66%" /><br/>
  <strong>Переключает раскладку</strong><br/>
  <sub>Набрали <code>Ghbdtn</code>? После пробела TOLK заменит слово на <code>Привет</code> и переключит клавиатуру на русский.</sub>
</p>

<details>
<summary><b>Как нейросеть выбирает окончание слова?</b></summary>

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
      <strong>Пробелы, грамматика и типографика</strong><br/>
      TOLK разделяет слипшиеся слова (<code>какдела → как дела</code>), возвращает пробел на место (<code>знае тгде → знает где</code>) и учитывает контекст при выборе между <code>все</code> и <code>всё</code>. В русской раскладке «Типограф» заменяет прямые кавычки на «ёлочки», а два дефиса — на тире.
    </td>
    <td width="50%" valign="top">
      <strong>Смена раскладки для целой строки</strong><br/>
      Если вы уже набрали несколько слов в другой раскладке, нажмите <code>Ctrl+Shift+L</code> или <code>Pause</code>. Чтобы изменить только часть строки, сначала выделите её.
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <strong>Enter Guard и App Guard</strong><br/>
      Enter Guard помогает заметить случайно вставленные секреты перед отправкой. App Guard приостанавливает работу TOLK в терминалах, средах разработки и полях, которые Windows распознаёт как парольные.
    </td>
    <td width="50%" valign="top">
      <strong>Подсказки на клавишах</strong><br/>
      На клавиатуре с RGB-подсветкой TOLK выделяет три клавиши, которые вы, скорее всего, нажмёте следующими. AJAZZ AK980 работает напрямую по USB и на частоте 2,4 ГГц. Другие совместимые клавиатуры можно подключить через OpenRGB.
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <strong>Для Windows и браузеров</strong><br/>
      Приложение для Windows работает с обычной клавиатурой ПК или ноутбука. Для текстовых полей в <b>Chrome, Edge и Brave</b> есть отдельное расширение, которое работает без интернета.
    </td>
    <td width="50%" valign="top">
      <strong>Карточка статистики Pearl (PNG)</strong><br/>
      В Pearl можно посмотреть, сколько раз TOLK исправил опечатки и переключил раскладку, а также оценить сэкономленное время. Кнопка <code>Карточка PNG</code> сохраняет статистику в выбранной теме.
    </td>
  </tr>
</table>

---

<a id="приватность"></a>
## Настройки и приватность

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

Запустите `Tolk.exe`. В окне Pearl можно попробовать автокоррекцию и настроить подсказки. Когда вы закроете окно, TOLK продолжит работать в трее. Если WebView2 недоступен, откроется классическое окно настроек. В портативной версии оставьте `TolkRuntime.exe` и папку `_internal` рядом с `Tolk.exe`.

Текст обрабатывается на вашем компьютере. Для проверки обновлений и загрузки модели Pro приложение обращается к GitHub. Автоматическая проверка обновлений по умолчанию выключена. [Подробнее о приватности](.github/SECURITY.md).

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
## Насколько точно TOLK исправляет опечатки?

В тесте с учётом следующего слова модель Pro v5 верно исправила **1 954 из 2 000 опечаток**. В 40 случаях она выбрала неверный вариант, ещё 6 опечаток оставила без изменений. Это результаты на тестовой выборке для Windows. [Методика и примеры ошибок](docs/QUALITY.md).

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
## Как устроен TOLK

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
