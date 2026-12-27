<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/cover-ru-dark.png" />
    <img src="docs/assets/cover-ru.png" alt="TOLK исправляет опечатки при наборе. «Спсаибо» превращается в «Спасибо»." width="100%" />
  </picture>
</p>

<h1 align="center">TOLK — Т9 для ПК</h1>

<p align="center">
  <strong>Печатайте на компьютере так же свободно, как на смартфоне.</strong><br>
  TOLK исправляет опечатки по пробелу и подсказывает следующие слова прямо в Telegram, браузере и Word. Нейросеть учитывает контекст фразы и работает без интернета.
</p>

<p align="center">
  <a href="https://github.com/Oxyg1/tolk/releases/latest/download/Tolk-Setup-x64.exe"><b>Скачать для Windows</b></a> &nbsp; · &nbsp;
  <a href="https://huggingface.co/spaces/Pulse114/tolk"><b>Попробовать без установки</b></a> &nbsp; · &nbsp;
  <a href="docs/README.en.md">English</a>
</p>

<p align="center"><sub>Бесплатно · Открытый код · Windows 10 и 11 · x64 с AVX2</sub></p>

<a id="как-это-работает"></a>
## Как TOLK помогает при наборе

<table>
  <tr>
    <td width="50%" align="center" valign="top">
      <img src="docs/assets/demo-typo.gif" alt="Нейро-исправление опечаток за 0,84 мс" width="100%" /><br/>
      <strong>Печатайте в своём темпе</strong><br/>
      <sub>Набрали <code>Спсаибо</code>? Нажмите пробел, и TOLK исправит слово на <code>Спасибо</code>. Одно нажатие <code>Backspace</code> вернёт ваш вариант.</sub>
    </td>
    <td width="50%" align="center" valign="top">
      <img src="docs/assets/demo-context.gif" alt="Контекстная морфология и грамматика" width="100%" /><br/>
      <strong>«Минут» или «минуту»?</strong><br/>
      <sub>TOLK учитывает соседние слова. Из «пять минту» получится «пять минут», а из «одну минту» — «одну минуту».</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center" valign="top">
      <img src="docs/assets/demo-tab.gif" alt="Дополнение фраз по Tab" width="100%" /><br/>
      <strong>Следующее слово — по Tab</strong><br/>
      <sub>После «Доброе» TOLK предложит «утро». Нажмите <code>Tab</code>, чтобы принять подсказку. Хотели написать «Доброе дело»? Просто печатайте дальше.</sub>
    </td>
    <td width="50%" align="center" valign="top">
      <img src="docs/assets/demo-guard.gif" alt="Enter Guard защита от утечки секретов" width="100%" /><br/>
      <strong>Пауза перед отправкой</strong><br/>
      <sub>Если Enter Guard заметит в сообщении PIN-код, номер карты или ключ API, он задержит нажатие <code>Enter</code>. У вас будет время проверить текст.</sub>
    </td>
  </tr>
</table>

<p align="center">
  <img src="docs/assets/demo-layout.gif" alt="Бонус: переключение раскладки без Backspace" width="66%" /><br/>
  <strong>И да, раскладку TOLK тоже переключает</strong><br/>
  <sub>Начали писать по-русски в английской раскладке? Нажмите пробел после <code>Ghbdtn</code>. TOLK заменит слово на <code>Привет</code> и переключит язык.</sub>
</p>

<details>
<summary><b>Как нейросеть выбирает окончание слова?</b></summary>

<p align="center">
  <img src="docs/assets/card-mintu.png" alt="Контекст, опечатка и результат в двух фразах со словом «минту»." width="100%" />
</p>

В [интерактивной демонстрации](https://huggingface.co/spaces/Pulse114/tolk#inside) можно посмотреть, как RuCore оценивает буквы, а RuPhrase учитывает соседние слова.

</details>

## Настройте TOLK под себя

В окне Pearl можно сразу проверить, как TOLK реагирует на ваш текст. Наберите `Увидимся заврта` и нажмите пробел. Затем попробуйте отменить исправление клавишей **Backspace**.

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

Автоисправление, подсказки и смену раскладки можно настроить отдельно. Когда вы закроете окно, TOLK продолжит работать в трее.

<a id="приватность"></a>
## Где обрабатывается текст?

В приложении для Windows нейросеть работает на процессоре вашего компьютера. Для исправления опечаток и подбора слов TOLK не отправляет набранный текст на сервер.

Приложение обращается к GitHub за обновлениями и дополнительной моделью Pro. Автоматическая проверка обновлений по умолчанию выключена. [Подробнее о приватности](.github/SECURITY.md).

<a id="установка"></a>
## Как начать

1. [Скачайте установщик для Windows](https://github.com/Oxyg1/tolk/releases/latest/download/Tolk-Setup-x64.exe). Понадобится Windows 10 или 11 x64 и процессор с поддержкой AVX2.
2. Запустите установщик. Права администратора не нужны.
3. Откройте TOLK и попробуйте написать сообщение в привычном приложении. Стандартная модель уже входит в комплект.

<details>
<summary><b>Без установки, только в браузере или с моделью Pro</b></summary>

- **[Портативная версия](https://github.com/Oxyg1/tolk/releases/latest/download/Tolk-Windows-x64-Portable.zip)**. Распакуйте архив целиком и запустите `Tolk.exe`. Оставьте рядом `TolkRuntime.exe` и папку `_internal`.
- **[Расширение для Chrome, Edge и Brave](https://github.com/Oxyg1/tolk/releases/latest/download/Tolk-Chrome-Extension.zip)**. Работает в обычных текстовых полях браузера. [Инструкция по установке](browser-extension/README.md).
- **RuPhrase Pro v5**. Дополнительную модель для русского языка можно загрузить прямо в приложении кнопкой **Установить Pro**.

Если WebView2 недоступен, вместо Pearl откроется классическое окно настроек.

</details>

<a id="возможности"></a>
## Что ещё умеет TOLK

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
      <strong>Пауза в отдельных приложениях</strong><br/>
      App Guard приостанавливает работу TOLK в терминалах, средах разработки и полях, которые Windows распознаёт как парольные.
    </td>
    <td width="50%" valign="top">
      <strong>Подсказки на клавишах</strong><br/>
      На клавиатуре с RGB-подсветкой TOLK выделяет три клавиши, которые вы, скорее всего, нажмёте следующими. AJAZZ AK980 работает напрямую по USB и на частоте 2,4 ГГц. Другие совместимые клавиатуры можно подключить через OpenRGB.
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <strong>Подсказки на двух языках</strong><br/>
      TOLK помогает печатать на русском и английском. Попробуйте начать фразу «на самом» и принять подсказку «деле» клавишей <code>Tab</code>.
    </td>
    <td width="50%" valign="top">
      <strong>Карточка статистики Pearl (PNG)</strong><br/>
      В Pearl можно посмотреть, сколько раз TOLK исправил опечатки и переключил раскладку, а также оценить сэкономленное время. Кнопка <code>Карточка PNG</code> сохраняет статистику в выбранной теме.
    </td>
  </tr>
</table>

<a id="бенчмарки"></a>
## Насколько точно TOLK исправляет опечатки?

В тесте с учётом следующего слова модель Pro v5 верно исправила **1 954 из 2 000 опечаток**. В 40 случаях она выбрала неверный вариант, ещё 6 опечаток оставила без изменений. Это результаты на тестовой выборке для Windows. [Методика и примеры ошибок](docs/QUALITY.md).

| Тест Pro v5 для Windows | Доля верно исправленных опечаток | Точность внесённых исправлений |
|---|---:|---:|
| 2 000 опечаток с учётом следующего слова | 97,70% | 97,99% |
| 3 000 опечаток | 96,43% | 96,95% |
| 1 600 двойных опечаток в длинных словах | 88,56% | 93,04% |

Первый показатель учитывает все опечатки в тесте, второй — только случаи, когда TOLK изменил слово. Результаты стандартной модели и браузерной версии могут отличаться.

<a id="архитектура"></a>
## Как устроен TOLK

[Ядро на Rust](native/rust_core) собирается в `tolk_core.dll` для Windows и в `tolk.wasm` для браузера. RuCore оценивает последовательности букв, а RuPhrase помогает выбрать подходящее слово по контексту.

<details>
<summary><b>Модели, размер и время работы на CPU</b></summary>

| Модель | Назначение | Архитектура | Вес | CPU |
|---|---|---|---:|---:|
| **RuCore v3** | RU посимвольный скоринг и прогноз клавиш | 8-layer SwiGLU + RoPE (`3,55M`) | `3,54 МБ` INT8 | `0,3–1,2 мс` |
| **RuPhrase v3** *(Standard)* | RU фразы (2–3 слова) + контекст + родная `ё` | 6-layer SwiGLU + RoPE (`15,3M`, 42K) | `15,8 МБ` INT8 | `1,2 мс` |
| **RuPhrase Pro v5** *(Опц.)* | RU 24K-BPE трансформер (**0% `<UNK>`**, ctx 96) | 8-layer SwiGLU + RoPE (`23,4M`, Q6-QAT) | `17,66 МБ` NRP3 | `1,26 мс` |
| **RuGuard** | Распознавание чувствительных данных и тона | 524K hashed 3/4-gram INT8 | `512 КБ` | `< 0,1 мс` |
| **EnCore v1** | EN автодополнение и QWERTY-автофикс | 5-layer SwiGLU + RoPE (`536K`) | `545 КБ` | `0,6–0,8 мс` |

</details>

<details>
<summary><b>Сборка для Windows из исходного кода</b></summary>

```powershell
cd native/rust_core
$env:RUSTFLAGS = "-C target-cpu=x86-64-v3"
cargo build --release --lib
cd ../..
python packaging/build_release.py
```

</details>

---

## Помогите развитию TOLK

Я разрабатываю TOLK один. Хочу, чтобы на обычной клавиатуре было так же удобно печатать по-русски, как на телефоне.

Если TOLK исправил правильное слово, [пришлите пример](https://github.com/Oxyg1/tolk/issues/new?template=bug_report.md). Укажите, что вы набрали, что получилось и какой вариант ожидали. Замените личные данные вымышленными.

Если TOLK помогает вам каждый день, **поставьте звезду на GitHub** ⭐ Это поможет другим людям найти проект.

<p align="center">
  <a href="https://huggingface.co/spaces/Pulse114/tolk">Живое демо</a> ·
  <a href="https://github.com/Oxyg1/tolk/releases/latest">Релизы Windows</a> ·
  <a href="docs/QUALITY.md">Бенчмарки</a> ·
  <a href=".github/SECURITY.md">Безопасность</a> ·
  <a href=".github/CONTRIBUTING.md">Участие</a> ·
  <a href="LICENSE">AGPL-3.0</a> ·
  <a href="docs/COMMERCIAL_LICENSE.md">Коммерческая лицензия</a>
</p>
