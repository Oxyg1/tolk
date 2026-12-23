import { TolkWasmEngine, isRuChar } from './engine.js';

const DEFAULTS = { enabled: true, autofix: true, layout: true, guard: true };

function isEditableField(el) {
  if (!el || el.readOnly || el.disabled) return false;
  if (el.tagName === 'TEXTAREA') return true;
  if (el.tagName === 'INPUT') {
    const t = (el.type || 'text').toLowerCase();
    return t === 'text' || t === 'search';
  }
  return false;
}

function showToast(msg, danger = false) {
  let box = document.getElementById('__tolk_toast');
  if (!box) {
    box = document.createElement('div');
    box.id = '__tolk_toast';
    Object.assign(box.style, {
      position: 'fixed', bottom: '18px', right: '18px', zIndex: '2147483647',
      padding: '10px 16px', borderRadius: '12px', font: '600 13px/1.3 system-ui,sans-serif',
      boxShadow: '0 10px 28px rgba(0,0,0,0.45)', pointerEvents: 'none', transition: 'opacity .18s',
    });
    document.body.appendChild(box);
  }
  box.style.background = danger ? '#2B140E' : '#181310';
  box.style.color = '#F2EDE6';
  box.style.border = danger ? '1.5px solid #F4562F' : '1px solid #3D322B';
  box.textContent = msg;
  box.style.opacity = '1';
  clearTimeout(box._tm);
  box._tm = setTimeout(() => { box.style.opacity = '0'; }, danger ? 2600 : 1400);
}

export function bootTolkExtension(assetBase) {
  let cfg = { ...DEFAULTS };
  let eng = null;
  let booting = false;
  let lastFix = null;
  let guardArmedUntil = 0;

  if (globalThis.chrome?.storage?.local) {
    chrome.storage.local.get(DEFAULTS, (v) => { cfg = { ...DEFAULTS, ...v }; });
    chrome.storage.onChanged.addListener((ch) => {
      for (const [k, v] of Object.entries(ch)) cfg[k] = v.newValue;
      if (eng) Object.assign(eng.opts, { autofix: cfg.autofix, layout: cfg.layout, guard: cfg.guard });
    });
  }

  async function ensureReady() {
    if (eng?.ready || booting) return;
    booting = true;
    const e = new TolkWasmEngine();
    Object.assign(e.opts, { autofix: cfg.autofix, layout: cfg.layout, guard: cfg.guard });
    await e.init(null, null, assetBase, false);
    eng = e;
  }

  document.addEventListener('focusin', (e) => {
    if (cfg.enabled && isEditableField(e.target)) ensureReady().catch(() => {});
  }, true);

  document.addEventListener('keydown', (e) => {
    const el = e.target;
    if (!cfg.enabled || !eng?.ready || !isEditableField(el)) return;
    const pos = el.selectionStart ?? 0;
    if (pos !== (el.selectionEnd ?? 0)) return;
    const before = el.value.slice(0, pos);

    // Backspace immediately reverts last autofix
    if (e.key === 'Backspace' && lastFix && lastFix.el === el && before.endsWith(lastFix.newWord + ' ')) {
      e.preventDefault();
      const head = before.slice(0, before.length - lastFix.newWord.length - 1);
      el.value = head + lastFix.oldWord + ' ' + el.value.slice(pos);
      const np = head.length + lastFix.oldWord.length + 1;
      el.setSelectionRange(np, np);
      showToast(`Tolk откатил: ${lastFix.oldWord}`);
      lastFix = null;
      return;
    }

    // Enter Guard: hold accidental API-key / PIN send (press Enter twice to confirm)
    if (e.key === 'Enter' && cfg.guard && !e.shiftKey) {
      const hit = eng.checkGuard(before.slice(-160));
      if (hit && Date.now() > guardArmedUntil) {
        e.preventDefault();
        e.stopImmediatePropagation();
        guardArmedUntil = Date.now() + 3000;
        showToast(`Tolk Enter Guard: ${hit.reason}. Нажмите Enter ещё раз для отправки.`, true);
        return;
      }
      guardArmedUntil = 0;
      lastFix = null;
      return;
    }

    if (e.key !== ' ' || e.ctrlKey || e.altKey || e.metaKey) return;
    const m = before.match(/([^\s]+)$/);
    if (!m) return;
    const rawWord = m[1];
    const pref = before.slice(0, before.length - rawWord.length);
    let fix = null;

    if (cfg.layout && /^[A-Za-z\[\];',.`]+$/.test(rawWord)) {
      fix = eng.checkLayoutEnToRu(rawWord);
    }
    if (!fix && cfg.autofix && [...rawWord].every(isRuChar) && rawWord.length >= 2) {
      fix = eng.ruFindFix(pref.slice(-96), rawWord);
    }
    if (fix && fix.newWord && fix.newWord !== rawWord) {
      e.preventDefault();
      el.value = pref + fix.newWord + ' ' + el.value.slice(pos);
      const np = pref.length + fix.newWord.length + 1;
      el.setSelectionRange(np, np);
      el.dispatchEvent(new Event('input', { bubbles: true }));
      lastFix = { el, oldWord: rawWord, newWord: fix.newWord };
      showToast(`Tolk: ${rawWord} → ${fix.newWord}`);
    } else {
      lastFix = null;
    }
  }, true);
}
