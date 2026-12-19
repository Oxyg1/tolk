// Streamlined labs, RU/EN i18n, Web Audio synth, JCUKEN physics matrix & raw v1.2 benchmarks

export const I18N = {
  ru: {
    dl_win: 'Windows .exe',
    hero_h1: 'Локальная нейро-клавиатура для русского и английского',
    hero_sub: '4 INT8-нейросети в Rust WebAssembly · 0 байт на сервер. Начни печатать или выбери сценарий ниже.',
    ed_keys: 'Space: фикс · Tab: фраза · Enter: Guard',
    ed_ph: 'Попробуй: првиет ккак длеа / ghbdtn / надо учится / доброе (+Tab)',
    c_typo: 'Опечатки',
    c_lay: 'ghbdtn → привет',
    c_ctx: 'Контекст',
    c_tab: 'Фраза по Tab',
    c_guard: 'Enter Guard',
    c_gh: 'пшерги → github',
    c_sp: 'знае тгде → знает где',
    c_rc: 'кажддгй женщины',
    c_yo: 'всё vs все',
    c_en: 'English AI',
    btn_opts: 'Настройки',
    t_fix: 'Автофикс',
    t_eyo: 'ё-фикатор',
    t_gram: 'Грамматика',
    t_lay: 'Раскладка',
    t_snd: 'Звук',
    kb_title: 'Подсветка клавиш (как на OpenRGB)',
    km_top3: 'Топ-3',
    km_heat: 'Тепловая карта',
    ev_idle: 'Готов к вводу · нажми любой сценарий выше',
    xr_title: 'Внутри нейросети',
    xr_chars: 'Следующая буква',
    xr_words: 'Следующее слово',
    xr_duel: 'Последний выбор',
    lab_h2: 'Как это работает',
    tab_duels: 'Смысловые дуэли',
    tab_engine: 'Физика ЙЦУКЕН и движок',
    tab_bench: 'Тесты Windows',
    duels_sub: 'Оба слова есть в словаре. Только контекст нейросети решает, что исправить, а что не трогать.',
    duels_run: 'Прогнать в WASM',
    st_in: 'Ввод', st_lay: 'Раскладка', st_hash: '1.46M FNV-1a',
    st_phys: 'ЙЦУКЕН', st_nn: 'SwiGLU+RoPE', st_ctx: 'Контекст',
    phys_h: 'Матрица соседних клавиш ЙЦУКЕН',
    phys_note: 'Сдвиг рядов [0.0 / 0.35 / 0.85]. Соседи в радиусе r <= 1.38 получают физический приоритет.',
    bench_sub: 'Windows x64 (Ryzen 5 7500F AVX2) · отложенные выборки корпуса · подсказки за 1.2 мс.',
    mod_h3: '4 локальные INT8-модели (без Node.js)',
    th_mod: 'Модель', th_arch: 'Архитектура', th_sz: 'Вес',
    dl_h2: 'Tolk для всего Windows',
    dl_sub: 'Работает в Telegram, браузере и любых окнах. Портативный архив с AVX2 DLL, автопаузой в IDE и паролях, OpenRGB SDK. Без Python и Node.js.',
    dl_btn: 'Скачать для Windows (.zip)',
    dl_src: 'GitHub (MIT)',
  },
  en: {
    dl_win: 'Windows .exe',
    hero_h1: 'Local Russian + English neural keyboard',
    hero_sub: '4 INT8 Transformers in Rust WebAssembly · 0 bytes sent to any server. Type below or pick a scenario.',
    ed_keys: 'Space: fix · Tab: phrase · Enter: Guard',
    ed_ph: 'Try: првиет ккак длеа / ghbdtn / надо учится / доброе (+Tab)',
    c_typo: 'Typos',
    c_lay: 'ghbdtn → привет',
    c_ctx: 'Context',
    c_tab: 'Tab phrase',
    c_guard: 'Enter Guard',
    c_gh: 'пшерги → github',
    c_sp: 'знае тгде → знает где',
    c_rc: 'кажддгй женщины',
    c_yo: 'всё vs все',
    c_en: 'English AI',
    btn_opts: 'Options',
    t_fix: 'Autofix',
    t_eyo: 'Yo-fier',
    t_gram: 'Grammar',
    t_lay: 'Layout',
    t_snd: 'Sound',
    kb_title: 'Live key glow (mirrors OpenRGB SDK)',
    km_top3: 'Top-3',
    km_heat: 'Heatmap',
    ev_idle: 'Ready · click any scenario pill above or start typing',
    xr_title: 'Inside the neural net',
    xr_chars: 'Next character',
    xr_words: 'Next word',
    xr_duel: 'Last decision',
    lab_h2: 'How it works',
    tab_duels: 'Context duels',
    tab_engine: 'JCUKEN physics & engine',
    tab_bench: 'Windows tests',
    duels_sub: 'Both words are valid Russian. Only sentence context decides what to fix and what to leave untouched.',
    duels_run: 'Run in WASM',
    st_in: 'Input', st_lay: 'Layout', st_hash: '1.46M FNV-1a',
    st_phys: 'JCUKEN', st_nn: 'SwiGLU+RoPE', st_ctx: 'Context',
    phys_h: 'Interactive JCUKEN neighbor distance matrix',
    phys_note: 'Row stagger [0.0 / 0.35 / 0.85]. Physical neighbors within r <= 1.38 get priority bonuses.',
    bench_sub: 'Windows x64 (Ryzen 5 7500F AVX2) · held-out corpus slices · 1.2 ms suggestions.',
    mod_h3: '4 local INT8 models (zero Node.js)',
    th_mod: 'Model', th_arch: 'Architecture', th_sz: 'Size',
    dl_h2: 'Tolk system-wide on Windows',
    dl_sub: 'Works in Telegram, Chrome and every desktop app. Portable archive with AVX2 DLL, IDE & password auto-pause and OpenRGB SDK. No Python or Node.js.',
    dl_btn: 'Download for Windows (.zip)',
    dl_src: 'GitHub (MIT)',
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

export function initTabs() {
  const tabs = document.querySelectorAll('.lab-tab');
  tabs.forEach((btn) => {
    btn.addEventListener('click', () => {
      const target = btn.dataset.tab;
      tabs.forEach((t) => {
        const on = t === btn;
        t.classList.toggle('active', on);
        t.setAttribute('aria-selected', String(on));
      });
      document.querySelectorAll('.tab-panel').forEach((p) => {
        const show = p.id === `tab-${target}`;
        p.classList.toggle('active', show);
        p.hidden = !show;
      });
    });
  });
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
    osc.connect(gain); gain.connect(audioCtx.destination);
    if (kind === 'fix') {
      osc.type = 'triangle';
      osc.frequency.setValueAtTime(520, now);
      osc.frequency.exponentialRampToValueAtTime(780, now + 0.055);
      gain.gain.setValueAtTime(0.055, now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.075);
      osc.start(now); osc.stop(now + 0.08);
    } else if (kind === 'guard') {
      osc.type = 'sawtooth';
      osc.frequency.setValueAtTime(160, now);
      osc.frequency.exponentialRampToValueAtTime(95, now + 0.11);
      gain.gain.setValueAtTime(0.075, now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.12);
      osc.start(now); osc.stop(now + 0.13);
    } else {
      osc.type = 'sine';
      osc.frequency.setValueAtTime(195 + Math.random() * 25, now);
      osc.frequency.exponentialRampToValueAtTime(68, now + 0.028);
      gain.gain.setValueAtTime(0.05, now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.032);
      osc.start(now); osc.stop(now + 0.035);
    }
  } catch { /* audio blocked before gesture */ }
}

const PIPELINE_DATA = {
  input: {
    ru: ['1. Перехват клавиши без задержки', 'В Windows хук WH_KEYBOARD_LL сам замолкает в IDE, терминалах и полях паролей. В браузере события идут в тот же Rust-код (416 КБ WASM).', 'WH_KEYBOARD_LL -> skip(IDE | Password) -> ring_buffer[64]'],
    en: ['1. Zero-lag capture', 'On Windows, WH_KEYBOARD_LL auto-pauses in IDEs, terminals and password fields. In the browser, events feed the same 416 KB Rust WASM binary.', 'WH_KEYBOARD_LL -> skip(IDE | Password) -> ring_buffer[64]'],
  },
  layout: {
    ru: ['2. Двусторонняя нейро-раскладка', 'Проверяет английский словарь (45K), затем транслитерацию. Приоритет RU->EN ловит «пшерги -> github» до автофикса. Итог: 100% EN->RU и 0.00% EN FP.', 'ghbdtn -> !en_valid && ru_valid("привет")  |  пшерги -> "github"'],
    en: ['2. Bidirectional neural layout', 'Checks the 45K English lexicon first, then maps keys. Priority RU->EN catches "пшерги -> github" before typo search. Result: 100% EN->RU and 0.00% EN FP.', 'ghbdtn -> !en_valid && ru_valid("привет")  |  пшерги -> "github"'],
  },
  hash: {
    ru: ['3. 1 458 258 словоформ за 0.3 мкс', 'Отсортированный массив 64-битных FNV-1a хешей (OpenCorpora + IT/сленг/мат). Бинарный поиск даёт 0.00% ложных на сленге и IT-терминах.', 'fnv1a64("деплойнуть") -> binary_search(1_458_258) -> VALID'],
    en: ['3. 1,458,258 wordforms in 0.3 us', 'Sorted 64-bit FNV-1a hashes of Russian morphology plus IT slang. Binary search guarantees 0.00% false positives on slang and tech terms.', 'fnv1a64("деплойнуть") -> binary_search(1_458_258) -> VALID'],
  },
  physics: {
    ru: ['4. Физика ЙЦУКЕН и 2-edit поиск', 'Генерация Edit-1 + физический Edit-2 (swap+del1, fat+adj) по 115K частотному словарю с координатами рядов [0.0, 0.35, 0.85].', 'score = dot(weights, features[24])'],
    en: ['4. JCUKEN physics & 2-edit search', 'Edit-1 plus physical Edit-2 (swap+del1, fat+adj) across a 115K frequency lexicon using staggered key geometry [0.0, 0.35, 0.85].', 'score = dot(weights, features[24])'],
  },
  neural: {
    ru: ['5. INT8 SwiGLU + RoPE трансформеры', 'RuCore v3 (3.55M, val_bpc 1.75), RuPhrase v3 (42K с ё) и EnCore v1 работают без PyTorch и Node.js на AVX2 / WebAssembly.', 'matvec_i8_avx2(h, W_cand[k]) -> log_prob(cand | context)'],
    en: ['5. INT8 SwiGLU + RoPE transformers', 'RuCore v3 (3.55M, val_bpc 1.75), RuPhrase v3 (42K with yo) and EnCore v1 run without PyTorch or Node.js on AVX2 / WebAssembly.', 'matvec_i8_avx2(h, W_cand[k]) -> log_prob(cand | context)'],
  },
  context: {
    ru: ['6. Контекст и Enter Guard', 'Даже словарные слова проверяются по смыслу: всё/все, -тся/-ться, одеть/надеть. RuGuard проверяет тон сообщения. Отдельные правила распознают секреты.', 'Enter -> RuGuard(512 KiB) >= threshold || secret ? HOLD : SEND'],
    en: ['6. Context & Enter Guard', 'Dictionary-valid pairs are disambiguated in context: всё/все, -тся/-ться, одеть/надеть. RuGuard checks the tone. Separate rules detect secrets.', 'Enter -> RuGuard(512 KiB) >= threshold || secret ? HOLD : SEND'],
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
  document.querySelectorAll('.pipe-node').forEach((n) => n.classList.toggle('lit', set.has(n.dataset.stage)));
}

const PHYS_ROWS = ['йцукенгшщзхъ', 'фывапролджэ', 'ячсмитьбю'];
const PHYS_OFFSETS = [0.0, 0.35, 0.85];
const PHYS_COORDS = {};
PHYS_ROWS.forEach((row, r) => { [...row].forEach((ch, c) => { PHYS_COORDS[ch] = [c + PHYS_OFFSETS[r], r]; }); });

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
  if (ro) ro.textContent = `«${ch}» -> ${near.map(([k, d]) => `${k}(${d.toFixed(2)})`).join(' ')}`;
}

export function initPhysicsLab() {
  const box = document.getElementById('phys-kb');
  if (!box) return;
  box.innerHTML = '';
  physEls.clear();
  PHYS_ROWS.forEach((row, r) => {
    const rowEl = document.createElement('div');
    rowEl.className = 'phys-row';
    rowEl.style.paddingLeft = `${Math.round(PHYS_OFFSETS[r] * 34)}px`;
    [...row].forEach((ch) => {
      const btn = document.createElement('button');
      btn.type = 'button'; btn.className = 'phys-key'; btn.textContent = ch;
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
    ru: 'всё vs все (ё-фикатор)', en: 'всё vs все (yo context)',
    a: { pre: 'у меня все ', word: 'хорошо', mode: 'post' },
    b: { pre: 'пришли все ', word: 'друзья', mode: 'post' },
  },
  {
    ru: '-тся / -ться (инфинитив)', en: '-тся / -ться (verb form)',
    a: { pre: 'надо ', word: 'учится', mode: 'ru' },
    b: { pre: 'он ', word: 'учится', mode: 'ru' },
  },
  {
    ru: 'одеть vs надеть', en: 'одеть vs надеть (clothing)',
    a: { pre: 'надо одеть ', word: 'куртку', mode: 'post' },
    b: { pre: 'надо одеть ', word: 'ребёнка', mode: 'post' },
  },
  {
    ru: 'кампания vs компания', en: 'кампания vs компания',
    a: { pre: 'избирательная ', word: 'компания', mode: 'ru' },
    b: { pre: 'хорошая ', word: 'компания', mode: 'ru' },
  },
];

function evalDuelSide(eng, side, lang) {
  if (!eng || !eng.ready) return { out: '...', fixed: false };
  if (side.mode === 'post') {
    const f = eng.checkPostPair(side.pre, side.word);
    if (f) return { out: f.newWord, fixed: true };
    const prev = side.pre.trim().split(/\s+/).pop() || '';
    return { out: `${prev} ${side.word}`, fixed: false };
  }
  const f = eng.ruFindFix(side.pre, side.word);
  if (f) return { out: `${side.pre}${f.newWord}`, fixed: true };
  return { out: `${side.pre}${side.word}`, fixed: false };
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
      out.textContent = r ? `→ ${r.out}` : '…';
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
    return { a: evalDuelSide(eng, d.a, lang), b: evalDuelSide(eng, d.b, lang), ms: performance.now() - s0 };
  });
  renderDuels(eng);
  const el = document.getElementById('duels-time');
  if (el) el.textContent = `${(performance.now() - t0).toFixed(1)} ms`;
}

// Verified v1.6 Windows x64 benchmarks (bench_quality.py, bench_right_ctx.py, bench_space_shift.py, bench_double.py, mega_bench_v5.py)
const BENCH_ITEMS = [
  { ru: 'Опечатки + правый контекст (2 000)', en: 'Typos + right context (2,000)', val: 96.55, txt: '96.6% / 97.4%', subRu: '1 931/2 000 recall · +10 правок по следующему слову · 0 ухудшений', subEn: '1,931/2,000 recall · +10 right-context fixes · 0 regressions', ok: true },
  { ru: 'Сдвиг и разрыв пробела (600)', en: 'Shifted & split spaces (600)', val: 97.0, txt: '97.0% · 0% FP', subRu: 'влево 97.0% · вправо 99.5% · разрыв 94.5% · 0/2 052 FP', subEn: 'left 97.0% · right 99.5% · split 94.5% · 0/2,052 FP', ok: true },
  { ru: 'Склеенные пробелы (800)', en: 'Missing space (800)', val: 95.00, txt: '95.0% / 97.3%', subRu: '760/800 recall · 97.31% precision · работает и на пунктуации', subEn: '760/800 recall · 97.31% precision · works on punctuation too', ok: true },
  { ru: 'Сложные 2-edit, 8+ букв (1 600)', en: 'Hard nonadjacent 2-edit (1,600)', val: 83.69, txt: '83.7% / 92.2%', subRu: '1 339/1 600 · два пропуска: 64% → 76.0% (ошибок −51%)', subEn: '1,339/1,600 · double missing: 64% → 76.0% (errors −51%)', ok: true },
  { ru: 'Грамматика -тся / -ться', en: '-тся / -ться grammar', val: 91.5, txt: '91.5% / 100%', subRu: '194/212 контекст. recall · 0 ложных правок', subEn: '194/212 contextual recall · 0 false edits', ok: true },
  { ru: 'Контекст «всё / все» и Enter Guard', en: 'Context всё/все & Enter Guard', val: 80.4, txt: '72.0% · 80.4%', subRu: 'всё: 0/491 FP на мн.ч. · Guard: 80.4% recall / 0.00% FP', subEn: 'всё: 0/491 plural FP · Guard: 80.4% recall / 0.00% FP', ok: true },
  { ru: 'Раскладка EN → RU и чистый текст', en: 'EN → RU layout & clean text', val: 100.0, txt: '100% · 0.00% FP', subRu: '250/250 EN→RU · 0/2 990 ложных · подсказки 1.2 мс', subEn: '250/250 EN→RU · 0/2,990 false edits · 1.2 ms hints', ok: true },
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
    const name = document.createElement('span'); name.textContent = lang === 'en' ? b.en : b.ru;
    const val = document.createElement('b'); val.textContent = b.txt;
    top.append(name, val);
    const track = document.createElement('div'); track.className = 'b-track';
    const fill = document.createElement('div'); fill.className = 'b-fill' + (b.ok ? ' ok' : ''); fill.style.width = `${b.val}%`;
    track.appendChild(fill);
    const sub = document.createElement('div'); sub.className = 'b-sub'; sub.textContent = lang === 'en' ? b.subEn : b.subRu;
    item.append(top, track, sub);
    box.appendChild(item);
  });
}
