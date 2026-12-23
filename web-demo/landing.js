import { TolkWasmEngine } from './engine.js';

const $ = (id) => document.getElementById(id);
const cv = $('c');
const ctx = cv.getContext('2d');
const inp = $('in');
const dot = $('dot');
const autoBtn = $('auto');
const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;

const KB = ['йцукенгшщзхъ', 'фывапролджэ', 'ячсмитьбю'];
const EN = "qwertyuiop[]asdfghjkl;'zxcvbnm,.";
const ABC = 'абвгдежзиклмнопрстуфхцчшэюя';

let W = 800, H = 480;
let keys = {}, probs = [], comets = [], cards = [], cardsAt = 0;
let letters = ['T', 'o', 'l', 'k'], was = '', wordAt = 0, energy = 0, turn = 0;

const ease = (t) => 1 - Math.pow(1 - Math.max(0, Math.min(1, t)), 3);
const now = () => performance.now();

function phase(i, text) {
  [...$('steps').children].forEach((li, j) => li.classList.toggle('on', i === j));
  $('why').textContent = text;
}

function layout() {
  const d = Math.min(devicePixelRatio || 1, 2);
  W = cv.clientWidth || 800;
  H = cv.clientHeight || 480;
  cv.width = W * d;
  cv.height = H * d;
  ctx.setTransform(d, 0, 0, d, 0, 0);
  keys = {};
  const s = Math.min(44, (W - 24) / 12.6);
  KB.forEach((row, j) => {
    [...row].forEach((ch, i) => {
      keys[ch] = {
        x: W / 2 + (i - (row.length - 1) / 2) * s,
        y: H - s * (2.6 - j) - 10,
        s: s - 5,
        f: 0,
        h: 0,
      };
    });
  });
}

function show(text, fixedFrom) {
  was = fixedFrom || '';
  letters = [...(text || 'Tolk')];
  wordAt = now();
}

function deal(list, win) {
  cards = list.slice(0, W < 600 ? 2 : 3).map(([w, p]) => ({ w, p, win: w === win }));
  cardsAt = now();
}

function fire(ch) {
  const k = keys[ch] || keys[[...KB.join('')][EN.indexOf(ch)]];
  if (!k) return;
  k.f = 1;
  energy = 1;
  if (!calm) comets.push({ k, t: 0, bend: (Math.random() - 0.5) * W * 0.48 });
}

function bez(a, b, c, d, t) {
  const u = 1 - t;
  return u * u * u * a + 3 * u * u * t * b + 3 * u * t * t * c + t * t * t * d;
}

function roundBox(l, t, w, h, r, fill, stroke) {
  ctx.beginPath();
  ctx.roundRect(l, t, w, h, r);
  ctx.fillStyle = fill;
  ctx.fill();
  if (stroke) {
    ctx.strokeStyle = stroke;
    ctx.lineWidth = 1.4;
    ctx.stroke();
  }
}

function draw(time) {
  if (!keys['й']) return requestAnimationFrame(draw);
  const T = now();
  const wy = H * 0.185;
  const top = keys['й'].y - keys['й'].s / 2 - 28;
  const t = calm ? 0 : time / 1000;

  ctx.clearRect(0, 0, W, H);
  energy *= 0.975;

  const g = ctx.createRadialGradient(W / 2, wy, 0, W / 2, wy, W * 0.48);
  g.addColorStop(0, `rgba(244,86,47,${0.14 + energy * 0.12})`);
  g.addColorStop(1, 'rgba(244,86,47,0)');
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, W, H);

  ctx.globalCompositeOperation = 'lighter';
  ctx.lineWidth = 1.15;
  for (let i = 0; i < 32; i++) {
    const u = i / 31;
    const a = Math.sin(t * 0.7 + i * 0.37);
    const b = Math.cos(t * 0.5 + i * 0.23);
    ctx.strokeStyle = `hsla(${10 + u * 28},88%,58%,${0.06 + energy * 0.12})`;
    ctx.beginPath();
    ctx.moveTo(W * (0.08 + u * 0.84), top);
    ctx.bezierCurveTo(W * (u + a * 0.2), H * 0.54, W * (1 - u + b * 0.2), H * 0.4, W / 2 + (u - 0.5) * W * 0.44, wy + 44);
    ctx.stroke();
  }
  comets = comets.filter((c) => c.t < 1);
  for (const c of comets) {
    c.t += 0.036;
    for (let i = 0; i < 12; i++) {
      const q = c.t - i * 0.014;
      if (q < 0) break;
      ctx.fillStyle = `rgba(255,${190 - i * 9},120,${(1 - i / 12) * 0.75})`;
      ctx.beginPath();
      ctx.arc(bez(c.k.x, c.k.x + c.bend, W / 2 - c.bend, W / 2, q), bez(c.k.y, H * 0.54, H * 0.42, wy + 42, q), 3.6 - i * 0.22, 0, 7);
      ctx.fill();
    }
  }
  ctx.globalCompositeOperation = 'source-over';
  ctx.textBaseline = 'middle';

  let f = Math.min(78, W * 0.125);
  ctx.font = `800 ${f}px Unbounded,sans-serif`;
  f *= Math.min(1, (W - 36) / Math.max(1, ctx.measureText(letters.join('')).width));
  ctx.font = `800 ${f}px Unbounded,sans-serif`;
  let px = W / 2 - ctx.measureText(letters.join('')).width / 2;
  ctx.textAlign = 'left';
  letters.forEach((ch, i) => {
    const age = T - wordAt - i * 70;
    const w = ctx.measureText(ch).width;
    const changed = was && was[i] !== ch;
    const rolling = was && !calm && age < 340;
    const out = rolling && ch !== ' ' ? (age < 0 ? was[i] || '' : ABC[((T / 55 + i * 7) | 0) % ABC.length]) : ch;
    ctx.shadowColor = changed ? '#4ade80' : '#f4562f';
    ctx.shadowBlur = changed ? 22 : 12;
    ctx.fillStyle = changed && !rolling ? '#86efac' : '#f7f1e9';
    ctx.fillText(out, px, wy);
    px += w;
  });
  ctx.shadowBlur = 0;
  ctx.textAlign = 'center';

  const n = cards.length;
  const cw = Math.min(206, (W - 28 - (n - 1) * 10) / Math.max(1, n));
  const cy = Math.min(H * 0.36, top - 90);
  cards.forEach((c, i) => {
    const a = calm ? 1 : ease((T - cardsAt - i * 120) / 420);
    const l = W / 2 - (n * cw + (n - 1) * 10) / 2 + i * (cw + 10);
    const y = cy + (1 - a) * 32;
    ctx.globalAlpha = a;
    if (c.win) {
      ctx.shadowColor = '#4ade80';
      ctx.shadowBlur = 18;
    }
    roundBox(l, y, cw, 68, 12, c.win ? '#14241a' : '#1f1916', c.win ? '#4ade80' : '#44372f');
    ctx.shadowBlur = 0;
    ctx.fillStyle = '#f2ede6';
    ctx.font = `600 ${Math.min(19, (cw / Math.max(6, c.w.length)) * 1.45)}px 'Golos Text',sans-serif`;
    ctx.fillText(c.w, l + cw / 2, y + 24);
    if (c.p != null) {
      roundBox(l + 14, y + 51, Math.max(4, (cw - 28) * c.p * a), 5, 3, c.win ? '#4ade80' : '#f4562f');
      ctx.fillStyle = '#b3a79c';
      ctx.font = `500 11px 'JetBrains Mono',monospace`;
      ctx.fillText(Math.round(c.p * 100) + '%', l + cw / 2, y + 41);
    }
    ctx.globalAlpha = 1;
  });

  ctx.fillStyle = '#a89d93';
  ctx.font = `500 12.5px 'Golos Text',sans-serif`;
  ctx.fillText('Чем ярче клавиша, тем сильнее модель ждет эту букву', W / 2, top + 12);
  for (const [c, k] of Object.entries(keys)) {
    k.f *= 0.92;
    const p = (probs.find((q) => q[0] === c) || [0, 0])[1];
    const h = p ? 0.24 + 0.76 * Math.sqrt(p) : 0;
    k.h = k.h + (h - k.h) * 0.12;
    const m = Math.max(k.h, k.f);
    if (m > 0.12) {
      ctx.shadowColor = '#ff724c';
      ctx.shadowBlur = 18 * m;
    }
    roundBox(k.x - k.s / 2, k.y - k.s / 2 - k.f * 4, k.s, k.s, 7, `rgb(${36 + 204 * m},${28 + 64 * m},${24 + 26 * m})`);
    ctx.shadowBlur = 0;
    ctx.fillStyle = '#f2ede6';
    ctx.font = `600 ${k.s * 0.44}px 'Golos Text',sans-serif`;
    ctx.fillText(c, k.x, k.y - k.f * 4);
  }
  requestAnimationFrame(draw);
}

function renderBars(el, list, emptyMsg) {
  if (!list || !list.length) {
    if (emptyMsg) el.innerHTML = `<p class="muted-note">${emptyMsg}</p>`;
    return;
  }
  el.replaceChildren(
    ...list.slice(0, 4).map(([w, p]) => {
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

const eng = new TolkWasmEngine();
let sug = '', run = 0;

function step() {
  if (!eng.ready) return;
  const v = inp.value, ch = v.slice(-1).toLowerCase(), head = v.trimEnd();
  const last = head.split(' ').pop() || '';
  const before = head.slice(0, head.length - last.length);
  const me = ++turn, done = v.endsWith(' ') && !!last;
  if (ch && ch !== ' ') fire(ch);
  sug = '';
  let fixed = '';
  if (done) {
    const lay = /^[a-z\[\];',.]+$/i.test(last) && eng.checkLayoutEnToRu(last);
    const insp = !lay && eng.inspectFix(before, last);
    const fix = lay || eng.ruFindFix(before, last);
    let list = ((insp && insp.cands) || []).map((c) => [c.w, c.prob]);
    if (fix && fix.newWord !== last) {
      fixed = fix.newWord;
      inp.value = before + fixed + ' ';
      if (!list.some((c) => c[0] === fixed)) list.unshift([fixed, fix.conf ? fix.conf / 100 : null]);
      list.sort((p, q) => (q[0] === fixed) - (p[0] === fixed));
    }
    if (list.length) renderBars($('cand'), list.map(([w, p]) => [w, p || 0]));
    else $('cand').innerHTML = '<p class="muted-note">Опечаток не найдено, слово написано верно.</p>';
    show(last);
    deal(list, '');
    phase(1, lay ? `«${last}» похоже на русское слово в английской раскладке.` : `Слово «${last}» закончено. Сравниваю кандидатов по контексту.`);
  } else {
    show(v ? v.split(' ').pop() : '');
    phase(0, 'Читает каждую букву и подсвечивает клавиши, которые ждет следующими.');
  }
  const n = eng.inspectNext(inp.value, 'ru');
  probs = (n && n.chars.slice(0, 7)) || [];
  const words = (n && n.words) || [];
  renderBars($('next'), words, 'Продолжайте ввод...');
  if (!done) {
    deal(words, '');
    return;
  }
  if (inp.value.endsWith(' ')) {
    const r = eng.complete(inp.value, '', 'ru');
    if (r && r.offering) sug = r.suggestion;
  }
  const offer = sug;
  const isValid = !fixed && eng.ruIsValid(last);
  setTimeout(() => {
    if (me !== turn) return;
    if (fixed) {
      show(fixed, last);
      cards.forEach((c) => (c.win = c.w === fixed));
      energy = 1;
      phase(2, `Исправлено: «${last}» -> «${fixed}».`);
    } else {
      phase(2, isValid ? `Слово «${last}» написано верно.` : `Замена не найдена, оставляю «${last}».`);
    }
  }, 1100);
  setTimeout(() => {
    if (me !== turn) return;
    deal(offer ? [[offer, null]] : words, offer);
    phase(3, offer ? `Предлагает «${offer}». Нажмите Tab, чтобы вставить.` : 'Оценивает вероятные продолжения фразы.');
  }, 2700);
}

const wait = (ms) => new Promise((r) => setTimeout(r, ms));
async function playLine(line, me) {
  inp.value = '';
  probs = [];
  for (const c of line) {
    if (me !== run) return;
    inp.value += c;
    step();
    await wait(240);
  }
  await wait(4400);
  if (me !== run) return;
  if (line === 'доброе ' && sug) {
    const w = sug;
    turn++;
    inp.value += w;
    show(w);
    for (const c of w) {
      fire(c);
      await wait(110);
    }
    await wait(1700);
  }
}
async function demo() {
  const me = ++run;
  while (me === run) {
    for (const line of ['ghbdtn ', 'првиет ', 'какдела ', 'пргрмма ', 'севодня ', 'доброе ']) {
      await playLine(line, me);
      if (me !== run) return;
    }
  }
}

// Benchmark ledger switch (Standard v3 vs Pro BPE)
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
    const mode = btn.dataset.bench;
    const d = BENCH[mode];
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

// Install command switcher + 1-click Copy
const INSTALL_CMDS = {
  zip: 'Скачайте Tolk-Windows-x64.zip и запустите Tolk\\Tolk.exe',
  winget: 'winget install Oxyg1.Tolk',
  scoop: 'scoop bucket add tolk https://github.com/Oxyg1/tolk && scoop install tolk',
};
document.querySelectorAll('[data-inst]').forEach((btn) => {
  btn.addEventListener('click', () => {
    const k = btn.dataset.inst;
    document.querySelectorAll('[data-inst]').forEach((b) => {
      b.classList.toggle('active', b === btn);
      b.setAttribute('aria-selected', String(b === btn));
    });
    $('inst-cmd').textContent = INSTALL_CMDS[k] || '';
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

// Subtle scroll reveals via IntersectionObserver (never main-thread scroll listener)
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
    inp.focus();
    await playLine(btn.dataset.try, me);
  });
});
inp.oninput = () => { run++; $('st').textContent = 'Вычисления идут локально в браузере (0 байт в сеть)'; step(); };
inp.onkeydown = (e) => {
  if (e.key === 'Tab' && sug && !e.shiftKey) {
    e.preventDefault();
    run++;
    inp.value += sug + ' ';
    sug = '';
    step();
  }
};
autoBtn.onclick = () => eng.ready && demo();
addEventListener('resize', layout);

await document.fonts.load('800 40px Unbounded', 'Tolk привет').catch(() => {});
layout();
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
        $('st').textContent = '4 нейросети активны локально в браузере. Пишите или смотрите автодемо.';
        demo();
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
