import { TolkWasmEngine, isRuChar } from './engine.js';
import {
  applyI18n, initTabs, playKeyClick, initPipeline, refreshPipeline,
  highlightPipeline, initPhysicsLab, renderDuels, runDuels, initBenchmarks,
} from './labs.js';

const KB_ROWS = [
  [['`','ё',1],['1','1',1],['2','2',1],['3','3',1],['4','4',1],['5','5',1],['6','6',1],['7','7',1],['8','8',1],['9','9',1],['0','0',1],['-','-',1],['=','=',1],['BKSP','⌫',1.8,'Backspace']],
  [['TAB','Tab',1.4,'Tab'],['q','й',1],['w','ц',1],['e','у',1],['r','к',1],['t','е',1],['y','н',1],['u','г',1],['i','ш',1],['o','щ',1],['p','з',1],['[','х',1],[']','ъ',1],['\\','\\',1.4]],
  [['CAPS','',1.65,'Caps'],['a','ф',1],['s','ы',1],['d','в',1],['f','а',1],['g','п',1],['h','р',1],['j','о',1],['k','л',1],['l','д',1],[';','ж',1],["'",'э',1],['ENTER','↵',2.15,'Enter']],
  [['SHIFT','',2.1,'Shift'],['z','я',1],['x','ч',1],['c','с',1],['v','м',1],['b','и',1],['n','т',1],['m','ь',1],[',','б',1],['.','ю',1],['/','.',1],['RSH','',1.9,'Shift']],
  [['CTRL','',1.3,'Ctrl'],['ALT','',1.2,'Alt'],['SPACE','Пробел',6.4,' '],['ALT','',1.2,'Alt'],['CTRL','',1.3,'Ctrl']],
];

const $ = (id) => document.getElementById(id);
const editor = $('editor');
const ghostLayer = $('ghost-layer');
const statusChip = $('status-chip');
const statusText = $('status-text');
const perfPill = $('perf-pill');
const langBadge = $('lang-badge');
const hudPill = $('hud-pill');
const hudKind = $('hud-kind');
const hudMain = $('hud-main');
const hudSub = $('hud-sub');
const lastEvent = $('last-event');

const eng = new TolkWasmEngine();
const keyEls = new Map();
let uiLang = 'ru';
let kbMode = 'top3';
let currentLang = 'ru';
let curSug = null;
let lastInspect = null;
let lastWordFix = null;
let guardHoldText = null;
let guardHoldUntil = 0;
let pauseTimer = null;
let hudTimer = null;

const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const soundOn = () => Boolean($('opt-sound')?.checked);

function setEvent(kind, tag, text) {
  if (!lastEvent) return;
  lastEvent.className = `last-event is-${kind}`;
  lastEvent.innerHTML = `<b>${esc(tag)}</b> ${esc(text)}`;
}

function showHud(kind, main, sub, isHold = false, autoHideMs = 0) {
  clearTimeout(hudTimer);
  hudKind.textContent = kind;
  hudMain.textContent = main;
  hudSub.textContent = sub || '';
  hudPill.classList.toggle('is-hold', isHold);
  hudPill.classList.remove('hidden');
  if (autoHideMs > 0) hudTimer = setTimeout(hideHud, autoHideMs);
}

function hideHud() {
  clearTimeout(hudTimer);
  hudPill.classList.add('hidden');
}

function updateGhost() {
  const val = editor.value;
  const atEnd = editor.selectionStart === val.length && editor.selectionEnd === val.length;
  const suf = (atEnd && curSug?.suggestion) ? curSug.suggestion : '';
  ghostLayer.innerHTML = esc(val) + (suf ? `<span class="ghost-suf">${esc(suf)}</span>` : '');
  ghostLayer.scrollTop = editor.scrollTop;
}

function syncStatusText() {
  if (!eng.ready) return;
  if (eng.phraseReady) {
    statusText.textContent = uiLang === 'en' ? '4 neural nets active · 0 B sent' : '4 нейросети активны · 0 Б в сеть';
    statusChip.classList.add('ready');
  } else {
    statusText.textContent = uiLang === 'en' ? 'Core ready · loading RuPhrase v3...' : 'Ядро готово · загрузка RuPhrase v3...';
  }
}

function paintKey(code, bg, border, pctText = '') {
  const el = keyEls.get(code);
  if (!el) return;
  if (!bg) {
    el.classList.remove('glow', 'has-pct');
    el.style.background = ''; el.style.borderColor = '';
    el.querySelector('.k-pct').textContent = '';
    return;
  }
  el.classList.add('glow');
  el.classList.toggle('has-pct', Boolean(pctText));
  el.style.background = bg; el.style.borderColor = border;
  el.querySelector('.k-pct').textContent = pctText;
}

function renderRgb() {
  for (const code of keyEls.keys()) paintKey(code, null, null);
  const chars = lastInspect?.chars || [];
  if (kbMode === 'heatmap' && chars.length) {
    const maxP = Math.max(chars[0][1] || 0.01, 0.01);
    chars.forEach(([ch, p], idx) => {
      const code = ch === ' ' ? ' ' : ch.toLowerCase();
      if (!keyEls.has(code)) return;
      const t = Math.pow(Math.min(1, p / maxP), 0.55);
      if (t < 0.06) return;
      const pctNum = Math.round(p * 100);
      const pct = (pctNum >= 1 && (p >= 0.02 || idx < 6)) ? `${pctNum}%` : '';
      paintKey(code, `rgba(244,86,47,${(0.12 + 0.68 * t).toFixed(2)})`, `rgba(255,138,107,${(0.25 + 0.72 * t).toFixed(2)})`, pct);
    });
  } else {
    const pal = [['rgba(244,86,47,0.58)', '#f4562f'], ['rgba(234,139,47,0.42)', '#ea8b2f'], ['rgba(180,105,52,0.30)', '#b46934']];
    chars.slice(0, 3).forEach(([ch, p], i) => {
      const code = ch === ' ' ? ' ' : ch.toLowerCase();
      const pctNum = Math.round(p * 100);
      paintKey(code, pal[i][0], pal[i][1], pctNum >= 1 ? `${pctNum}%` : '');
    });
  }
  if (curSug?.suggestion) paintKey('Tab', 'rgba(34, 197, 94, 0.38)', '#22c55e', '');
  if (guardHoldText && Date.now() < guardHoldUntil) paintKey('Enter', 'rgba(239, 68, 68, 0.50)', '#ef4444', '');
}

function flashKey(code, bg = 'rgba(34,197,94,0.36)', bd = '#22c55e', ms = 360) {
  paintKey(code, bg, bd);
  setTimeout(renderRgb, ms);
}

function renderBars(container, items, isWord = false) {
  container.innerHTML = '';
  if (!items || !items.length) {
    container.innerHTML = `<span class="tok-empty">${uiLang === 'en' ? 'Waiting for context...' : 'Ожидание контекста...'}</span>`;
    return;
  }
  const maxP = Math.max(items[0][1] || 0.01, 0.01);
  items.slice(0, 4).forEach(([lbl, p]) => {
    const row = document.createElement('div'); row.className = 'bar-row';
    const k = document.createElement('span'); k.className = 'bar-key'; k.textContent = lbl === ' ' ? 'SPACE' : lbl;
    const tr = document.createElement('div'); tr.className = 'bar-track';
    const fl = document.createElement('div'); fl.className = 'bar-fill' + (isWord ? ' word' : '');
    fl.style.width = `${Math.max(2, Math.round((p / maxP) * 100))}%`;
    tr.appendChild(fl);
    const pc = document.createElement('span'); pc.className = 'bar-pct';
    pc.textContent = `${(p * 100).toFixed(p < 0.095 ? 1 : 0)}%`;
    row.append(k, tr, pc);
    container.appendChild(row);
  });
}

function updateGuardMeter(line) {
  const gt = eng.guardTelemetry(line);
  const valEl = $('xr-guard-val');
  const fillEl = $('xr-guard-fill');
  if (!valEl || !fillEl) return;
  const pct = gt.secret ? 100 : Math.min(100, Math.round(gt.score * 100));
  valEl.textContent = gt.secret ? `SECRET / ${gt.thr.toFixed(2)}` : `${gt.score.toFixed(2)} / ${gt.thr.toFixed(2)}`;
  fillEl.style.width = `${pct}%`;
  fillEl.classList.toggle('hot', gt.secret || gt.score >= gt.thr);
  fillEl.classList.toggle('warn', !gt.secret && gt.score >= 0.45 && gt.score < gt.thr);
}

function renderXRay(lineOverride = null, langOverride = null) {
  if (!eng.ready) return;
  const raw = lineOverride !== null ? lineOverride : editor.value;
  const line = raw.split('\n').pop() || '';
  const lang = langOverride || currentLang;
  const info = eng.inspectNext(line, lang);
  if (!info) return;
  lastInspect = info;
  perfPill.textContent = `${info.ms.toFixed(1)} ms`;
  $('xr-entropy').textContent = `H = ${info.entropy.toFixed(2)} ${uiLang === 'en' ? 'bits' : 'бит'}`;
  $('xr-char-model').textContent = lang === 'ru' ? 'RuCore v3' : 'EnCore v1';

  const tokBox = $('xr-tokens');
  tokBox.innerHTML = '';
  const toks = info.tokens && info.tokens.length ? info.tokens : [['<BOS>', 0]];
  toks.slice(-6).forEach(([t, id], i) => {
    const sp = document.createElement('span');
    sp.className = 'tok' + (i === 0 && id === 0 ? ' bos' : '');
    sp.innerHTML = `${esc(t)}<small>#${id}</small>`;
    tokBox.appendChild(sp);
  });

  renderBars($('xr-char-bars'), info.chars || [], false);
  const wordBox = $('xr-word-bars');
  if (lang === 'en') {
    wordBox.innerHTML = `<span class="tok-empty">${uiLang === 'en' ? 'English mode: EnCore v1' : 'EN-режим: EnCore v1'}</span>`;
  } else if (!eng.phraseReady) {
    wordBox.innerHTML = `<span class="tok-empty">${uiLang === 'en' ? 'Loading RuPhrase v3...' : 'Загрузка RuPhrase v3...'}</span>`;
  } else {
    renderBars(wordBox, info.words || [], true);
  }
  updateGuardMeter(line);
  renderRgb();
}

function renderDuelBox(data, badgeOverride = null) {
  const box = $('xr-duel');
  const kindEl = $('xr-duel-kind');
  if (!box || !kindEl || !data) return;
  kindEl.textContent = (badgeOverride || data.kind || 'CHECK').toUpperCase();
  const cands = (data.cands || []).slice(0, 3);
  if (!cands.length) { box.innerHTML = ''; return; }
  const rows = cands.map((c) => {
    const win = data.winner && c.w === data.winner;
    const pct = Math.max(2, Math.round((typeof c.prob === 'number' ? c.prob : 0) * 100));
    return `<div class="duel-row${win ? ' win' : ''}"><span>${esc(c.w)}</span><div class="bar-track"><div class="bar-fill" style="width:${pct}%"></div></div><span class="bar-pct">${pct}%</span></div>`;
  }).join('');
  const top = cands[0];
  const meta = `<div class="duel-meta">Phys ${Number(top.eb || 0).toFixed(1)} · Core ${Number(top.core || 0).toFixed(1)} · Phr ${Number(top.phr || 0).toFixed(1)}</div>`;
  box.innerHTML = rows + meta;
}

function buildKeyboard() {
  const kb = $('keyboard');
  kb.innerHTML = '';
  keyEls.clear();
  for (const row of KB_ROWS) {
    const rowEl = document.createElement('div');
    rowEl.className = 'kb-row';
    for (const [en, ru, u, special] of row) {
      const btn = document.createElement('button');
      btn.type = 'button'; btn.className = 'key';
      btn.style.setProperty('--u', String(u));
      btn.innerHTML = `<span class="k-en">${esc(en)}</span><span class="k-ru">${esc(ru)}</span><span class="k-pct"></span>`;
      const code = special || en.toLowerCase();
      btn.addEventListener('click', () => handleVirtualKey(en, ru, special));
      rowEl.appendChild(btn);
      keyEls.set(code, btn);
      if (ru && ru.length === 1 && !special) keyEls.set(ru.toLowerCase(), btn);
    }
    kb.appendChild(rowEl);
  }
}

function handleVirtualKey(en, ru, special) {
  editor.focus();
  if (soundOn()) playKeyClick('normal');
  if (special === 'Backspace') { editor.value = editor.value.slice(0, -1); onTextChanged(); return; }
  if (special === 'Tab') { acceptSuggestion(); return; }
  if (special === 'Enter') { handleEnter(); return; }
  if (special === ' ') { handleSpace(); return; }
  if (special) return;
  const ch = currentLang === 'ru' ? (ru || en) : en;
  if (ch.length === 1) { editor.value += ch; onTextChanged(); }
}

function getLineWord() {
  const pos = editor.selectionStart;
  const before = editor.value.slice(0, pos);
  const line = before.split('\n').pop() || '';
  const m = line.match(/([а-яА-ЯёЁa-zA-Z-]+)$/);
  return { pos, before, after: editor.value.slice(pos), line, word: m ? m[1] : '' };
}

function acceptSuggestion() {
  if (!curSug?.suggestion) return false;
  const { pos, before, after } = getLineWord();
  editor.value = before + curSug.suggestion + after;
  const np = pos + curSug.suggestion.length;
  editor.setSelectionRange(np, np);
  setEvent('sug', 'TAB', `+«${curSug.suggestion}» (${curSug.conf}%)`);
  if (soundOn()) playKeyClick('fix');
  curSug = null; hideHud(); updateGhost();
  highlightPipeline(['input', 'neural']);
  renderXRay();
  return true;
}

function runPauseComplete() {
  if (!eng.ready) return;
  const { line, word } = getLineWord();
  if (line.trim().length < 2) { curSug = null; hideHud(); updateGhost(); return; }
  const res = eng.complete(line, word, currentLang);
  renderXRay();
  if (res.offering && res.suggestion) {
    curSug = res;
    showHud('TAB', res.suggestion, `${res.conf}%`);
    highlightPipeline(['input', 'neural']);
  } else {
    curSug = null; hideHud();
  }
  updateGhost(); renderRgb();
}

function handleSpace(delim = ' ') {
  const pos = editor.selectionStart;
  const before = editor.value.slice(0, pos);
  const after = editor.value.slice(pos);
  const line = before.split('\n').pop() || '';
  const m = line.match(/([^\s]+)$/);
  const isPunct = delim !== ' ';
  let newBefore = before;
  let fixedLabel = null;

  if (eng.ready && m) {
    const rawW = m[1];
    const beforeW = line.slice(0, line.length - rawW.length);
    const hasRu = [...rawW].some(isRuChar);
    const hasEn = /[a-zA-Z]/.test(rawW);
    const punctOk = !isPunct || (
      hasRu && !hasEn
      && /^[а-яА-ЯёЁ]+$/.test(rawW)
      && (delim !== '.' || rawW.length >= 4)
    );
    let finalW = rawW;

    const layRuEn = (!isPunct && hasRu) ? eng.checkLayoutRuToEnPriority(rawW) : null;
    const layEnRu = (!isPunct && !layRuEn && hasEn && !hasRu) ? eng.checkLayoutEnToRu(rawW) : null;
    const lay = layRuEn || layEnRu;

    const prevFixBeforeCur = lastWordFix;
    if (lay) {
      lastWordFix = null; eng.resetAmbig();
      newBefore = before.slice(0, before.length - rawW.length) + lay.newWord;
      finalW = lay.newWord; currentLang = lay.targetLang;
      langBadge.textContent = currentLang.toUpperCase();
      fixedLabel = `${rawW} → ${lay.newWord}`;
      setEvent('fix', 'LAYOUT', fixedLabel);
      renderDuelBox({ kind: 'layout', winner: lay.newWord, cands: [{ w: lay.newWord, eb: 3.0, core: 0, phr: 0, prob: 0.98 }, { w: rawW, eb: 0, core: -9, phr: 0, prob: 0.02 }] }, layRuEn ? 'RU→EN' : 'EN→RU');
      highlightPipeline(['input', 'layout']);
    } else if (eng.opts.autofix && (hasRu || hasEn) && punctOk) {
      const spFix = hasRu ? eng.ruFixSpacePair(beforeW, lastWordFix, rawW) : null;
      if (spFix) {
        lastWordFix = null; eng.resetAmbig();
        newBefore = before.slice(0, before.length - spFix.oldWord.length) + spFix.newWord;
        finalW = spFix.newWord; fixedLabel = `${spFix.oldWord} → ${spFix.newWord}`;
        setEvent('fix', 'SPACE', `${fixedLabel} (${spFix.conf}% · ${spFix.ms.toFixed(1)} ms)`);
        renderDuelBox({ kind: 'space', winner: spFix.newWord, cands: [{ w: spFix.newWord, eb: 2.6, core: 0, phr: 0, prob: spFix.conf / 100 }, { w: spFix.oldWord, eb: 0, core: -9, phr: 0, prob: 1 - spFix.conf / 100 }] }, 'SPACE');
        highlightPipeline(['input', 'hash', 'physics', 'neural']);
      } else {
        const fix = hasRu ? eng.ruFindFix(beforeW, rawW) : eng.enFindFix(beforeW, rawW);
        if (hasRu) { const insp = eng.inspectFix(beforeW, rawW); if (insp?.cands?.length) renderDuelBox(insp); }
        if (fix && fix.newWord !== rawW) {
          newBefore = before.slice(0, before.length - rawW.length) + fix.newWord;
          finalW = fix.newWord; fixedLabel = `${rawW} → ${fix.newWord}`;
          lastWordFix = [rawW, fix.newWord];
          setEvent('fix', 'FIX', `${fixedLabel} (${fix.conf}% · ${fix.ms.toFixed(1)} ms)`);
          highlightPipeline(['input', 'hash', 'physics', 'neural']);
        } else {
          lastWordFix = null;
          highlightPipeline(['input', 'hash']);
        }
      }
    }

    if (eng.opts.autofix && punctOk && [...finalW].some(isRuChar)) {
      const rc = eng.ruRecheckPrev(beforeW, prevFixBeforeCur, finalW);
      if (rc) {
        const idx = newBefore.lastIndexOf(rc.oldWord);
        if (idx >= 0 && idx + rc.oldWord.length === newBefore.length) {
          newBefore = newBefore.slice(0, idx) + rc.newWord;
          fixedLabel = `${rc.oldWord} → ${rc.newWord}`;
          setEvent('fix', 'RIGHT-CTX', `${fixedLabel} (${rc.conf}% · ${rc.ms.toFixed(1)} ms)`);
          renderDuelBox({ kind: 'context', winner: rc.newWord, cands: [{ w: rc.newWord, eb: 2.5, core: 0, phr: 2.4, prob: rc.conf / 100 }, { w: rc.oldWord, eb: 0, core: 0, phr: -1.8, prob: 1 - rc.conf / 100 }] }, 'RIGHT-CTX');
          highlightPipeline(['input', 'neural', 'context']);
        }
      } else {
        const pair = eng.checkPostPair(beforeW, finalW);
        if (pair) {
          const idx = newBefore.lastIndexOf(pair.oldWord);
          if (idx >= 0 && idx + pair.oldWord.length === newBefore.length) {
            newBefore = newBefore.slice(0, idx) + pair.newWord;
            fixedLabel = `${pair.oldWord} → ${pair.newWord}`;
            setEvent('fix', 'CONTEXT', fixedLabel);
            renderDuelBox({ kind: 'context', winner: pair.newWord, cands: [{ w: pair.newWord, eb: 2.5, core: 0, phr: 2.4, prob: 0.98 }, { w: pair.oldWord, eb: 0, core: 0, phr: -1.8, prob: 0.02 }] }, 'PAIR');
            highlightPipeline(['input', 'neural', 'context']);
          }
        }
      }
    }
  }

  if (isPunct) { lastWordFix = null; eng.resetAmbig(); }
  editor.value = newBefore + delim + after;
  const np = newBefore.length + delim.length;
  editor.setSelectionRange(np, np);
  curSug = null;
  if (fixedLabel) {
    showHud('FIX', fixedLabel, '', false, 2000);
    if (soundOn()) playKeyClick('fix');
    flashKey(delim === ' ' ? ' ' : delim, 'rgba(34,197,94,0.36)', '#22c55e', 420);
  } else { hideHud(); }
  onTextChanged();
}

function handleEnter() {
  const { pos, before, after, line } = getLineWord();
  if (eng.ready && line.trim()) {
    const g = eng.checkGuard(line);
    if (g && !(guardHoldText === line && Date.now() < guardHoldUntil)) {
      guardHoldText = line;
      guardHoldUntil = Date.now() + 3500;
      const msg = uiLang === 'en' ? `HOLD: ${g.reason}` : `УДЕРЖАНО: ${g.reason}`;
      showHud('GUARD', msg, uiLang === 'en' ? 'Enter 2x' : 'Enter ещё раз', true, 3500);
      setEvent('hold', 'GUARD', `${g.reason} (${g.score.toFixed(2)} >= ${g.thr.toFixed(2)})`);
      highlightPipeline(['input', 'context']);
      if (soundOn()) playKeyClick('guard');
      updateGuardMeter(line); renderRgb();
      return;
    }
  }
  guardHoldText = null;
  eng.resetAmbig();
  editor.value = before + '\n' + after;
  editor.setSelectionRange(pos + 1, pos + 1);
  curSug = null; hideHud(); onTextChanged();
}

function convertActiveLine() {
  const s = editor.selectionStart, e = editor.selectionEnd, hasSel = e > s;
  const src = hasSel ? editor.value.slice(s, e) : editor.value;
  if (!src.trim()) return;
  const res = eng.convertSelection(src);
  editor.value = hasSel ? editor.value.slice(0, s) + res.text + editor.value.slice(e) : res.text;
  currentLang = res.lang; langBadge.textContent = currentLang.toUpperCase();
  setEvent('fix', 'LINE', `${src.trim().slice(0, 24)} → ${res.text.trim().slice(0, 24)}`);
  highlightPipeline(['input', 'layout']);
  onTextChanged();
}

function onTextChanged() {
  const { line } = getLineWord();
  const ruCnt = (line.match(/[а-яА-ЯёЁ]/g) || []).length;
  const enCnt = (line.match(/[a-zA-Z]/g) || []).length;
  if (ruCnt > 0 || enCnt > 0) { currentLang = ruCnt >= enCnt ? 'ru' : 'en'; langBadge.textContent = currentLang.toUpperCase(); }
  updateGhost(); clearTimeout(pauseTimer); renderXRay();
  pauseTimer = setTimeout(runPauseComplete, 210);
}

async function runDemo(text, pauseAfter, triggerEnter) {
  if (!eng.ready) return;
  editor.value = ''; curSug = null; hideHud(); editor.focus();
  const tokens = text.split(' ');
  for (let i = 0; i < tokens.length; i++) {
    if (tokens[i]) {
      editor.value += tokens[i];
      editor.setSelectionRange(editor.value.length, editor.value.length);
      onTextChanged();
      await new Promise((r) => setTimeout(r, 90));
    }
    if (i < tokens.length - 1) { handleSpace(); await new Promise((r) => setTimeout(r, 120)); }
  }
  if (pauseAfter) setTimeout(runPauseComplete, 170);
  if (triggerEnter) setTimeout(handleEnter, 160);
}

editor.addEventListener('keydown', (e) => {
  if (e.ctrlKey && e.shiftKey && (e.key === 'L' || e.key === 'l' || e.code === 'KeyL')) { e.preventDefault(); convertActiveLine(); return; }
  if (e.key === 'Tab' && curSug?.suggestion) { e.preventDefault(); acceptSuggestion(); return; }
  if (e.key === ' ' && !e.ctrlKey && !e.altKey) { e.preventDefault(); handleSpace(' '); return; }
  if ((e.key === ',' || e.key === '.' || e.key === '!' || e.key === '?' || e.key === ';' || e.key === ':') && !e.ctrlKey && !e.altKey && currentLang === 'ru') {
    e.preventDefault(); handleSpace(e.key); return;
  }
  if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); handleEnter(); return; }
  if (soundOn() && e.key.length === 1) playKeyClick('normal');
  const kEl = keyEls.get(e.key.toLowerCase());
  if (kEl) { kEl.classList.add('pressed'); setTimeout(() => kEl.classList.remove('pressed'), 95); }
});
editor.addEventListener('input', onTextChanged);
editor.addEventListener('scroll', () => { ghostLayer.scrollTop = editor.scrollTop; });

document.querySelectorAll('.chip[data-demo]').forEach((btn) => {
  btn.addEventListener('click', () => runDemo(btn.dataset.demo, btn.dataset.pause === '1', btn.dataset.enter === '1'));
});
$('btn-opts').addEventListener('click', () => {
  const dr = $('opts-drawer');
  const open = dr.classList.toggle('hidden') === false;
  $('btn-opts').setAttribute('aria-expanded', String(open));
});
$('btn-convert').addEventListener('click', convertActiveLine);
$('btn-clear').addEventListener('click', () => {
  editor.value = ''; curSug = null; guardHoldText = null; hideHud(); updateGhost();
  renderXRay('доброе ', 'ru');
});
for (const [id, key] of [['opt-autofix','autofix'],['opt-eyo','eyo'],['opt-grammar','grammar'],['opt-layout','layout'],['opt-guard','guard']]) {
  $(id).addEventListener('change', (e) => { eng.opts[key] = e.target.checked; eng.syncOptions(); });
}
document.querySelectorAll('.ls-btn').forEach((btn) => {
  btn.addEventListener('click', () => {
    uiLang = btn.dataset.uiLang || 'ru';
    document.querySelectorAll('.ls-btn').forEach((b) => b.classList.toggle('active', b === btn));
    applyI18n(uiLang); syncStatusText(); refreshPipeline(); renderDuels(eng); initBenchmarks();
    renderXRay(editor.value ? null : 'доброе ', editor.value ? null : 'ru');
  });
});
document.querySelectorAll('.km-btn').forEach((btn) => {
  btn.addEventListener('click', () => {
    kbMode = btn.dataset.kbMode || 'top3';
    document.querySelectorAll('.km-btn').forEach((b) => b.classList.toggle('active', b === btn));
    renderRgb();
  });
});
$('btn-run-duels').addEventListener('click', () => runDuels(eng));

buildKeyboard(); initTabs(); initPipeline(() => uiLang); initPhysicsLab(); renderDuels(eng); initBenchmarks();

eng.init(
  (pct, label) => { statusText.textContent = label; if (pct >= 100 && eng.phraseReady) syncStatusText(); },
  (tag, state) => {
    if (tag === 'encore' && state === 'ready') {
      syncStatusText();
      renderXRay('доброе ', 'ru');
      const sample = eng.inspectFix('надо ', 'учится');
      if (sample) renderDuelBox(sample, 'учится');
      highlightPipeline(['input', 'hash', 'neural']);
    }
    if (tag === 'ruphrase' && state === 'ready') {
      syncStatusText();
      renderXRay(editor.value ? null : 'доброе ', editor.value ? null : 'ru');
      if (!editor.value) {
        const sample = eng.inspectFix('надо ', 'учится');
        if (sample) renderDuelBox(sample, 'учится');
      }
      runDuels(eng);
    }
  }
).catch((err) => { statusText.textContent = `WASM Error: ${err.message}`; });
