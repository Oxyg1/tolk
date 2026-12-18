import { TolkWasmEngine, isRuChar } from './engine.js';

const KB_ROWS = [
  [['TAB','Tab','',1.5],['Q','Q','Й',1],['W','W','Ц',1],['E','E','У',1],['R','R','К',1],['T','T','Е',1],['Y','Y','Н',1],['U','U','Г',1],['I','I','Ш',1],['O','O','Щ',1],['P','P','З',1],['[','[','Х',1],[']',']','Ъ',1],['BACK','⌫','',1.5]],
  [['CAPS','Caps','',1.75],['A','A','Ф',1],['S','S','Ы',1],['D','D','В',1],['F','F','А',1],['G','G','П',1],['H','H','Р',1],['J','J','О',1],['K','K','Л',1],['L','L','Д',1],[';',';','Ж',1],["'","'",'Э',1],['ENTER','Enter','',2.25]],
  [['LSH','Shift','',2.25],['Z','Z','Я',1],['X','X','Ч',1],['C','C','С',1],['V','V','М',1],['B','B','И',1],['N','N','Т',1],['M','M','Ь',1],[',',',','Б',1],['.','.','Ю',1],['/','/','.',1],['RSH','Shift','',2.75]],
  [['CTRL','Ctrl','',1.5],['ALT','Alt','',1.25],['SPACE','Space','Пробел',7.5],['RALT','Alt','',1.25],['FN','Tolk','',1.5]],
];

const RU_TO_KEY = {
  'ё':'`','й':'Q','ц':'W','у':'E','к':'R','е':'T','н':'Y','г':'U','ш':'I','щ':'O','з':'P','х':'[','ъ':']',
  'ф':'A','ы':'S','в':'D','а':'F','п':'G','р':'H','о':'J','л':'K','д':'L','ж':';','э':"'",
  'я':'Z','ч':'X','с':'C','м':'V','и':'B','т':'N','ь':'M','б':',','ю':'.',' ':'SPACE',
};
const EN_TO_KEY = Object.fromEntries([...'abcdefghijklmnopqrstuvwxyz'].map((c) => [c, c.toUpperCase()]).concat([[' ', 'SPACE']]));

const eng = new TolkWasmEngine();
const editor = document.getElementById('editor');
const loadPill = document.getElementById('load-pill');
const perfPill = document.getElementById('perf-pill');
const langBadge = document.getElementById('lang-badge');
const hudPill = document.getElementById('hud-pill');
const hudKind = document.getElementById('hud-kind');
const hudMain = document.getElementById('hud-main');
const hudSub = document.getElementById('hud-sub');
const nextReadout = document.getElementById('next-readout');
const logList = document.getElementById('log-list');
const kbEl = document.getElementById('keyboard');

const keyNodes = new Map();
let curLang = 'ru';
let offering = null;
let lastFix = null;
let guardHoldUntil = 0;
let guardHoldLine = '';
let pauseTimer = null;
let hudHideTimer = null;
let pulseTimers = new Map();

function buildKeyboard() {
  kbEl.innerHTML = '';
  for (const row of KB_ROWS) {
    const r = document.createElement('div');
    r.className = 'kb-row';
    for (const [id, en, ru, u] of row) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'key';
      btn.style.setProperty('--u', String(u));
      btn.dataset.kid = id;
      btn.innerHTML = `<span class="k-en">${en}</span><span class="k-pct"></span><span class="k-ru">${ru}</span>`;
      btn.addEventListener('click', () => handleVirtualKey(id, en, ru));
      r.appendChild(btn);
      keyNodes.set(id, btn);
    }
    kbEl.appendChild(r);
  }
}

function addLog(cls, tag, detail) {
  const row = document.createElement('div');
  row.className = `log-item ${cls}`;
  const ts = new Date().toLocaleTimeString('ru-RU', { hour12: false });
  row.innerHTML = `<span>${ts}</span> <b>[${tag}]</b> ${detail}`;
  logList.appendChild(row);
  while (logList.children.length > 24) logList.firstChild.remove();
  logList.scrollTop = logList.scrollHeight;
}

function showHud(kindCls, badge, main, sub, ttlMs = 3500) {
  clearTimeout(hudHideTimer);
  hudPill.className = `hud-pill ${kindCls}`;
  hudKind.textContent = badge;
  hudMain.textContent = main;
  hudSub.textContent = sub;
  if (ttlMs > 0) hudHideTimer = setTimeout(() => hudPill.classList.add('hidden'), ttlMs);
}

function hideHud() {
  clearTimeout(hudHideTimer);
  hudPill.classList.add('hidden');
}

function paintKey(id, rgb, pctText = '') {
  const el = keyNodes.get(id);
  if (!el) return;
  if (!rgb) {
    el.classList.remove('glow');
    el.style.background = '';
    el.style.borderColor = '';
    el.style.boxShadow = '';
    el.querySelector('.k-pct').textContent = '';
    return;
  }
  const [r, g, b] = rgb;
  el.classList.add('glow');
  el.style.background = `rgb(${r},${g},${b})`;
  el.style.borderColor = `rgb(${Math.min(255,r+60)},${Math.min(255,g+60)},${Math.min(255,b+60)})`;
  el.style.boxShadow = `0 0 18px rgba(${r},${g},${b},0.42), inset 0 -3px 0 rgba(0,0,0,0.35)`;
  el.querySelector('.k-pct').textContent = pctText;
}

function pulseKey(id, rgb, label, ms = 420) {
  clearTimeout(pulseTimers.get(id));
  paintKey(id, rgb, label);
  pulseTimers.set(id, setTimeout(() => { pulseTimers.delete(id); paintKey(id, null); }, ms));
}

function paintPredictions(topNext, lang, hasTab) {
  for (const id of keyNodes.keys()) {
    if (!pulseTimers.has(id)) paintKey(id, null);
  }
  const map = lang === 'ru' ? RU_TO_KEY : EN_TO_KEY;
  const pal = [[244, 86, 47], [225, 125, 42], [180, 130, 32]];
  topNext.slice(0, 3).forEach(([ch, pct], idx) => {
    const kid = map[ch.toLowerCase()];
    if (kid && !pulseTimers.has(kid)) {
      const sc = Math.max(0.45, Math.min(1.0, pct / 50));
      const [r, g, b] = pal[idx] || pal[2];
      paintKey(kid, [Math.round(r * sc), Math.round(g * sc), Math.round(b * sc)], `${pct}%`);
    }
  });
  if (hasTab && !pulseTimers.has('TAB')) paintKey('TAB', [34, 197, 94], 'TAB');
  if (topNext.length) {
    nextReadout.textContent = 'NEXT: ' + topNext.slice(0, 3).map(([c, p]) => `${c === ' ' ? '␣' : c} ${p}%`).join(' · ');
  }
}

function activeLineBeforeCursor() {
  const pos = editor.selectionStart ?? editor.value.length;
  const upTo = editor.value.slice(0, pos);
  const nl = upTo.lastIndexOf('\n');
  return { pos, line: upTo.slice(nl + 1), lineStart: nl + 1 };
}

function replaceRange(start, end, text) {
  const v = editor.value;
  editor.value = v.slice(0, start) + text + v.slice(end);
  const np = start + text.length;
  editor.setSelectionRange(np, np);
}

function runPausePredict() {
  if (!eng.ready) return;
  const { line } = activeLineBeforeCursor();
  if (!line.trim()) { offering = null; paintPredictions([], curLang, false); return; }
  const m = line.match(/([а-яА-ЯёЁa-zA-Z]+)$/);
  const word = m ? m[1] : '';
  if (word) curLang = isRuChar(word[0]) ? 'ru' : 'en';
  langBadge.textContent = curLang.toUpperCase();
  const res = eng.complete(line, word, curLang);
  perfPill.textContent = `${res.ms.toFixed(1)} мс`;
  offering = res.offering ? res : null;
  paintPredictions(res.next, curLang, res.offering);
  if (res.offering) {
    const label = res.nextWord ? `→ [${res.suggestion}]` : `${word}[${res.suggestion}]`;
    showHud('', 'TAB', label, `${res.conf}% · ${res.ms.toFixed(1)} мс`, 5000);
    addLog('is-sug', `TAB ${curLang.toUpperCase()}`, `${label} (${res.conf}%, ${res.ms.toFixed(1)} мс)`);
  }
}

function handleSpaceFix() {
  if (!eng.ready) return false;
  const { pos, line } = activeLineBeforeCursor();
  const m = line.match(/([^\s]+)$/);
  if (!m) return false;
  const rawW = m[1];
  const beforeW = line.slice(0, line.length - rawW.length);
  const isAscii = /^[\x21-\x7e]+$/.test(rawW);

  // 1. Wrong-layout EN -> RU and priority tech RU -> EN rescue (ghbdtn -> привет, пшерги -> github)
  if (eng.opts.layout) {
    const sw = isAscii ? eng.checkLayoutEnToRu(rawW) : eng.checkLayoutRuToEnPriority(rawW);
    if (sw) {
      replaceRange(pos - rawW.length, pos, sw.newWord + ' ');
      curLang = sw.targetLang; langBadge.textContent = curLang.toUpperCase();
      lastFix = { ts: performance.now(), oldWord: sw.oldWord, newWord: sw.newWord };
      pulseKey('SPACE', [16, 185, 129], curLang.toUpperCase(), 450);
      showHud('is-fix', 'LAYOUT', `${sw.oldWord} → ${sw.newWord}`, 'Backspace отменит', 3000);
      addLog('is-fix', 'LAYOUT', `${sw.oldWord} → ${sw.newWord}`);
      return true;
    }
  }
  if (!eng.opts.autofix) return false;

  // 2. Native RU or EN typo / grammar / ё-fikator fix
  const isRu = isRuChar(rawW[0]);
  curLang = isRu ? 'ru' : 'en';
  langBadge.textContent = curLang.toUpperCase();
  let fx = isRu ? eng.ruFindFix(beforeW, rawW) : eng.enFindFix(beforeW, rawW);
  if (!fx && isRu) fx = eng.checkPostPair(beforeW, rawW);
  if (fx) {
    const rep = (rawW[0] === rawW[0].toUpperCase() && rawW[0] !== rawW[0].toLowerCase() && fx.newWord[0])
      ? fx.newWord[0].toUpperCase() + fx.newWord.slice(1) : fx.newWord;
    replaceRange(pos - fx.oldWord.length, pos, rep + ' ');
    perfPill.textContent = `${fx.ms.toFixed(1)} мс`;
    lastFix = { ts: performance.now(), oldWord: fx.oldWord, newWord: rep };
    pulseKey('SPACE', [16, 185, 129], 'FIX', 420);
    showHud('is-fix', 'FIX', `${fx.oldWord} → ${rep}`, `${fx.conf}% · Backspace отменит`, 3200);
    addLog('is-fix', `FIX ${curLang.toUpperCase()}`, `${fx.oldWord} → ${rep} (${fx.conf}%, ${fx.ms.toFixed(1)} мс)`);
    return true;
  }
  return false;
}

function handleEnterGuard() {
  if (!eng.ready || !eng.opts.guard) return false;
  const { line } = activeLineBeforeCursor();
  const g = eng.checkGuard(line);
  if (!g) return false;
  const now = performance.now();
  if (guardHoldUntil > now && guardHoldLine === line) {
    guardHoldUntil = 0;
    addLog('is-hold', 'GUARD', 'Отправлено повторным Enter');
    return false;
  }
  guardHoldUntil = now + 3000;
  guardHoldLine = line;
  pulseKey('ENTER', [239, 68, 68], 'HOLD', 2800);
  showHud('is-hold', 'GUARD', `Удержано (${g.reason})`, 'Повторный Enter за 3с отправит всё равно', 3000);
  addLog('is-hold', 'GUARD', `Заблокировано (${g.reason})`);
  return true;
}

function convertCurrentLine() {
  const s = editor.selectionStart ?? 0;
  const e = editor.selectionEnd ?? editor.value.length;
  const hasSel = e > s;
  const src = hasSel ? editor.value.slice(s, e) : editor.value;
  if (!src.trim()) return;
  const { text, lang } = eng.convertSelection(src);
  if (hasSel) replaceRange(s, e, text);
  else { editor.value = text; editor.setSelectionRange(text.length, text.length); }
  curLang = lang; langBadge.textContent = lang.toUpperCase();
  pulseKey('SPACE', [16, 185, 129], lang.toUpperCase(), 450);
  showHud('is-fix', 'LINE', `Конвертировано → ${lang.toUpperCase()}`, 'URL и @mentions сохранены', 2400);
  addLog('is-fix', 'LINE', `Вся строка → ${lang.toUpperCase()}`);
}

function handleVirtualKey(id, en, ru) {
  editor.focus();
  if (id === 'TAB' && offering) {
    const pos = editor.selectionStart ?? editor.value.length;
    replaceRange(pos, pos, offering.suggestion);
    offering = null; hideHud(); return;
  }
  if (id === 'ENTER') {
    if (!handleEnterGuard()) replaceRange(editor.selectionStart, editor.selectionEnd, '\n');
    return;
  }
  if (id === 'BACK') {
    const p = editor.selectionStart;
    if (p > 0) replaceRange(p - 1, p, '');
    return;
  }
  if (id === 'SPACE') {
    if (!handleSpaceFix()) replaceRange(editor.selectionStart, editor.selectionEnd, ' ');
    clearTimeout(pauseTimer); pauseTimer = setTimeout(runPausePredict, 240); return;
  }
  if (['CAPS','LSH','RSH','CTRL','ALT','RALT','FN'].includes(id)) return;
  const ch = (curLang === 'ru' && ru ? ru : en).toLowerCase();
  replaceRange(editor.selectionStart, editor.selectionEnd, ch);
  clearTimeout(pauseTimer); pauseTimer = setTimeout(runPausePredict, 240);
}

editor.addEventListener('keydown', (ev) => {
  const kid = ev.key === ' ' ? 'SPACE' : ev.key === 'Tab' ? 'TAB' : ev.key === 'Enter' ? 'ENTER'
    : ev.key === 'Backspace' ? 'BACK' : (RU_TO_KEY[ev.key.toLowerCase()] || ev.key.toUpperCase());
  const kEl = keyNodes.get(kid);
  if (kEl) { kEl.classList.add('pressed'); setTimeout(() => kEl.classList.remove('pressed'), 110); }

  if (ev.ctrlKey && ev.shiftKey && ev.code === 'KeyL') {
    ev.preventDefault(); convertCurrentLine(); return;
  }
  if (ev.key === 'Tab' && offering) {
    ev.preventDefault();
    const pos = editor.selectionStart ?? editor.value.length;
    replaceRange(pos, pos, offering.suggestion);
    addLog('is-sug', 'ACCEPT', `+${offering.suggestion}`);
    offering = null; hideHud();
    clearTimeout(pauseTimer); pauseTimer = setTimeout(runPausePredict, 240);
    return;
  }
  if (ev.key === 'Backspace' && lastFix && (performance.now() - lastFix.ts) < 3500) {
    const pos = editor.selectionStart ?? editor.value.length;
    const expected = lastFix.newWord + ' ';
    if (editor.value.slice(pos - expected.length, pos) === expected) {
      ev.preventDefault();
      replaceRange(pos - expected.length, pos, lastFix.oldWord + ' ');
      addLog('', 'REVERT', `${lastFix.newWord} → ${lastFix.oldWord}`);
      showHud('', 'UNDO', `Возвращено: ${lastFix.oldWord}`, '', 1800);
      lastFix = null; return;
    }
  }
  if (ev.key === ' ' && handleSpaceFix()) {
    ev.preventDefault();
    clearTimeout(pauseTimer); pauseTimer = setTimeout(runPausePredict, 260);
    return;
  }
  if (ev.key === 'Enter' && !ev.shiftKey && handleEnterGuard()) {
    ev.preventDefault(); return;
  }
  offering = null; hideHud();
  clearTimeout(pauseTimer); pauseTimer = setTimeout(runPausePredict, 240);
});

for (const [id, key] of [['opt-autofix','autofix'],['opt-eyo','eyo'],['opt-grammar','grammar'],['opt-layout','layout'],['opt-guard','guard']]) {
  document.getElementById(id).addEventListener('change', (e) => { eng.opts[key] = e.target.checked; eng.syncOptions(); });
}
document.getElementById('btn-convert').addEventListener('click', convertCurrentLine);
document.getElementById('btn-clear').addEventListener('click', () => {
  editor.value = ''; offering = null; lastFix = null; hideHud(); paintPredictions([], curLang, false); editor.focus();
});

async function runDemo(text, triggerPause, triggerEnter) {
  if (!eng.ready) return;
  editor.value = ''; editor.focus(); offering = null; hideHud();
  for (const ch of text) {
    if (ch === ' ') {
      if (!handleSpaceFix()) replaceRange(editor.value.length, editor.value.length, ' ');
    } else {
      replaceRange(editor.value.length, editor.value.length, ch);
    }
    await new Promise((r) => setTimeout(r, 32));
  }
  if (triggerPause) runPausePredict();
  if (triggerEnter) handleEnterGuard();
}
document.querySelectorAll('.chip[data-demo]').forEach((btn) => {
  btn.addEventListener('click', () => runDemo(btn.dataset.demo, btn.dataset.pause === '1', btn.dataset.enter === '1'));
});

buildKeyboard();
eng.init((pct, msg) => {
  loadPill.textContent = msg;
  if (pct >= 100) loadPill.className = 'pill pill-ready';
}).then(() => addLog('is-fix', 'WASM', 'Движок готов: 100% локально в браузере (0 Б в облако)'))
  .catch((err) => { loadPill.textContent = 'Ошибка загрузки WASM: ' + err.message; });
