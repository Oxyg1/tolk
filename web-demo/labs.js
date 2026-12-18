// Interactive labs, RU/EN i18n, Web Audio mechanical synth, physics matrix & benchmarks

export const I18N = {
  ru: {
    dl_win: 'Windows .exe',
    hero_h1: 'Локальная русско-английская нейро-клавиатура прямо в браузере',
    hero_sub: 'Четыре собственные INT8-нейросети на чистом Rust WebAssembly (416 КБ). Печатай ниже и наблюдай в реальном времени, как модель оценивает вероятности букв, слов, опечаток и контекста - без единого байта на сервер.',
    m_lat: 'инференс',
    m_zero: '0 Б',
    m_net: 'в облако',
    ed_label: 'Печатай на русском или английском (Space: фикс, Tab: дополнение, Enter: Guard, Ctrl+Shift+L: строка)',
    ed_ph: 'Попробуй: првиет ккак длеа / ghbdtn rfr ltkf / пшерги / надо одеть куртку / доброе (+пауза -> Tab) / мой пин 4921 (+Enter)',
    c_typo: 'Опечатки',
    c_lay: 'ghbdtn -> привет',
    c_gh: 'пшерги -> github',
    c_tsya: '-тся / -ться',
    c_yo: 'всё vs все',
    c_odet: 'одеть -> надеть',
    c_tab: 'Фраза по Tab',
    c_guard: 'Enter Guard',
    c_en: 'English AI',
    c_clr: 'Очистить',
    t_fix: 'Автофикс',
    t_eyo: 'ё-фикатор',
    t_gram: 'Грамматика',
    t_lay: 'Раскладка',
    t_snd: 'Звук клавиш',
    kb_title: 'Живая RGB-клавиатура (как на OpenRGB)',
    km_top3: 'Топ-3 + Tab/Guard',
    km_heat: 'Тепловая карта (все 33)',
    log_head: 'Лог событий WASM',
    xr_title: 'Внутри нейросети',
    xr_tok: 'Токены RuPhrase v3 (vocab 42K)',
    xr_chars: 'Следующая буква (Softmax)',
    xr_words: 'Следующее слово (KV-cache)',
    xr_duel: 'Разбор последнего решения',
    xr_duel_hint: 'Нажми Space на опечатке, «все» или «учится» - здесь появится таблица реальных скоров всех кандидатов.',
    pipe_h2: 'Путь одного нажатия внутри Rust-движка',
    pipe_sub: 'Узлы подсвечиваются по пути твоего последнего нажатия. Кликни на любой этап, чтобы посмотреть инженерные детали.',
    st_in: 'Ввод клавиши',
    st_lay: 'Нейро-раскладка',
    st_hash: '1.46M FNV-1a',
    st_phys: 'Физика ЙЦУКЕН',
    st_nn: 'INT8 SwiGLU+RoPE',
    st_ctx: 'Контекст и Guard',
    phys_h: 'Интерактивная матрица физики клавиш (ЙЦУКЕН)',
    phys_note: 'Евклидово расстояние с учётом сдвига рядов (0.0 / 0.35 / 0.85). Соседи в радиусе r <= 1.38 получают приоритет adj_sub (+1.7) и fat_del (+1.4).',
    duels_h2: 'Почему словарь бессилен, а нейросеть справляется',
    duels_sub: 'Оба слова валидны в русском языке - решение зависит только от смысла фразы. Нажми «Прогнать в WASM», чтобы проверить пары прямо сейчас.',
    duels_run: 'Прогнать все 6 дуэлей в живом WASM',
    bench_h2: '5 900 автотестов и 4 собственные модели',
    bench_sub: 'Все цифры измерены на CPU (Ryzen 5 7500F, x86-64-v3 AVX2) по отложенной выборке диалогов, которых модели не видели при обучении.',
    mod_h3: '4 локальные INT8-нейросети (без Node.js)',
    cmp_h3: 'Сравнение с аналогами',
    dl_h2: 'Поставь Tolk на весь Windows за 10 секунд',
    dl_sub: 'Работает в Telegram, браузере, Notion, Word и любых окнах. Портативный архив с x86-64-v3 AVX2 DLL, автопаузой в IDE и паролях, OpenRGB SDK и проверяемым SHA-256. Не требует Python или Node.js.',
    dl_btn: 'Скачать Tolk-Windows-x64.zip',
    dl_src: 'Открыть код на GitHub (MIT)',
    th_mod: 'Модель',
    th_arch: 'Архитектура',
    th_sz: 'Вес',
    th_crit: 'Критерий',
    cmp_1: '100% оффлайн + MIT',
    cmp_2: 'Ложные на сленге / IT',
    cmp_3: 'Опечатки + -тся/-ться',
    cmp_4: 'Фразы Tab + Enter Guard',
    v_yes: 'Да',
    v_no: 'Нет',
    v_closed: 'Закрыт',
    v_tel: 'Телеметрия',
    v_code: 'Ломает код',
    v_often: 'Частые',
    v_dict: 'Словарь',
    v_rgb: 'Да + OpenRGB',
  },
  en: {
    dl_win: 'Windows .exe',
    hero_h1: 'Local Russian + English neural keyboard right in your browser',
    hero_sub: 'Four original INT8 neural networks in pure Rust WebAssembly (416 KB). Type below and inspect live letter probabilities, word KV-cache, typo duels and context guards with zero bytes sent to any server.',
    m_lat: 'inference',
    m_zero: '0 B',
    m_net: 'to cloud',
    ed_label: 'Type Russian or English (Space: fix, Tab: complete, Enter: Guard, Ctrl+Shift+L: convert line)',
    ed_ph: 'Try: првиет ккак длеа / ghbdtn rfr ltkf / пшерги / надо одеть куртку / доброе (+pause -> Tab) / my pin 4921 (+Enter)',
    c_typo: 'Typos',
    c_lay: 'ghbdtn -> привет',
    c_gh: 'пшерги -> github',
    c_tsya: '-тся / -ться',
    c_yo: 'всё vs все',
    c_odet: 'одеть -> надеть',
    c_tab: 'Tab phrase',
    c_guard: 'Enter Guard',
    c_en: 'English AI',
    c_clr: 'Clear',
    t_fix: 'Autofix',
    t_eyo: 'Yo-fier',
    t_gram: 'Grammar',
    t_lay: 'Layout',
    t_snd: 'Key sound',
    kb_title: 'Live RGB keyboard (mirrors OpenRGB SDK)',
    km_top3: 'Top-3 + Tab/Guard',
    km_heat: 'Full 33-key heatmap',
    log_head: 'WASM event log',
    xr_title: 'Inside the neural net',
    xr_tok: 'RuPhrase v3 tokens (42K vocab)',
    xr_chars: 'Next character (Softmax)',
    xr_words: 'Next word (KV-cache)',
    xr_duel: 'Last decision breakdown',
    xr_duel_hint: 'Press Space on a typo, "все" or "учится" to inspect every candidate score live.',
    pipe_h2: 'Anatomy of a single keystroke inside Rust',
    pipe_sub: 'Active stages light up as you type. Click any stage to inspect the engineering details.',
    st_in: 'Key input',
    st_lay: 'Neural layout',
    st_hash: '1.46M FNV-1a',
    st_phys: 'JCUKEN physics',
    st_nn: 'INT8 SwiGLU+RoPE',
    st_ctx: 'Context & Guard',
    phys_h: 'Interactive JCUKEN physical key distance matrix',
    phys_note: 'Euclidean distance with real row stagger (0.0 / 0.35 / 0.85). Neighbors within r <= 1.38 get adj_sub (+1.7) and fat_del (+1.4) bonuses.',
    duels_h2: 'Where dictionaries fail and context transformers win',
    duels_sub: 'Both words are valid Russian. Only sentence meaning decides the fix. Run all 5 duels live in WebAssembly.',
    duels_run: 'Run all 6 duels in live WASM',
    bench_h2: '5,900 automated tests & 4 original models',
    bench_sub: 'Measured on CPU (Ryzen 5 7500F, x86-64-v3 AVX2) across held-out chat logs unseen during training.',
    mod_h3: '4 local INT8 models (zero Node.js)',
    cmp_h3: 'Comparison',
    dl_h2: 'Install Tolk system-wide on Windows in 10 seconds',
    dl_sub: 'Works in Telegram, Chrome, Notion, Word and every desktop app. Portable archive with AVX2 DLL, IDE & password auto-pause, OpenRGB SDK and verified SHA-256. No Python or Node.js required.',
    dl_btn: 'Download Tolk-Windows-x64.zip',
    dl_src: 'View source on GitHub (MIT)',
    th_mod: 'Model',
    th_arch: 'Architecture',
    th_sz: 'Size',
    th_crit: 'Metric',
    cmp_1: '100% offline + MIT',
    cmp_2: 'Slang / IT false positives',
    cmp_3: 'Typos + -тся/-ться',
    cmp_4: 'Tab phrases + Enter Guard',
    v_yes: 'Yes',
    v_no: 'No',
    v_closed: 'Closed',
    v_tel: 'Telemetry',
    v_code: 'Breaks code',
    v_often: 'Frequent',
    v_dict: 'Dict only',
    v_rgb: 'Yes + OpenRGB',
  },
};

export function applyI18n(lang) {
  const dict = I18N[lang] || I18N.ru;
  document.documentElement.lang = lang;
  document.querySelectorAll('[data-i18n]').forEach((el) => {
    const k = el.dataset.i18n;
    if (dict[k]) el.textContent = dict[k];
  });
  const ed = document.getElementById('editor');
  if (ed && dict.ed_ph) ed.placeholder = dict.ed_ph;
}

let audioCtx = null;
export function playKeyClick(kind = 'normal') {
  try {
    const Ctx = window.AudioContext || window.webkitAudioContext;
    if (!Ctx) return;
    if (!audioCtx) audioCtx = new Ctx();
    if (audioCtx.state === 'suspended') audioCtx.resume();
    const now = audioCtx.currentTime;
    const osc = audioCtx.createOscillator();
    const gain = audioCtx.createGain();
    osc.connect(gain);
    gain.connect(audioCtx.destination);
    if (kind === 'fix') {
      osc.type = 'triangle';
      osc.frequency.setValueAtTime(520, now);
      osc.frequency.exponentialRampToValueAtTime(780, now + 0.055);
      gain.gain.setValueAtTime(0.06, now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.075);
      osc.start(now); osc.stop(now + 0.08);
    } else if (kind === 'guard') {
      osc.type = 'sawtooth';
      osc.frequency.setValueAtTime(160, now);
      osc.frequency.exponentialRampToValueAtTime(95, now + 0.11);
      gain.gain.setValueAtTime(0.08, now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.12);
      osc.start(now); osc.stop(now + 0.13);
    } else {
      osc.type = 'sine';
      osc.frequency.setValueAtTime(195 + Math.random() * 30, now);
      osc.frequency.exponentialRampToValueAtTime(68, now + 0.028);
      gain.gain.setValueAtTime(0.055, now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.032);
      osc.start(now); osc.stop(now + 0.035);
    }
  } catch { /* audio blocked before gesture */ }
}

const PIPELINE_DATA = {
  input: {
    ru: ['1. Перехват клавиши без задержки', 'В Windows Tolk ставит низкоуровневый хук WH_KEYBOARD_LL, но мгновенно замолкает в IDE (VS Code, PyCharm), терминалах и полях паролей. В браузере события идут в тот же Rust-код, скомпилированный в 402 КБ WebAssembly.', 'WH_KEYBOARD_LL -> skip(IDE | PasswordField | Shortcut) -> ring_buffer[64]'],
    en: ['1. Zero-lag keystroke capture', 'On Windows, Tolk hooks WH_KEYBOARD_LL while auto-pausing in IDEs (VS Code, PyCharm), terminals and password fields. In the browser, events feed the exact same 402 KB Rust WebAssembly binary.', 'WH_KEYBOARD_LL -> skip(IDE | PasswordField | Shortcut) -> ring_buffer[64]'],
  },
  layout: {
    ru: ['2. Двусторонняя нейро-раскладка EN <-> RU', 'Если набрано ghbdtn, движок проверяет английский словарь (45K) и не находит слова, зато транслитерация «привет» валидна в русском. Приоритет RU->EN ловит «пшерги -> github» ещё до автофикса. Итог: 99.6% EN->RU и 0.00% ложных на английском.', 'ghbdtn -> !en_valid && ru_valid("привет") => "привет"  |  пшерги -> "github"'],
    en: ['2. Bidirectional EN <-> RU neural layout', 'When ghbdtn is typed, Tolk checks the 45K English lexicon first (miss), then maps keys to Russian "привет" (hit). Priority RU->EN catches "пшерги -> github" before typo search. Result: 99.6% EN->RU recall and 0.00% English false positives.', 'ghbdtn -> !en_valid && ru_valid("привет") => "привет"  |  пшерги -> "github"'],
  },
  hash: {
    ru: ['3. Мгновенная проверка 1 458 258 словоформ', 'Русские падежи и сленг не лезут в обычный список из 50K слов. Tolk держит отсортированный массив 64-битных FNV-1a хешей всех 1.46M словоформ (OpenCorpora + IT/сленг/мат). Бинарный поиск занимает 300 наносекунд и даёт 0.00% ложных на сленге.', 'fnv1a64("деплойнуть") -> binary_search(1_458_258) -> VALID (skip autofix)'],
    en: ['3. Instant 1,458,258 wordform lookup', 'Russian morphology and slang overflow small dictionaries. Tolk packs a sorted 64-bit FNV-1a hash table of 1.46M inflected forms plus IT slang. Binary search finishes in 300 nanoseconds with 0.00% false positives on slang.', 'fnv1a64("деплойнуть") -> binary_search(1_458_258) -> VALID (skip autofix)'],
  },
  physics: {
    ru: ['4. Физика клавиатуры ЙЦУКЕН / QWERTY', 'Опечатки не случайны: палец цепляет соседа, меняет местами две буквы или залипает дважды. Кандидаты Edit-1 и Edit-2 взвешиваются по реальным координатам рядов [0.0, 0.35, 0.85] с бонусом для соседей r <= 1.38.', 'score = edit_bonus(adj:+1.7, swap:+1.5, fat:+1.4) + 1.0*RuCore + 0.55*RuPhrase'],
    en: ['4. JCUKEN / QWERTY keyboard physics', 'Typos follow finger geometry: adjacent slips, swaps, and double-taps. Edit-1 and Edit-2 candidates are weighted by staggered physical row coordinates [0.0, 0.35, 0.85] with bonuses for neighbors r <= 1.38.', 'score = edit_bonus(adj:+1.7, swap:+1.5, fat:+1.4) + 1.0*RuCore + 0.55*RuPhrase'],
  },
  neural: {
    ru: ['5. Квантованные INT8 SwiGLU + RoPE трансформеры', 'RuCore v3 (3.54 МБ, 8L SwiGLU+RoPE, val_bpc 1.75), RuPhrase v3 (15.8 МБ, 42K слов с ё) и EnCore v1 (545 КБ) крутятся без PyTorch и Node.js. Пер-строковое INT8 квантование, KV-кэш и проекция кандидатов дают 0.3 мс на CPU.', 'matvec_i8_avx2(hidden_state, W_cand[k]) -> log_prob(cand | context) in 0.3 ms'],
    en: ['5. Quantized INT8 SwiGLU + RoPE transformers', 'RuCore v3 (3.54 MB, 8L SwiGLU+RoPE, val_bpc 1.75), RuPhrase v3 (15.8 MB, 42K words with yo) and EnCore v1 (545 KB) run without PyTorch or Node.js. Per-row INT8 quantization, KV-caching and candidate projection achieve 0.3 ms on CPU.', 'matvec_i8_avx2(hidden_state, W_cand[k]) -> log_prob(cand | context) in 0.3 ms'],
  },
  context: {
    ru: ['6. Контекстная грамматика и Enter Guard', 'Даже если слово есть в словаре, RuPhrase проверяет пары: «все хорошо -> всё хорошо», «надо учится -> учиться», «одеть куртку -> надеть куртку». Перед Enter 4-килобайтный RuGuard удерживает секреты (PIN/API-ключи) и резкие сообщения.', 'Enter -> RuGuard(4KB INT8) >= 0.90 || secret_re ? HOLD (press 2x) : SEND'],
    en: ['6. Contextual grammar & Enter Guard', 'Even dictionary-valid words are checked in context: "все хорошо -> всё хорошо", "надо учится -> учиться", "одеть куртку -> надеть куртку". Before Enter, the 4 KB RuGuard intercepts leaked PINs/API keys and harsh messages.', 'Enter -> RuGuard(4KB INT8) >= 0.90 || secret_re ? HOLD (press 2x) : SEND'],
  },
};

let activeStage = 'input';
let getUiLang = () => 'ru';

function renderPipeDetail() {
  const el = document.getElementById('pipe-detail');
  if (!el) return;
  const lang = getUiLang();
  const [title, desc, code] = (PIPELINE_DATA[activeStage] || PIPELINE_DATA.input)[lang] || PIPELINE_DATA.input.ru;
  el.innerHTML = '';
  const h3 = document.createElement('h3'); h3.textContent = title;
  const p = document.createElement('p'); p.textContent = desc;
  const pre = document.createElement('pre'); pre.className = 'pipe-code'; pre.textContent = code;
  el.append(h3, p, pre);
}

export function initPipeline(langGetter) {
  getUiLang = langGetter;
  document.querySelectorAll('.pipe-node').forEach((btn) => {
    btn.addEventListener('click', () => {
      activeStage = btn.dataset.stage || 'input';
      document.querySelectorAll('.pipe-node').forEach((n) => n.classList.toggle('active', n === btn));
      renderPipeDetail();
    });
  });
  renderPipeDetail();
}

export function refreshPipeline() { renderPipeDetail(); }

export function highlightPipeline(stages) {
  const set = new Set(stages);
  document.querySelectorAll('.pipe-node').forEach((n) => {
    n.classList.toggle('lit', set.has(n.dataset.stage));
  });
}

// Interactive JCUKEN physical distance matrix (exact coordinates from Rust fixer.rs)
const PHYS_ROWS = ['йцукенгшщзхъ', 'фывапролджэ', 'ячсмитьбю'];
const PHYS_OFFSETS = [0.0, 0.35, 0.85];
const PHYS_COORDS = {};
PHYS_ROWS.forEach((row, r) => {
  [...row].forEach((ch, c) => { PHYS_COORDS[ch] = [c + PHYS_OFFSETS[r], r]; });
});

let activePhysKey = 'о';
const physEls = new Map();

function updatePhysicsFocus(ch) {
  activePhysKey = ch;
  const c0 = PHYS_COORDS[ch];
  if (!c0) return;
  const near = [];
  for (const [k, el] of physEls.entries()) {
    const c1 = PHYS_COORDS[k];
    const d = Math.hypot(c0[0] - c1[0], c0[1] - c1[1]);
    el.classList.toggle('center', k === ch);
    el.classList.toggle('near', k !== ch && d <= 1.38);
    if (k !== ch && d <= 1.38) near.push([k, d]);
  }
  near.sort((a, b) => a[1] - b[1]);
  const ro = document.getElementById('phys-readout');
  if (ro) {
    const list = near.map(([k, d]) => `${k}(${d.toFixed(2)})`).join(' ');
    ro.textContent = `«${ch}» -> ${list}`;
  }
}

export function initPhysicsLab() {
  const box = document.getElementById('phys-kb');
  if (!box) return;
  box.innerHTML = '';
  physEls.clear();
  PHYS_ROWS.forEach((row, r) => {
    const rowEl = document.createElement('div');
    rowEl.className = 'phys-row';
    rowEl.style.paddingLeft = `${Math.round(PHYS_OFFSETS[r] * 36)}px`;
    [...row].forEach((ch) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'phys-key';
      btn.textContent = ch;
      btn.addEventListener('mouseenter', () => updatePhysicsFocus(ch));
      btn.addEventListener('click', () => updatePhysicsFocus(ch));
      rowEl.appendChild(btn);
      physEls.set(ch, btn);
    });
    box.appendChild(rowEl);
  });
  updatePhysicsFocus(activePhysKey);
}

const DUEL_SPECS = [
  {
    id: 'yo', ru: 'всё vs все (ё-фикатор)', en: 'всё vs все (yo context)',
    a: { pre: 'у меня все ', word: 'хорошо', mode: 'post' },
    b: { pre: 'пришли все ', word: 'друзья', mode: 'post' },
  },
  {
    id: 'tsya', ru: '-тся / -ться (инфинитив)', en: '-тся / -ться (grammar)',
    a: { pre: 'надо ', word: 'учится', mode: 'ru' },
    b: { pre: 'он ', word: 'учится', mode: 'ru' },
  },
  {
    id: 'odet', ru: 'одеть vs надеть', en: 'одеть vs надеть (clothing)',
    a: { pre: 'надо одеть ', word: 'куртку', mode: 'post' },
    b: { pre: 'надо одеть ', word: 'ребёнка', mode: 'post' },
  },
  {
    id: 'kamp', ru: 'кампания vs компания', en: 'кампания vs компания',
    a: { pre: 'избирательная ', word: 'компания', mode: 'ru' },
    b: { pre: 'хорошая ', word: 'компания', mode: 'ru' },
  },
  {
    id: 'lay', ru: 'Раскладка EN <-> RU', en: 'Bidirectional EN <-> RU',
    a: { pre: '', word: 'ghbdtn', mode: 'layout_en' },
    b: { pre: 'открой ', word: 'пшерги', mode: 'layout_ru' },
  },
  {
    id: 'guard', ru: 'Enter Guard (секреты)', en: 'Enter Guard (secrets)',
    a: { pre: 'мой пин 4921', word: '', mode: 'guard' },
    b: { pre: 'встретимся завтра в 19:00', word: '', mode: 'guard' },
  },
];

function evalDuelSide(eng, side, lang) {
  if (!eng || !eng.ready) return { out: '...', fixed: false };
  if (side.mode === 'post') {
    const f = eng.checkPostPair(side.pre, side.word);
    if (f) return { out: f.newWord, fixed: true };
    const prev = side.pre.trim().split(/\s+/).pop() || '';
    return { out: `${prev} ${side.word} (${lang === 'en' ? 'kept' : 'без правки'})`, fixed: false };
  }
  if (side.mode === 'ru') {
    const f = eng.ruFindFix(side.pre, side.word);
    if (f) return { out: `${side.pre}${f.newWord}`, fixed: true };
    return { out: `${side.pre}${side.word} (${lang === 'en' ? 'kept' : 'без правки'})`, fixed: false };
  }
  if (side.mode === 'layout_en') {
    const f = eng.checkLayoutEnToRu(side.word);
    return f ? { out: f.newWord, fixed: true } : { out: side.word, fixed: false };
  }
  if (side.mode === 'layout_ru') {
    const f = eng.checkLayoutRuToEnPriority(side.word);
    return f ? { out: `${side.pre}${f.newWord}`, fixed: true } : { out: `${side.pre}${side.word}`, fixed: false };
  }
  const g = eng.checkGuard(side.pre);
  return g
    ? { out: `HOLD (${g.reason})`, fixed: true }
    : { out: lang === 'en' ? 'PASS (safe)' : 'PASS (безопасно)', fixed: false };
}

let lastDuelResults = null;

export function renderDuels(eng) {
  const grid = document.getElementById('duels-grid');
  if (!grid) return;
  const lang = getUiLang();
  grid.innerHTML = '';
  DUEL_SPECS.forEach((d, idx) => {
    const res = lastDuelResults?.[idx];
    const card = document.createElement('div');
    card.className = 'duel-card';
    const head = document.createElement('div');
    head.className = 'duel-card-head';
    head.innerHTML = `<span>${d[lang] || d.ru}</span><span class="mono dim">${res ? `${res.ms.toFixed(1)} ms` : 'WASM'}</span>`;
    const pair = document.createElement('div');
    pair.className = 'duel-pair';
    const mkSide = (spec, r) => {
      const box = document.createElement('div');
      box.className = 'duel-side';
      const inp = document.createElement('div');
      inp.className = 'duel-in';
      inp.textContent = `${spec.pre}${spec.word}`;
      const out = document.createElement('div');
      out.className = 'duel-out' + (r?.fixed ? ' fixed' : '');
      out.textContent = r ? `-> ${r.out}` : (lang === 'en' ? 'Click Run' : 'Нажми Прогнать');
      box.append(inp, out);
      return box;
    };
    pair.append(mkSide(d.a, res?.a), mkSide(d.b, res?.b));
    card.append(head, pair);
    grid.appendChild(card);
  });
}

export function runDuels(eng) {
  if (!eng || !eng.ready) return;
  const lang = getUiLang();
  const t0 = performance.now();
  lastDuelResults = DUEL_SPECS.map((d) => {
    const s0 = performance.now();
    const a = evalDuelSide(eng, d.a, lang);
    const b = evalDuelSide(eng, d.b, lang);
    return { a, b, ms: performance.now() - s0 };
  });
  const total = performance.now() - t0;
  renderDuels(eng);
  const el = document.getElementById('duels-time');
  if (el) {
    el.textContent = lang === 'en'
      ? `12 live WASM checks completed in ${total.toFixed(1)} ms`
      : `12 живых проверок WASM выполнены за ${total.toFixed(1)} мс`;
  }
}

const BENCH_ITEMS = [
  { ru: 'Перестановка букв (transposition)', en: 'Adjacent letter transposition', val: 99.0, txt: '99.0%', subRu: '198 / 200 · precision 99.5% (првиет -> привет)', subEn: '198 / 200 · 99.5% precision (првиет -> привет)', ok: true },
  { ru: 'Лишняя соседняя клавиша (extra_fat)', en: 'Adjacent fat-finger extra key', val: 97.5, txt: '97.5%', subRu: '195 / 200 · precision 98.5% (физика ЙЦУКЕН)', subEn: '195 / 200 · 98.5% precision (JCUKEN physics)', ok: true },
  { ru: 'Одиночные опечатки (800 тестов)', en: 'Single-edit human typos (800 cases)', val: 96.4, txt: '96.4% / 97.2%', subRu: '771 / 800 recall · 97.2% precision', subEn: '771 / 800 recall · 97.2% precision', ok: true },
  { ru: 'Все 1 000 опечаток (включая 2-edit)', en: 'All 1,000 typos (incl. hard 2-edit)', val: 94.9, txt: '94.9% / 96.1%', subRu: '949 / 1 000 recall · 96.1% prec · two_edit 89.0%', subEn: '949 / 1,000 recall · 96.1% prec · two_edit 89.0%', ok: false },
  { ru: 'Грамматика -тся / -ться (precision)', en: '-тся / -ться grammar precision', val: 100.0, txt: '100.0%', subRu: '70.4% recall · 0 ложных правок на 250 глаголах', subEn: '70.4% recall · 0 false edits on 250 verbs', ok: true },
  { ru: 'Авто-раскладка EN -> RU (ghbdtn)', en: 'Auto-layout EN -> RU (ghbdtn)', val: 100.0, txt: '100.0%', subRu: '250 / 250 · 0.00% ложных на английских словах', subEn: '250 / 250 · 0.00% false positives on English', ok: true },
  { ru: 'Защита сленга, IT и мата (0% FP)', en: 'Slang, IT terms & profanity safety', val: 100.0, txt: '0.00% FP', subRu: '0.00% сленг/IT · 10/10 реальный лог защищён', subEn: '0.00% slang/IT · 10/10 real-log protected', ok: true },
  { ru: 'Enter Guard (секреты, PIN, ключи)', en: 'Enter Guard (PINs, API keys)', val: 100.0, txt: '10 / 10', subRu: '4 КБ INT8 + локальный детектор секретов', subEn: '4 KB INT8 + local secret detector', ok: true },
];

export function initBenchmarks() {
  const box = document.getElementById('bench-bars');
  if (!box) return;
  const lang = getUiLang();
  box.innerHTML = '';
  BENCH_ITEMS.forEach((b) => {
    const item = document.createElement('div');
    item.className = 'b-item';
    const top = document.createElement('div');
    top.className = 'b-top';
    const name = document.createElement('span');
    name.textContent = lang === 'en' ? b.en : b.ru;
    const val = document.createElement('b');
    val.textContent = b.txt;
    top.append(name, val);
    const track = document.createElement('div');
    track.className = 'b-track';
    const fill = document.createElement('div');
    fill.className = 'b-fill' + (b.ok ? ' ok' : '');
    fill.style.width = `${b.val}%`;
    track.appendChild(fill);
    const sub = document.createElement('div');
    sub.className = 'b-sub';
    sub.textContent = lang === 'en' ? b.subEn : b.subRu;
    item.append(top, track, sub);
    box.appendChild(item);
  });
}
