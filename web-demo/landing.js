import { TolkWasmEngine, isRuChar } from './engine.js';

const $ = (id) => document.getElementById(id);
const cv = $('c');
const g = cv.getContext('2d');
const inp = $('in');
const dot = $('dot');
const autoBtn = $('auto');
const tabBtn = $('tab-btn');
const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;

const RU = ['йцукенгшщзхъ', 'фывапролджэ', 'ячсмитьбю'];
const EN = ["qwertyuiop[]", "asdfghjkl;'", "zxcvbnm,."];
const keys = {};
const list = [];

// 60% mechanical layout in logical units (width = 15.2u, height = 3.8u)
// Left column x=0.1..1.45 holds TAB; rows stagger cleanly; right side holds ENTER.
RU.forEach((row, r) => {
  const xOff = [1.75, 2.08, 2.55][r];
  [...row].forEach((ch, i) => {
    const k = { ch, en: EN[r][i], x: xOff + i + 0.48, y: 1.04 + r * 1.02, heat: 0, to: 0, pct: 0, press: 0 };
    list.push(k);
    keys[ch] = keys[k.en] = k;
  });
});
keys['ё'] = keys['е'];

const TAB_KEY = { x: 0.22, y: 0.60, w: 1.38, h: 0.88 };
const ENTER_KEY = { x: 13.38, y: 1.62, w: 1.56, h: 0.88 };
const GRID_W = 15.22;
const GRID_H = 4.24;
const N = 80;

const eng = new TolkWasmEngine();
let nextChars = [];
let trace = null;
let fromTrace = null;
let morph = 1;
let sug = '';
let undoVal = null;
let held = false;
let guardFlash = 0;
let tabLit = 0;
let run = 0;

function phase(i, text) {
  [...$('steps').children].forEach((li, j) => li.classList.toggle('on', i === j));
  $('why').textContent = text;
}

function makePath(word) {
  const pts = [...word.toLowerCase()].map((ch) => keys[ch]).filter(Boolean);
  if (!pts.length) return null;
  if (pts.length === 1) return Array.from({ length: N }, () => [pts[0].x, pts[0].y]);
  const d = [0];
  for (let i = 1; i < pts.length; i++) {
    d[i] = d[i - 1] + Math.hypot(pts[i].x - pts[i - 1].x, pts[i].y - pts[i - 1].y);
  }
  const total = d[d.length - 1];
  return Array.from({ length: N }, (_, n) => {
    const s = (total * n) / (N - 1);
    let i = 1;
    while (i < pts.length - 1 && d[i] < s) i++;
    const a = pts[i - 1];
    const b = pts[i];
    const span = d[i] - d[i - 1];
    const f = span > 1e-6 ? (s - d[i - 1]) / span : 0;
    return [a.x + (b.x - a.x) * f, a.y + (b.y - a.y) * f];
  });
}

function detectLang(s) {
  return /[а-яё]/i.test(s) ? 'ru' : 'en';
}

function renderBars(el, items, emptyMsg) {
  if (!items || !items.length) {
    if (emptyMsg) el.innerHTML = `<p class="muted-note">${emptyMsg}</p>`;
    return;
  }
  el.replaceChildren(
    ...items.slice(0, 4).map(([w, p]) => {
      const r = document.createElement('div');
      r.className = 'prob-row';
      const a = document.createElement('span');
      a.className = 'word';
      a.textContent = w;
      const b = document.createElement('span');
      b.className = 'bar-fill';
      b.style.transform = `scaleX(${Math.max(0.03, Math.min(1, p))})`;
      const c = document.createElement('span');
      c.className = 'pct';
      c.textContent = Math.round(p * 100) + '%';
      r.append(a, b, c);
      return r;
    })
  );
}

function look() {
  if (!eng.ready) return;
  const line = inp.value;
  const word = (line.match(/\S*$/) || [''])[0];
  if (word) {
    trace = makePath(word);
    fromTrace = null;
    morph = 1;
    const lastK = keys[word.slice(-1).toLowerCase()];
    if (lastK) lastK.press = 1;
  }
  const lng = detectLang(line);
  const info = line ? eng.inspectNext(line, lng) : null;
  nextChars = ((info && info.chars) || []).filter(([ch]) => keys[ch]).slice(0, 5);
  list.forEach((k) => { k.to = 0; k.pct = 0; });
  nextChars.forEach(([ch, p], idx) => {
    keys[ch].to = Math.sqrt(p);
    if (idx < 3) keys[ch].pct = Math.round(p * 100);
  });
  const words = (info && info.words) || [];
  renderBars($('next'), words, 'Ожидаю ввод...');
  const comp = line ? eng.complete(line, word, lng) : null;
  sug = comp && comp.offering ? comp.suggestion : '';
  tabBtn.hidden = !sug;
  if (sug) tabBtn.textContent = `Tab: ${sug}`;
  if (sug && line.endsWith(' ')) {
    phase(3, `Предлагает «${sug}». Нажмите Tab или кнопку, чтобы вставить.`);
  }
}

function fix() {
  const line = inp.value.slice(0, -1);
  const w = (line.match(/\S*$/) || [''])[0];
  if (!w) return;
  const before = line.slice(0, -w.length);
  const hasRu = [...w].some(isRuChar);
  const t0 = performance.now();
  const insp = hasRu ? eng.inspectFix(before, w) : null;
  const r =
    (!hasRu && eng.checkLayoutEnToRu(w)) ||
    (hasRu && eng.checkLayoutRuToEnPriority(w)) ||
    (hasRu && eng.checkPostPair(before, w)) ||
    (hasRu && eng.ruFixSpacePair(before, null, w)) ||
    (hasRu && eng.ruRecheckPrev(before, null, w)) ||
    (hasRu ? eng.ruFindFix(before, w) : eng.enFindFix(before, w));
  const ms = performance.now() - t0;

  let cands = ((insp && insp.cands) || []).map((c) => [c.w, c.prob]);
  if (r && r.newWord !== r.oldWord) {
    undoVal = inp.value;
    inp.value = line.slice(0, line.length - r.oldWord.length) + r.newWord + ' ';
    fromTrace = makePath(r.oldWord);
    trace = makePath(r.newWord);
    morph = calm ? 1 : 0;
    if (!cands.some((c) => c[0] === r.newWord)) {
      cands.unshift([r.newWord, r.conf ? r.conf / 100 : 0.98]);
    }
    cands.sort((a, b) => (b[0] === r.newWord) - (a[0] === r.newWord));
    renderBars($('cand'), cands);
    phase(2, `Исправлено: «${r.oldWord}» -> «${r.newWord}» (${ms.toFixed(1)} мс). Backspace откатит правку.`);
  } else {
    if (cands.length) renderBars($('cand'), cands);
    else $('cand').innerHTML = '<p class="muted-note">Опечаток не найдено, слово написано верно.</p>';
    phase(1, `«${w}» проверено за ${ms.toFixed(1)} мс. Опечаток нет.`);
  }
}

function typed() {
  held = false;
  undoVal = null;
  if (inp.value.endsWith(' ')) {
    fix();
  } else if (inp.value) {
    phase(0, 'Читает буквы: дуги показывают топ-5 вероятных следующих клавиш.');
  }
  look();
}

function acceptTab() {
  if (!sug) return;
  const word = sug;
  inp.value += word + ' ';
  trace = makePath(word);
  fromTrace = null;
  morph = 1;
  tabLit = 1;
  sug = '';
  tabBtn.hidden = true;
  phase(3, `Вставлено по Tab: «${word}».`);
  look();
}

function handleEnter() {
  if (!inp.value.trim()) return;
  const bad = eng.checkGuard(inp.value);
  if (bad && !held) {
    held = true;
    guardFlash = 1;
    phase(2, `Enter Guard удержал отправку (${bad.reason}). Нажмите Enter еще раз, если точно нужно отправить.`);
    return;
  }
  phase(3, 'Сообщение отправлено локально. Контекст очищен.');
  inp.value = '';
  held = false;
  trace = null;
  fromTrace = null;
  eng.resetAmbig();
  look();
}

function drawSpecialKey(box, u, label, sub, fill, stroke, textCol, glowCol, glowAmt) {
  g.save();
  if (glowAmt > 0.04) {
    g.shadowColor = glowCol;
    g.shadowBlur = 22 * glowAmt;
  }
  g.fillStyle = fill;
  g.strokeStyle = stroke;
  g.lineWidth = Math.max(1, u * 0.022);
  g.beginPath();
  g.roundRect(box.x * u, box.y * u, box.w * u, box.h * u, u * 0.16);
  g.fill();
  g.stroke();
  g.shadowBlur = 0;
  g.fillStyle = textCol;
  g.textAlign = 'center';
  g.textBaseline = 'middle';
  g.font = `700 ${u * 0.22}px 'JetBrains Mono', monospace`;
  g.fillText(label, (box.x + box.w / 2) * u, (box.y + box.h * (sub ? 0.42 : 0.52)) * u);
  if (sub) {
    g.font = `500 ${u * 0.14}px 'Golos Text', sans-serif`;
    g.fillText(sub, (box.x + box.w / 2) * u, (box.y + box.h * 0.72) * u);
  }
  g.restore();
}

function draw(now) {
  const W = cv.clientWidth || 960;
  const u = W / GRID_W;
  const H = Math.round(u * GRID_H);
  const dpr = Math.min(devicePixelRatio || 1, 2);
  if (cv.width !== Math.round(W * dpr) || cv.height !== Math.round(H * dpr)) {
    cv.width = Math.round(W * dpr);
    cv.height = Math.round(H * dpr);
    cv.style.height = H + 'px';
  }
  g.setTransform(dpr, 0, 0, dpr, 0, 0);
  g.clearRect(0, 0, W, H);

  // Subtle top studio ambient vignette
  const bg = g.createRadialGradient(W * 0.5, 0, 0, W * 0.5, H * 0.6, W * 0.65);
  bg.addColorStop(0, 'rgba(244, 86, 47, 0.06)');
  bg.addColorStop(1, 'rgba(18, 14, 12, 0)');
  g.fillStyle = bg;
  g.fillRect(0, 0, W, H);

  // Physical TAB & ENTER keys
  const tabOn = sug ? 1 : tabLit;
  tabLit *= 0.92;
  drawSpecialKey(
    TAB_KEY, u, 'TAB', sug ? 'вставить' : '',
    tabOn > 0.1 ? `rgba(52, 211, 153, ${0.18 + 0.68 * tabOn})` : '#1d1714',
    tabOn > 0.1 ? '#34d399' : '#352b25',
    tabOn > 0.45 ? '#120e0c' : (tabOn > 0.1 ? '#6ee7b7' : '#8c7f74'),
    '#34d399', tabOn
  );
  const entOn = held ? (0.65 + 0.35 * Math.abs(Math.sin(now / 180))) : guardFlash;
  if (!held) guardFlash = Math.max(0, guardFlash - 0.025);
  drawSpecialKey(
    ENTER_KEY, u, 'ENTER ⏎', held ? 'удержан' : '',
    entOn > 0.08 ? `rgba(244, 86, 47, ${0.22 + 0.72 * entOn})` : '#1d1714',
    entOn > 0.08 ? '#ff7c57' : '#352b25',
    entOn > 0.45 ? '#120e0c' : (entOn > 0.08 ? '#ffd2c4' : '#8c7f74'),
    '#f4562f', entOn
  );

  // 33 alphanumeric keys (hardware anodized caps)
  for (const k of list) {
    k.heat += (k.to - k.heat) * (calm ? 1 : 0.15);
    k.press *= 0.86;
    const h = Math.min(1, Math.max(k.heat, k.press * 0.75));
    const kx = (k.x - 0.45) * u;
    const ky = (k.y - 0.45) * u + k.press * u * 0.04;
    const ks = u * 0.90;
    if (h > 0.14) {
      g.shadowColor = '#f4562f';
      g.shadowBlur = 16 * h;
    }
    g.fillStyle = '#1f1916';
    g.strokeStyle = h > 0.15 ? `rgba(244, 86, 47, ${0.35 + 0.65 * h})` : '#332a24';
    g.lineWidth = Math.max(1, u * 0.02);
    g.beginPath();
    g.roundRect(kx, ky, ks, ks, u * 0.16);
    g.fill();
    if (h > 0.02) {
      g.save();
      g.globalAlpha = Math.min(0.95, h * 0.92);
      g.fillStyle = '#f4562f';
      g.fill();
      g.restore();
    }
    g.stroke();
    g.shadowBlur = 0;

    g.textAlign = 'center';
    g.textBaseline = 'middle';
    g.fillStyle = h > 0.52 ? '#14100e' : '#f2ede6';
    g.font = `600 ${u * 0.33}px 'Golos Text', sans-serif`;
    g.fillText(k.ch, k.x * u, k.y * u - u * 0.03 + k.press * u * 0.04);

    g.fillStyle = h > 0.52 ? 'rgba(20,16,14,0.68)' : '#7f7368';
    g.font = `500 ${u * 0.155}px 'JetBrains Mono', monospace`;
    g.fillText(k.en, (k.x + 0.25) * u, (k.y + 0.28) * u + k.press * u * 0.04);

    if (k.pct >= 4) {
      g.fillStyle = h > 0.52 ? '#14100e' : '#ffab91';
      g.font = `600 ${u * 0.14}px 'JetBrains Mono', monospace`;
      g.fillText(k.pct + '%', (k.x - 0.19) * u, (k.y - 0.27) * u);
    }
  }

  // Real probability arcs from last pressed key -> top-5 predicted next keys
  const trimmed = inp.value.trimEnd();
  const lastKey = keys[trimmed.slice(-1).toLowerCase()];
  if (lastKey && nextChars.length) {
    for (const [ch, p] of nextChars) {
      const target = keys[ch];
      if (!target) continue;
      const a = [lastKey.x * u, lastKey.y * u];
      const b = [target.x * u, target.y * u];
      const lift = u * (0.65 + 0.55 * p);
      const mid = [(a[0] + b[0]) / 2, Math.min(a[1], b[1]) - lift];
      g.save();
      g.strokeStyle = '#ff9a73';
      g.lineWidth = Math.max(1.2, 1.1 + p * u * 0.15);
      g.globalAlpha = 0.28 + 0.62 * Math.sqrt(p);
      g.beginPath();
      g.moveTo(a[0], a[1]);
      g.quadraticCurveTo(mid[0], mid[1], b[0], b[1]);
      g.stroke();
      g.restore();
      if (!calm) {
        for (let i = 0; i < 3; i++) {
          const s = (now / 1150 + i / 3) % 1;
          const qx = (1 - s) ** 2 * a[0] + 2 * (1 - s) * s * mid[0] + s ** 2 * b[0];
          const qy = (1 - s) ** 2 * a[1] + 2 * (1 - s) * s * mid[1] + s ** 2 * b[1];
          g.fillStyle = '#fff5ee';
          g.beginPath();
          g.arc(qx, qy, 1.2 + p * 3.8, 0, Math.PI * 2);
          g.fill();
        }
      }
    }
  }

  // Real word key-path trace + live morph on autofix
  if (trace) {
    morph = Math.min(1, morph + 0.026);
    const e = 1 - Math.pow(1 - morph, 3);
    const strokePath = (pts, col, lw, dash = []) => {
      g.save();
      g.strokeStyle = col;
      g.lineWidth = lw;
      g.lineJoin = 'round';
      g.lineCap = 'round';
      g.setLineDash(dash);
      g.beginPath();
      pts.forEach(([x, y], i) => g[i ? 'lineTo' : 'moveTo'](x * u, y * u));
      g.stroke();
      g.restore();
    };
    if (fromTrace) strokePath(fromTrace, 'rgba(244, 86, 47, 0.72)', Math.max(1.6, u * 0.036), [5, 7]);
    const livePts = fromTrace
      ? trace.map((p, i) => [fromTrace[i][0] + (p[0] - fromTrace[i][0]) * e, fromTrace[i][1] + (p[1] - fromTrace[i][1]) * e])
      : trace;
    strokePath(livePts, fromTrace ? '#34d399' : '#f2ede6', Math.max(2.2, u * 0.075));
  }

  // Enter Guard alert border pulse
  if (entOn > 0.05) {
    g.save();
    g.strokeStyle = '#f4562f';
    g.lineWidth = Math.max(3, u * 0.09);
    g.globalAlpha = Math.min(0.95, entOn);
    g.strokeRect(2, 2, W - 4, H - 4);
    g.restore();
  }
  requestAnimationFrame(draw);
}

const wait = (ms) => new Promise((r) => setTimeout(r, ms));
function stopDemo() {
  run++;
  autoBtn.textContent = 'Автодемо';
}

async function playLine(rawLine, me) {
  const line = rawLine.replace(/\\t/g, '\t').replace(/\\n/g, '\n');
  inp.value = '';
  held = false;
  undoVal = null;
  trace = null;
  fromTrace = null;
  eng.resetAmbig();
  look();
  for (const ch of line) {
    if (me !== run) return;
    if (ch === '\t') {
      await wait(1100);
      if (me === run) acceptTab();
    } else if (ch === '\n') {
      await wait(950);
      if (me === run) handleEnter();
    } else {
      inp.value += ch;
      typed();
    }
    await wait(ch === ' ' ? 1350 : 120);
  }
  await wait(2200);
}

async function demo() {
  const me = ++run;
  autoBtn.textContent = 'Пауза';
  const script = [
    'ghbdtn rfr ltkf ',
    'это препятвсия ',
    'он не знае тгде ',
    'одеть куртку ',
    'доброе \t',
    'ключ sk-proj-DEMO123456789012\n',
  ];
  while (me === run) {
    for (const line of script) {
      await playLine(line, me);
      if (me !== run) return;
    }
  }
}

// Benchmark ledger switch (Tolk Pro v5 Q6 vs Standard v3)
const BENCH = {
  pro: {
    big: '97.70%',
    bigLabel: 'Точность с правым контекстом на 2 000 пар (97.99% precision, 0 вреда).',
    rows: {
      m_3000: '96.43% / 96.95%',
      m_double: '88.56% / 93.04%',
      m_space: '96.0% (0 / 2 052 FP)',
      m_merged: '95.88% / 97.46%',
      m_tab: 'KSR 12.62% (57.7% accept)',
      m_lat: '1.26 мс (p50) / 2.71 мс (p95)',
      m_size: '17.7 МБ Q6-QAT (NRP3, −24%)',
      m_unk: '0.000% <UNK> (24K BPE)',
    },
  },
  std: {
    big: '96.55%',
    bigLabel: 'Точность с правым контекстом на 2 000 пар (базовая сборка без Pro-пакета).',
    rows: {
      m_3000: '95.30% / 96.75%',
      m_double: '86.81% / 92.17%',
      m_space: '96.0% (0 / 2 052 FP)',
      m_merged: '96.00% / 97.96%',
      m_tab: 'KSR 8.83% (26.5% accept)',
      m_lat: '1.23 мс (p50)',
      m_size: '15.8 МБ INT8 (в базовом архиве)',
      m_unk: '42K слов + RuCore 3.5M',
    },
  },
};

document.querySelectorAll('[data-bench]').forEach((btn) => {
  btn.addEventListener('click', () => {
    const d = BENCH[btn.dataset.bench];
    if (!d) return;
    document.querySelectorAll('[data-bench]').forEach((b) => {
      b.classList.toggle('active', b === btn);
      b.setAttribute('aria-pressed', String(b === btn));
    });
    $('big-proof').textContent = d.big;
    $('big-proof-label').textContent = d.bigLabel;
    for (const [k, val] of Object.entries(d.rows)) {
      const el = $(k);
      if (el) el.textContent = val;
    }
  });
});

const INSTALL_CMDS = {
  zip: 'Скачайте Tolk-Windows-x64.zip и запустите Tolk\\Tolk.exe',
  winget: 'winget install Oxyg1.Tolk',
  scoop: 'scoop bucket add tolk https://github.com/Oxyg1/tolk && scoop install tolk',
};
document.querySelectorAll('[data-inst]').forEach((btn) => {
  btn.addEventListener('click', () => {
    document.querySelectorAll('[data-inst]').forEach((b) => {
      b.classList.toggle('active', b === btn);
      b.setAttribute('aria-selected', String(b === btn));
    });
    $('inst-cmd').textContent = INSTALL_CMDS[btn.dataset.inst] || '';
  });
});
document.querySelectorAll('[data-copy]').forEach((btn) => {
  btn.addEventListener('click', async () => {
    const target = $(btn.dataset.copy);
    if (!target) return;
    try {
      await navigator.clipboard.writeText(target.textContent.trim());
      const prev = btn.textContent;
      btn.textContent = 'Скопировано';
      btn.classList.add('ok');
      setTimeout(() => { btn.textContent = prev; btn.classList.remove('ok'); }, 1600);
    } catch (_) {}
  });
});

if (!calm && 'IntersectionObserver' in window) {
  const io = new IntersectionObserver((entries) => {
    entries.forEach((e) => {
      if (e.isIntersecting) { e.target.classList.remove('pending'); io.unobserve(e.target); }
    });
  }, { threshold: 0.12 });
  document.querySelectorAll('.reveal').forEach((el) => { el.classList.add('pending'); io.observe(el); });
}

document.querySelectorAll('[data-try]').forEach((btn) => {
  btn.addEventListener('click', async () => {
    if (!eng.ready) return;
    const me = ++run;
    autoBtn.textContent = 'Автодемо';
    inp.focus();
    await playLine(btn.dataset.try, me);
  });
});

inp.onpointerdown = stopDemo;
inp.oninput = () => { $('st').textContent = 'Вычисления идут локально в браузере (0 байт в сеть)'; typed(); };
inp.onkeydown = (e) => {
  stopDemo();
  if (e.key === 'Tab' && sug && !e.shiftKey) {
    e.preventDefault();
    acceptTab();
  } else if (e.key === 'Enter') {
    e.preventDefault();
    handleEnter();
  } else if (e.key === 'Backspace' && undoVal) {
    e.preventDefault();
    inp.value = undoVal;
    undoVal = null;
    fromTrace = null;
    look();
    phase(1, 'Вернул ваш исходный вариант.');
  }
};
tabBtn.onclick = () => { stopDemo(); acceptTab(); inp.focus(); };
autoBtn.onclick = () => {
  if (!eng.ready) return;
  if (autoBtn.textContent === 'Пауза') stopDemo();
  else demo();
};

await document.fonts.load('600 18px "Golos Text"', 'йцукен').catch(() => {});
requestAnimationFrame(draw);
try {
  await eng.init(
    (p, label) => { $('st').textContent = p < 100 ? `${label} ${p}%` : label; },
    (tag, state) => {
      if (tag === 'ruphrase' && state === 'ready') {
        dot.classList.add('ready');
        inp.disabled = false;
        autoBtn.disabled = false;
        document.querySelectorAll('[data-try]').forEach((b) => (b.disabled = false));
        $('st').textContent = '4 нейросети активны · 0 Б в сеть';
        if (!calm) demo();
      }
      if (tag === 'ruphrase' && state === 'err') {
        dot.classList.add('err');
        $('st').textContent = 'Не загрузилась фразовая модель. Обновите страницу.';
      }
    }
  );
} catch (e) {
  dot.classList.add('err');
  $('st').textContent = 'Движок не загрузился. Откройте страницу через HTTP-сервер. ' + e.message;
}
