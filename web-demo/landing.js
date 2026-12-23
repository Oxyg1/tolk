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

// Tactile 60% mechanical layout (15.22u x 4.55u) with generous top headroom for HUD pill & arcs
RU.forEach((row, r) => {
  const xOff = [1.75, 2.08, 2.55][r];
  [...row].forEach((ch, i) => {
    const k = {
      ch, en: EN[r][i], x: xOff + i + 0.48, y: 1.38 + r * 1.02,
      heat: 0, to: 0, pct: 0, press: 0, pressVel: 0, okFlash: 0,
    };
    list.push(k);
    keys[ch] = keys[k.en] = k;
  });
});
keys['ё'] = keys['е'];

const TAB_KEY = { x: 0.22, y: 0.94, w: 1.38, h: 0.88 };
const ENTER_KEY = { x: 13.38, y: 1.96, w: 1.56, h: 0.88 };
const GRID_W = 15.22;
const GRID_H = 4.55;
const N = 84;

const eng = new TolkWasmEngine();
const arcPool = new Map(); // Smoothly cross-faded probability arcs keyed by "from>to"
const ripples = [];        // Expanding tactile keystroke & autofix rings

let trace = null;
let fromTrace = null;
let traceNodes = [];       // Waypoint keys for crisp node highlights
let morph = 1;
let tipProg = 1;
let ghostFade = 0;
let hud = { text: '', tone: 'neutral', alpha: 0, target: 0, yOff: 8 };
let sug = '';
let undoVal = null;
let held = false;
let guardFlash = 0;
let tabLit = 0;
let run = 0;
let lastNow = 0;

function damp(cur, tgt, speed, dt) {
  return calm ? tgt : cur + (tgt - cur) * (1 - Math.exp(-speed * dt));
}

function easeOutExpo(t) {
  return t >= 1 ? 1 : 1 - Math.pow(2, -10 * t);
}

function easeOutBackSoft(t) {
  const c1 = 1.15;
  const c3 = c1 + 1;
  return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2);
}

function phase(i, text) {
  [...$('steps').children].forEach((li, j) => li.classList.toggle('on', i === j));
  $('why').textContent = text;
}

function setHud(text, tone = 'neutral') {
  hud.text = text;
  hud.tone = tone;
  hud.target = text ? 1 : 0;
  hud.yOff = 10;
}

function addRipple(x, y, col, maxR = 0.88) {
  if (calm) return;
  ripples.push({ x, y, col, r: 0.24, maxR, a: 0.72 });
  if (ripples.length > 24) ripples.shift();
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

function syncArcPool(fromKey, nextList) {
  for (const arc of arcPool.values()) arc.target = 0;
  if (!fromKey || !nextList.length) return;
  for (const [ch, p] of nextList) {
    const toKey = keys[ch];
    if (!toKey || toKey === fromKey) continue;
    const id = `${fromKey.ch}>${toKey.ch}`;
    const prev = arcPool.get(id);
    if (prev) {
      prev.pTarget = p;
      prev.target = 1;
    } else {
      arcPool.set(id, { from: fromKey, to: toKey, p, pTarget: p, a: 0, target: 1, phase: Math.random() });
    }
  }
}

function look(justTypedChar = '') {
  if (!eng.ready) return;
  const line = inp.value;
  const word = (line.match(/\S*$/) || [''])[0];
  if (word) {
    trace = makePath(word);
    traceNodes = [...word.toLowerCase()].map((ch) => keys[ch]).filter(Boolean);
    fromTrace = null;
    morph = 1;
    ghostFade = 0;
    tipProg = calm ? 1 : Math.max(0.62, (word.length - 1) / Math.max(1, word.length));
    const lastK = keys[(justTypedChar || word.slice(-1)).toLowerCase()];
    if (lastK) {
      lastK.press = 1;
      lastK.pressVel = 2.6;
      addRipple(lastK.x, lastK.y, '#f4562f', 0.85);
    }
  }
  const lng = detectLang(line);
  const info = line ? eng.inspectNext(line, lng) : null;
  const nextChars = ((info && info.chars) || []).filter(([ch]) => keys[ch]).slice(0, 5);
  list.forEach((k) => { k.to = 0; k.pct = 0; });
  nextChars.forEach(([ch, p], idx) => {
    keys[ch].to = Math.pow(p, 0.52);
    if (idx < 3) keys[ch].pct = Math.round(p * 100);
  });
  const trimmed = line.trimEnd();
  syncArcPool(keys[trimmed.slice(-1).toLowerCase()], nextChars);
  renderBars($('next'), (info && info.words) || [], 'Ожидаю ввод...');

  const comp = line ? eng.complete(line, word, lng) : null;
  sug = comp && comp.offering ? comp.suggestion : '';
  tabBtn.hidden = !sug;
  if (sug) tabBtn.textContent = `Tab: ${sug}`;
  if (sug && line.endsWith(' ')) {
    phase(3, `Предлагает «${sug}». Нажмите Tab или кнопку, чтобы вставить.`);
    setHud(`TAB · +${sug}`, 'ok');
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
    traceNodes = [...r.newWord.toLowerCase()].map((ch) => keys[ch]).filter(Boolean);
    morph = calm ? 1 : 0;
    tipProg = 1;
    ghostFade = 1;
    traceNodes.forEach((k, i) => {
      k.okFlash = 1;
      if (i === 0 || i === traceNodes.length - 1) addRipple(k.x, k.y, '#34d399', 1.15);
    });
    if (!cands.some((c) => c[0] === r.newWord)) cands.unshift([r.newWord, r.conf ? r.conf / 100 : 0.98]);
    cands.sort((a, b) => (b[0] === r.newWord) - (a[0] === r.newWord));
    renderBars($('cand'), cands);
    phase(2, `Исправлено: «${r.oldWord}» -> «${r.newWord}» (${ms.toFixed(1)} мс). Backspace откатит правку.`);
    setHud(`${r.oldWord} → ${r.newWord} · ${ms.toFixed(1)} мс`, 'ok');
  } else {
    if (cands.length) renderBars($('cand'), cands);
    else $('cand').innerHTML = '<p class="muted-note">Опечаток не найдено, слово написано верно.</p>';
    phase(1, `«${w}» проверено за ${ms.toFixed(1)} мс. Опечаток нет.`);
    setHud(`${w}  ·  ок (${ms.toFixed(1)} мс)`, 'neutral');
  }
}

function typed(chHint = '') {
  held = false;
  undoVal = null;
  if (inp.value.endsWith(' ')) {
    fix();
  } else if (inp.value) {
    phase(0, 'Читает буквы: дуги показывают топ-5 вероятных следующих клавиш.');
    hud.target = 0;
  }
  look(chHint);
}

function acceptTab() {
  if (!sug) return;
  const word = sug;
  inp.value += word + ' ';
  trace = makePath(word);
  traceNodes = [...word.toLowerCase()].map((ch) => keys[ch]).filter(Boolean);
  fromTrace = null;
  morph = 1;
  tipProg = calm ? 1 : 0.05;
  tabLit = 1;
  traceNodes.forEach((k) => { k.okFlash = 0.85; });
  addRipple(TAB_KEY.x + TAB_KEY.w / 2, TAB_KEY.y + TAB_KEY.h / 2, '#34d399', 1.35);
  sug = '';
  tabBtn.hidden = true;
  phase(3, `Вставлено по Tab: «${word}».`);
  setHud(`TAB → +${word}`, 'ok');
  look();
}

function handleEnter() {
  if (!inp.value.trim()) return;
  const bad = eng.checkGuard(inp.value);
  if (bad && !held) {
    held = true;
    guardFlash = 1;
    addRipple(ENTER_KEY.x + ENTER_KEY.w / 2, ENTER_KEY.y + ENTER_KEY.h / 2, '#f4562f', 1.75);
    phase(2, `Enter Guard удержал отправку (${bad.reason}). Нажмите Enter еще раз, если точно нужно отправить.`);
    setHud(`ENTER GUARD · удержано (${bad.reason})`, 'danger');
    return;
  }
  phase(3, 'Сообщение отправлено локально. Контекст очищен.');
  setHud('Отправлено · контекст очищен', 'neutral');
  inp.value = '';
  held = false;
  trace = null;
  fromTrace = null;
  traceNodes = [];
  eng.resetAmbig();
  look();
}

function drawKeycap(x, y, w, h, u, fillTop, fillBot, stroke, glowCol, glowAmt, pressAmt = 0) {
  const r = u * 0.17;
  const dy = pressAmt * u * 0.055;
  g.save();
  // Tactile keycap base skirt shadow (gives real mechanical key depth)
  g.fillStyle = '#0c0907';
  g.beginPath();
  g.roundRect(x, y + u * 0.065, w, h, r);
  g.fill();

  if (glowAmt > 0.05) {
    g.shadowColor = glowCol;
    g.shadowBlur = 22 * glowAmt;
  }
  const grad = g.createLinearGradient(x, y + dy, x, y + dy + h);
  grad.addColorStop(0, fillTop);
  grad.addColorStop(1, fillBot);
  g.fillStyle = grad;
  g.strokeStyle = stroke;
  g.lineWidth = Math.max(1, u * 0.02);
  g.beginPath();
  g.roundRect(x, y + dy, w, h, r);
  g.fill();
  g.shadowBlur = 0;
  g.stroke();

  // Subtle top-edge chamfer highlight (anodized hardware sheen)
  g.strokeStyle = `rgba(255, 245, 235, ${0.07 + 0.14 * glowAmt})`;
  g.lineWidth = Math.max(0.8, u * 0.015);
  g.beginPath();
  g.moveTo(x + r * 0.9, y + dy + u * 0.025);
  g.lineTo(x + w - r * 0.9, y + dy + u * 0.025);
  g.stroke();
  g.restore();
  return dy;
}

function drawSmoothSpline(pts, u, col, lw, glowCol, glowBlur, dash = [], limit = 1) {
  const count = Math.max(2, Math.floor(pts.length * Math.max(0.02, Math.min(1, limit))));
  g.save();
  if (glowBlur > 0) {
    g.shadowColor = glowCol;
    g.shadowBlur = glowBlur;
  }
  g.strokeStyle = col;
  g.lineWidth = lw;
  g.lineJoin = 'round';
  g.lineCap = 'round';
  g.setLineDash(dash);
  g.beginPath();
  g.moveTo(pts[0][0] * u, pts[0][1] * u);
  for (let i = 1; i < count - 1; i++) {
    const mx = ((pts[i][0] + pts[i + 1][0]) * 0.5) * u;
    const my = ((pts[i][1] + pts[i + 1][1]) * 0.5) * u;
    g.quadraticCurveTo(pts[i][0] * u, pts[i][1] * u, mx, my);
  }
  g.lineTo(pts[count - 1][0] * u, pts[count - 1][1] * u);
  g.stroke();
  g.restore();
  return pts[count - 1];
}

function drawHudPill(W, u, dt) {
  hud.alpha = damp(hud.alpha, hud.target, 8.5, dt);
  hud.yOff = damp(hud.yOff, 0, 10.0, dt);
  if (W < 520 || hud.alpha < 0.02 || !hud.text) return;
  g.save();
  g.globalAlpha = hud.alpha;
  g.font = `600 ${Math.max(10, u * 0.21)}px 'JetBrains Mono', monospace`;
  const tw = g.measureText(hud.text).width;
  const ph = Math.max(22, u * 0.44);
  const pw = Math.min(W - u * 0.8, tw + u * 0.72);
  const px = (W - pw) * 0.5;
  const py = u * 0.16 + hud.yOff;
  const isOk = hud.tone === 'ok';
  const isBad = hud.tone === 'danger';
  g.fillStyle = isBad ? 'rgba(42, 16, 11, 0.94)' : (isOk ? 'rgba(14, 34, 26, 0.92)' : 'rgba(28, 22, 19, 0.92)');
  g.strokeStyle = isBad ? 'rgba(244, 86, 47, 0.72)' : (isOk ? 'rgba(52, 211, 153, 0.62)' : 'rgba(168, 155, 144, 0.35)');
  g.lineWidth = 1.25;
  g.beginPath();
  g.roundRect(px, py, pw, ph, ph * 0.5);
  g.fill();
  g.stroke();
  g.fillStyle = isBad ? '#ff9d82' : (isOk ? '#6ee7b7' : '#e5ddd5');
  g.textAlign = 'center';
  g.textBaseline = 'middle';
  g.fillText(hud.text, W * 0.5, py + ph * 0.52, pw - u * 0.35);
  g.restore();
}

function draw(now) {
  const dt = lastNow ? Math.min(0.05, Math.max(0.001, (now - lastNow) / 1000)) : 1 / 60;
  lastNow = now;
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

  // Subtle calm studio overhead wash
  const breathe = calm ? 0.5 : (0.5 + 0.5 * Math.sin(now * 0.0014));
  const bg = g.createRadialGradient(W * 0.5, 0, 0, W * 0.5, H * 0.75, W * 0.68);
  bg.addColorStop(0, `rgba(244, 86, 47, ${(0.055 + 0.025 * breathe).toFixed(4)})`);
  bg.addColorStop(1, 'rgba(18, 14, 12, 0)');
  g.fillStyle = bg;
  g.fillRect(0, 0, W, H);

  // Tactile TAB & ENTER sculpted hardware keys
  const tabOn = sug ? (0.82 + 0.18 * breathe) : tabLit;
  tabLit = damp(tabLit, 0, 4.5, dt);
  const tabDy = drawKeycap(
    TAB_KEY.x * u, TAB_KEY.y * u, TAB_KEY.w * u, TAB_KEY.h * u, u,
    tabOn > 0.12 ? `rgba(52, 211, 153, ${0.32 + 0.62 * tabOn})` : '#241d19',
    tabOn > 0.12 ? `rgba(20, 145, 100, ${0.38 + 0.55 * tabOn})` : '#171210',
    tabOn > 0.12 ? '#4ade80' : '#352b25', '#34d399', tabOn, tabLit * 0.6
  );
  g.textAlign = 'center';
  g.textBaseline = 'middle';
  g.fillStyle = tabOn > 0.45 ? '#100c0a' : (tabOn > 0.12 ? '#86efac' : '#8c7f74');
  g.font = `700 ${u * 0.21}px 'JetBrains Mono', monospace`;
  g.fillText('TAB', (TAB_KEY.x + TAB_KEY.w / 2) * u, (TAB_KEY.y + TAB_KEY.h * (sug ? 0.40 : 0.50)) * u + tabDy);
  if (sug) {
    g.font = `600 ${u * 0.13}px 'Golos Text', sans-serif`;
    g.fillText('вставить', (TAB_KEY.x + TAB_KEY.w / 2) * u, (TAB_KEY.y + TAB_KEY.h * 0.70) * u + tabDy);
  }

  const entOn = held ? (0.72 + 0.28 * Math.abs(Math.sin(now * 0.0055))) : guardFlash;
  if (!held) guardFlash = damp(guardFlash, 0, 3.5, dt);
  const entDy = drawKeycap(
    ENTER_KEY.x * u, ENTER_KEY.y * u, ENTER_KEY.w * u, ENTER_KEY.h * u, u,
    entOn > 0.1 ? `rgba(244, 86, 47, ${0.35 + 0.62 * entOn})` : '#241d19',
    entOn > 0.1 ? `rgba(182, 46, 18, ${0.42 + 0.52 * entOn})` : '#171210',
    entOn > 0.1 ? '#ff8b6b' : '#352b25', '#f4562f', entOn, held ? 0.4 : 0
  );
  g.fillStyle = entOn > 0.45 ? '#100c0a' : (entOn > 0.1 ? '#ffd4c7' : '#8c7f74');
  g.font = `700 ${u * 0.20}px 'JetBrains Mono', monospace`;
  g.fillText('ENTER ⏎', (ENTER_KEY.x + ENTER_KEY.w / 2) * u, (ENTER_KEY.y + ENTER_KEY.h * (held ? 0.40 : 0.50)) * u + entDy);
  if (held) {
    g.font = `600 ${u * 0.13}px 'Golos Text', sans-serif`;
    g.fillText('удержан', (ENTER_KEY.x + ENTER_KEY.w / 2) * u, (ENTER_KEY.y + ENTER_KEY.h * 0.70) * u + entDy);
  }

  // 33 sculpted alphanumeric keycaps with spring press & emerald/orange micro-glow
  for (const k of list) {
    k.heat = damp(k.heat, k.to, 9.5, dt);
    k.press = damp(k.press, 0, 14.0, dt);
    k.okFlash = damp(k.okFlash, 0, 4.2, dt);
    const h = Math.min(1, Math.max(k.heat, k.press * 0.72));
    const useOk = k.okFlash > h && k.okFlash > 0.14;
    const glowAmt = useOk ? k.okFlash : h;
    const kx = (k.x - 0.45) * u;
    const ky = (k.y - 0.45) * u;
    const ks = u * 0.90;

    const topCol = useOk
      ? `rgba(52, 211, 153, ${0.22 + 0.60 * k.okFlash})`
      : (h > 0.04 ? `rgb(${Math.round(36 + 212 * h)}, ${Math.round(29 + 64 * h)}, ${Math.round(25 + 24 * h)})` : '#251e1a');
    const botCol = useOk
      ? `rgba(18, 128, 90, ${0.28 + 0.52 * k.okFlash})`
      : (h > 0.04 ? `rgb(${Math.round(23 + 175 * h)}, ${Math.round(18 + 38 * h)}, ${Math.round(16 + 12 * h)})` : '#171210');
    const borderCol = useOk
      ? `rgba(52, 211, 153, ${0.42 + 0.55 * k.okFlash})`
      : (h > 0.1 ? `rgba(255, 134, 96, ${0.35 + 0.65 * h})` : '#342a24');
    const dy = drawKeycap(kx, ky, ks, ks, u, topCol, botCol, borderCol, useOk ? '#34d399' : '#f4562f', glowAmt, k.press);

    g.textAlign = 'center';
    g.textBaseline = 'middle';
    const darkInk = glowAmt > 0.54;
    g.fillStyle = darkInk ? '#120e0c' : '#f2ede6';
    g.font = `600 ${u * 0.33}px 'Golos Text', sans-serif`;
    g.fillText(k.ch, k.x * u, k.y * u - u * 0.02 + dy);

    g.fillStyle = darkInk ? 'rgba(18,14,12,0.65)' : '#7b6f64';
    g.font = `500 ${u * 0.15}px 'JetBrains Mono', monospace`;
    g.fillText(k.en, (k.x + 0.25) * u, (k.y + 0.28) * u + dy);

    if (k.pct >= 4 && !useOk) {
      g.fillStyle = darkInk ? '#120e0c' : '#ffb296';
      g.font = `600 ${u * 0.138}px 'JetBrains Mono', monospace`;
      g.fillText(k.pct + '%', (k.x - 0.18) * u, (k.y - 0.27) * u + dy);
    }
  }

  // Tactile expanding shockwave ripples on press / autofix / guard
  for (let i = ripples.length - 1; i >= 0; i--) {
    const rp = ripples[i];
    rp.r += (rp.maxR - rp.r) * (1 - Math.exp(-6.5 * dt));
    rp.a -= dt * 1.45;
    if (rp.a <= 0.01) { ripples.splice(i, 1); continue; }
    g.save();
    g.strokeStyle = rp.col;
    g.globalAlpha = rp.a * 0.65;
    g.lineWidth = Math.max(1.2, u * 0.032);
    g.beginPath();
    g.arc(rp.x * u, rp.y * u, rp.r * u, 0, Math.PI * 2);
    g.stroke();
    g.restore();
  }

  // Smoothly cross-faded gradient probability arcs + trailing light beads
  for (const [id, arc] of arcPool) {
    arc.a = damp(arc.a, arc.target, arc.target ? 11.0 : 8.5, dt);
    arc.p = damp(arc.p, arc.pTarget, 9.0, dt);
    if (arc.a < 0.015 && arc.target === 0) { arcPool.delete(id); continue; }
    const a = [arc.from.x * u, arc.from.y * u];
    const b = [arc.to.x * u, arc.to.y * u];
    const dist = Math.hypot(b[0] - a[0], b[1] - a[1]);
    const lift = u * (0.48 + 0.58 * arc.p) + dist * 0.14;
    const mid = [(a[0] + b[0]) * 0.5, Math.min(a[1], b[1]) - lift];

    g.save();
    const grad = g.createLinearGradient(a[0], a[1], b[0], b[1]);
    grad.addColorStop(0, 'rgba(242, 237, 230, 0.35)');
    grad.addColorStop(0.5, 'rgba(255, 160, 118, 0.85)');
    grad.addColorStop(1, 'rgba(244, 86, 47, 0.98)');
    g.globalAlpha = arc.a * (0.28 + 0.68 * Math.sqrt(arc.p));
    g.strokeStyle = grad;
    g.lineWidth = Math.max(1.2, 1.0 + arc.p * u * 0.14);
    g.lineCap = 'round';
    g.beginPath();
    g.moveTo(a[0], a[1]);
    g.quadraticCurveTo(mid[0], mid[1], b[0], b[1]);
    g.stroke();

    if (!calm) {
      for (let i = 0; i < 2; i++) {
        const s = (now * 0.00088 + arc.phase + i * 0.5) % 1;
        for (let t = 0; t < 4; t++) {
          const st = Math.max(0, s - t * 0.022);
          const qx = (1 - st) ** 2 * a[0] + 2 * (1 - st) * st * mid[0] + st ** 2 * b[0];
          const qy = (1 - st) ** 2 * a[1] + 2 * (1 - st) * st * mid[1] + st ** 2 * b[1];
          g.globalAlpha = arc.a * (1 - t * 0.24) * Math.sin(s * Math.PI);
          g.fillStyle = t === 0 ? '#fff9f2' : '#ffab88';
          g.beginPath();
          g.arc(qx, qy, Math.max(1.1, (1.4 + arc.p * 3.2) * (1 - t * 0.18)), 0, Math.PI * 2);
          g.fill();
        }
      }
    }
    g.restore();
  }

  // Liquid spline word trace + elastic morph on fix + glowing tip & waypoints
  if (trace) {
    if (morph < 1) morph = Math.min(1, morph + dt * 1.65);
    tipProg = damp(tipProg, 1, 13.0, dt);
    ghostFade = damp(ghostFade, fromTrace ? 0.34 : 0, 2.2, dt);

    const e = calm ? 1 : easeOutBackSoft(morph);
    if (fromTrace && ghostFade > 0.02) {
      drawSmoothSpline(
        fromTrace, u, `rgba(244, 86, 47, ${ghostFade.toFixed(3)})`,
        Math.max(1.5, u * 0.032), 'transparent', 0, [5, 7], 1
      );
    }
    const livePts = fromTrace
      ? trace.map((p, i) => [fromTrace[i][0] + (p[0] - fromTrace[i][0]) * e, fromTrace[i][1] + (p[1] - fromTrace[i][1]) * e])
      : trace;
    const isFixed = Boolean(fromTrace);
    const outerCol = isFixed ? 'rgba(52, 211, 153, 0.28)' : 'rgba(242, 237, 230, 0.20)';
    const coreCol = isFixed ? '#34d399' : '#f2ede6';
    drawSmoothSpline(livePts, u, outerCol, Math.max(5, u * 0.16), coreCol, 14, [], tipProg);
    const tip = drawSmoothSpline(livePts, u, coreCol, Math.max(2.2, u * 0.068), coreCol, 8, [], tipProg);

    // Soft glowing head & subtle waypoint beads
    if (tip) {
      g.save();
      g.shadowColor = coreCol;
      g.shadowBlur = 14;
      g.fillStyle = '#ffffff';
      g.beginPath();
      g.arc(tip[0] * u, tip[1] * u, Math.max(3, u * 0.085), 0, Math.PI * 2);
      g.fill();
      g.restore();
    }
    if (morph > 0.72 && traceNodes.length) {
      g.save();
      g.globalAlpha = Math.min(1, (morph - 0.72) / 0.28) * 0.85;
      g.fillStyle = isFixed ? '#a7f3d0' : '#f2ede6';
      for (const nk of traceNodes) {
        g.beginPath();
        g.arc(nk.x * u, nk.y * u, Math.max(2, u * 0.05), 0, Math.PI * 2);
        g.fill();
      }
      g.restore();
    }
  }

  // Floating in-canvas transformation HUD pill
  drawHudPill(W, u, dt);

  // Enter Guard alert rim pulse
  if (entOn > 0.06) {
    g.save();
    g.strokeStyle = '#f4562f';
    g.lineWidth = Math.max(2.5, u * 0.075);
    g.globalAlpha = Math.min(0.92, entOn);
    g.beginPath();
    g.roundRect(2, 2, W - 4, H - 4, 15);
    g.stroke();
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
  traceNodes = [];
  hud.target = 0;
  eng.resetAmbig();
  look();
  for (let idx = 0; idx < line.length; idx++) {
    if (me !== run) return;
    const ch = line[idx];
    if (ch === '\t') {
      await wait(1150);
      if (me === run) acceptTab();
    } else if (ch === '\n') {
      await wait(900);
      if (me === run) handleEnter();
    } else {
      inp.value += ch;
      typed(ch);
    }
    const pace = ch === ' ' ? 1550 : (95 + ((idx * 37) % 55));
    await wait(pace);
  }
  await wait(2400);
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
inp.oninput = (e) => {
  $('st').textContent = 'Вычисления идут локально в браузере (0 байт в сеть)';
  typed(e.data || '');
};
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
    setHud('Backspace · возврат оригинала', 'neutral');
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
