// Zero-dependency WebAssembly bridge for Tolk (RU + EN SwiGLU+RoPE Transformers)
const enc = new TextEncoder();
const dec = new TextDecoder();

const EN_CHARS = "`qwertyuiop[]asdfghjkl;'zxcvbnm,.~QWERTYUIOP{}ASDFGHJKL:\"ZXCVBNM<>";
const RU_CHARS = "ёйцукенгшщзхъфывапролджэячсмитьбюЁЙЦУКЕНГШЩЗХЪФЫВАПРОЛДЖЭЯЧСМИТЬБЮ";
const EN2RU = Object.fromEntries([...EN_CHARS].map((c, i) => [c, RU_CHARS[i]]));
const RU2EN = Object.fromEntries([...RU_CHARS].map((c, i) => [c, EN_CHARS[i]]));
const EN2RU_LINE = { ...EN2RU, '/': '.', '?': ',', '&': '?', '^': ':', '$': ';' };
const RU2EN_LINE = { ...RU2EN, '.': '/', ',': '?', '?': '&', ':': '^', ';': '$' };

const SECRET_RE = /(?:пин|pin|парол\w*|pass\w*|код|code|cvv|cvc|карт\w*|токен|token|ключ|key|секрет|secret)(?:\s+[а-яёa-z_-]{1,16}){0,3}\s*[:=\-]?\s*\S*\d{3,}|\b(?:\d[ -]?){13,19}\b|\b(?:sk-(?:proj-|ant-)?[a-zA-Z0-9_\-]{16,}|sk_(?:live|test)_[a-zA-Z0-9]{16,}|gh[ps]_[a-zA-Z0-9]{20,}|hf_[a-zA-Z0-9]{20,}|AIza[0-9A-Za-z_\-]{20,}|AKIA[0-9A-Z]{16})\b/i;

const CLOTHES = new Set([
  'куртку','шапку','пальто','кофту','штаны','кроссовки','очки','маску','футболку','джинсы',
  'свитер','платье','рубашку','туфли','ботинки','перчатки','наушники','костюм','пиджак','носки',
  'шорты','кепку','шубу','кеды','толстовку','худи','ремень','галстук','кольцо','часы','одежду',
]);
const ODET_MAP = {
  'одеть':'надеть','одел':'надел','одела':'надела','одели':'надели','одену':'надену',
  'оденешь':'наденешь','оденет':'наденет','оденем':'наденем','одень':'надень','оденьте':'наденьте',
};

export const isRuChar = (ch) => /[а-яА-ЯёЁ]/.test(ch);
const normRu = (s) => s.toLowerCase().replace(/ё/g, 'е');

export class TolkWasmEngine {
  constructor() {
    this.w = null;
    this.mem = null;
    this.ready = false;
    this.phraseReady = false;
    this.opts = { eyo: true, grammar: true, multiWord: true, autofix: true, layout: true, guard: true };
  }

  _writeBytes(bytes) {
    const ptr = this.w.wasm_alloc(bytes.length);
    new Uint8Array(this.mem.buffer, ptr, bytes.length).set(bytes);
    return ptr;
  }

  _withStr(str, fn) {
    const b = enc.encode(str);
    const ptr = b.length ? this._writeBytes(b) : 0;
    try { return fn(ptr, b.length); }
    finally { if (ptr) this.w.wasm_free(ptr, b.length); }
  }

  _readRes(len) {
    if (!len) return '';
    const ptr = this.w.wasm_res_ptr();
    return dec.decode(new Uint8Array(this.mem.buffer, ptr, len));
  }

  async loadBlob(kind, url, onStep) {
    const resp = await fetch(url);
    if (!resp.ok) throw new Error(`HTTP ${resp.status} for ${url}`);
    const bytes = new Uint8Array(await resp.arrayBuffer());
    const ptr = this._writeBytes(bytes);
    try { this.w.wasm_load_blob(kind, ptr, bytes.length); }
    finally { this.w.wasm_free(ptr, bytes.length); }
    if (onStep) onStep(bytes.length);
  }

  async init(onProgress, onModelState, assetBase = './assets', loadPhrase = true) {
    onProgress?.(5, 'Компиляция Rust WebAssembly...');
    const resp = await fetch(`${assetBase}/tolk.wasm`);
    const wasmBytes = await resp.arrayBuffer();
    const { instance } = await WebAssembly.instantiate(wasmBytes, {});
    this.w = instance.exports;
    this.mem = this.w.memory;
    this.w.wasm_init();

    const fastFiles = [
      [3, `${assetBase}/ru_dict_nat.bin`, 'Русский словарь (115K)...', 24, null],
      [1, `${assetBase}/ru_core_nat.bin`, 'RuCore v3 (3.5 МБ)...', 56, 'rucore'],
      [5, `${assetBase}/ru_eyo_nat.bin`, 'База ё-фикатора (3 641 слово)...', 66, null],
      [6, `${assetBase}/ru_guard.bin`, 'RuGuard INT8 (512 КиБ)...', 72, 'guard'],
      [8, `${assetBase}/en_dict_nat.bin`, 'Английский словарь (45K)...', 84, null],
      [7, `${assetBase}/en_core_nat.bin`, 'EnCore v1 (545 КБ)...', 96, 'encore'],
    ];
    for (const [kind, url, label, pct, tag] of fastFiles) {
      onProgress?.(pct, label);
      await this.loadBlob(kind, url);
      if (tag) onModelState?.(tag, 'ready');
    }
    this.syncOptions();
    this.ready = true;
    if (!loadPhrase) {
      onProgress?.(100, 'Ядро Tolk готово · 0 Б в сеть');
      return;
    }
    onModelState?.('ruphrase', 'loading');
    onProgress?.(100, 'Ядро готово · загружаю RuPhrase v3 (15.8 МБ)...');

    this.loadBlob(2, `${assetBase}/ru_phrase_nat.bin`).then(() => {
      this.phraseReady = true;
      onModelState?.('ruphrase', 'ready');
      onProgress?.(100, '4 нейросети активны · 0 Б в сеть');
    }).catch(() => onModelState?.('ruphrase', 'err'));
  }

  syncOptions() {
    if (!this.w) return;
    this.w.wasm_set_options(this.opts.eyo ? 1 : 0, this.opts.grammar ? 1 : 0, this.opts.multiWord ? 1 : 0);
  }

  ruIsValid(word) {
    return this._withStr(word, (p, n) => this.w.wasm_ru_is_valid(p, n) === 1);
  }

  ruFreq(word) {
    return this._withStr(word, (p, n) => this.w.wasm_ru_freq(p, n));
  }

  enIsValid(word) {
    return this._withStr(word, (p, n) => this.w.wasm_en_is_valid(p, n) === 1);
  }

  ruFindFix(prefixBefore, word) {
    const t0 = performance.now();
    const raw = this._withStr(prefixBefore, (pp, pn) =>
      this._withStr(word, (wp, wn) => this._readRes(this.w.wasm_ru_find_fix(pp, pn, wp, wn)))
    );
    const ms = performance.now() - t0;
    if (raw && raw.includes('|')) {
      const idx = raw.lastIndexOf('|');
      return { oldWord: word, newWord: raw.slice(0, idx), conf: Number(raw.slice(idx + 1)), ms };
    }
    return null;
  }

  ruFixSpacePair(lineBeforeWord, prevRawHint, word) {
    if (!this.ready || !this.w.wasm_ru_fix_space_pair) return null;
    if (!lineBeforeWord.endsWith(' ')) return null;
    const before = lineBeforeWord.slice(0, -1);
    let prevDisp = '', prevRaw = '', prefBeforePrev = '';
    if (prevRawHint && before.endsWith(prevRawHint[1])) {
      const idx0 = before.length - prevRawHint[1].length;
      if (idx0 === 0 || !isRuChar(before[idx0 - 1])) {
        prevDisp = prevRawHint[1];
        prevRaw = prevRawHint[0];
        prefBeforePrev = before.slice(0, idx0);
      }
    }
    if (!prevDisp) {
      const m = before.match(/([а-яА-ЯёЁ]+)$/);
      if (!m) return null;
      prevDisp = m[1];
      prevRaw = prevDisp;
      prefBeforePrev = before.slice(0, before.length - prevDisp.length);
    }
    const t0 = performance.now();
    const raw = this._withStr(prefBeforePrev, (pp, pn) =>
      this._withStr(prevDisp, (dp, dn) =>
        this._withStr(prevRaw, (rp, rn) =>
          this._withStr(word, (wp, wn) => this._readRes(this.w.wasm_ru_fix_space_pair(pp, pn, dp, dn, rp, rn, wp, wn)))
        )
      )
    );
    const ms = performance.now() - t0;
    if (raw && raw.includes('|')) {
      const idx = raw.lastIndexOf('|');
      let rep = raw.slice(0, idx);
      if (prevDisp[0] === prevDisp[0].toUpperCase() && prevDisp[0] !== prevDisp[0].toLowerCase()) {
        rep = rep[0].toUpperCase() + rep.slice(1);
      }
      return { oldWord: `${prevDisp} ${word}`, newWord: rep, conf: Number(raw.slice(idx + 1)), ms };
    }
    return null;
  }

  ruRecheckPrev(lineBeforeWord, prevFixHint, curWord) {
    if (!this.ready || !this.w.wasm_ru_recheck_prev) return null;
    if (!lineBeforeWord.endsWith(' ')) return null;
    const before = lineBeforeWord.slice(0, -1);
    let prevDisp = '', prefBeforePrev = '';
    if (prevFixHint && before.endsWith(prevFixHint[1])) {
      const idx0 = before.length - prevFixHint[1].length;
      if (idx0 === 0 || !isRuChar(before[idx0 - 1])) {
        prevDisp = prevFixHint[1];
        prefBeforePrev = before.slice(0, idx0);
      }
    }
    if (!prevDisp) {
      const m = before.match(/([а-яА-ЯёЁ]+)$/);
      if (!m) return null;
      prevDisp = m[1];
      prefBeforePrev = before.slice(0, before.length - prevDisp.length);
    }
    const t0 = performance.now();
    const raw = this._withStr(prefBeforePrev, (pp, pn) =>
      this._withStr(prevDisp, (dp, dn) =>
        this._withStr(curWord, (cp, cn) => this._readRes(this.w.wasm_ru_recheck_prev(pp, pn, dp, dn, cp, cn)))
      )
    );
    const ms = performance.now() - t0;
    if (raw && raw.includes('|')) {
      const idx = raw.lastIndexOf('|');
      let rep = raw.slice(0, idx);
      if (prevDisp[0] === prevDisp[0].toUpperCase() && prevDisp[0] !== prevDisp[0].toLowerCase()) {
        rep = rep[0].toUpperCase() + rep.slice(1);
      }
      return { oldWord: `${prevDisp} ${curWord}`, newWord: `${rep} ${curWord}`, conf: Number(raw.slice(idx + 1)), ms };
    }
    return null;
  }

  resetAmbig() {
    if (this.w?.wasm_ru_reset_ambig) this.w.wasm_ru_reset_ambig();
  }

  enFindFix(prefixBefore, word) {
    const t0 = performance.now();
    const raw = this._withStr(prefixBefore, (pp, pn) =>
      this._withStr(word, (wp, wn) => this._readRes(this.w.wasm_en_find_fix(pp, pn, wp, wn)))
    );
    const ms = performance.now() - t0;
    if (raw && raw.includes('|')) {
      const idx = raw.lastIndexOf('|');
      return { oldWord: word, newWord: raw.slice(0, idx), conf: Number(raw.slice(idx + 1)), ms };
    }
    return null;
  }

  checkPostPair(lineBeforeWord, word) {
    const parts = lineBeforeWord.trim().split(/\s+/).filter(Boolean);
    if (!parts.length) return null;
    const prevRaw = parts[parts.length - 1];
    const prevL = prevRaw.toLowerCase();
    const nw = normRu(word);
    const gap = lineBeforeWord.match(/ +$/)?.[0];
    if (!gap || !lineBeforeWord.endsWith(prevRaw + gap)) return null;
    if (this.opts.eyo && prevL === 'все') {
      const conf = this._withStr(lineBeforeWord, (p, n) =>
        this._withStr(word, (w, m) => this.w.wasm_vsyo(p, n, w, m)));
      if (conf) {
        const rep = prevRaw.slice(0, -1) + (prevRaw.endsWith('Е') ? 'Ё' : 'ё');
        return { oldWord: prevRaw + gap + word, newWord: rep + gap + word, conf, ms: 0.05 };
      }
    }
    if (this.opts.grammar && CLOTHES.has(nw)) {
      const repBase = ODET_MAP[normRu(prevRaw)];
      if (repBase) {
        const rep = prevRaw[0] === prevRaw[0].toUpperCase() ? repBase[0].toUpperCase() + repBase.slice(1) : repBase;
        return { oldWord: `${prevRaw}${gap}${word}`, newWord: `${rep}${gap}${word}`, conf: 99, ms: 0.05 };
      }
    }
    return null;
  }

  checkLayoutEnToRu(rawWord) {
    if (!this.opts.layout || rawWord.length < 3 || rawWord.length > 24) return null;
    if (/[0-9/\\:@_#$%^&*+=<>|]/.test(rawWord)) return null;
    const low = rawWord.toLowerCase();
    if (this.enIsValid(low)) return null;
    const mapped = [...rawWord].map((c) => EN2RU[c] ?? c).join('');
    const mlow = normRu(mapped);
    if (/^[а-я]+$/.test(mlow) && this.ruIsValid(mlow)) {
      const fr = this.ruFreq(mlow);
      if (mlow.length === 3 && !/[\[\];',.`]/.test(rawWord) && fr < 800) return null;
      return { oldWord: rawWord, newWord: mapped, targetLang: 'ru', conf: 98 };
    }
    return null;
  }

  checkLayoutRuToEnPriority(rawWord) {
    if (!this.opts.layout || rawWord.length < 4 || rawWord.length > 20) return null;
    const low = normRu(rawWord);
    if (this.ruIsValid(low)) return null;
    const mapped = [...rawWord].map((c) => RU2EN[c] ?? c).join('');
    const mlow = mapped.toLowerCase();
    const hot = new Set(['github','python','docker','chrome','google','hello','world','stop','start','check','thanks','please','sorry','local','model','rust','wasm','linux','windows','macos','discord','telegram']);
    if (/^[a-z]+$/.test(mlow) && hot.has(mlow)) {
      return { oldWord: rawWord, newWord: mapped, targetLang: 'en', conf: 98 };
    }
    return null;
  }

  convertSelection(text) {
    if (!text) return { text: '', lang: 'ru' };
    const lat = (text.match(/[a-zA-Z]/g) || []).length;
    const cyr = (text.match(/[а-яА-ЯёЁ]/g) || []).length;
    const target = lat >= cyr ? 'ru' : 'en';
    const tbl = target === 'ru' ? EN2RU_LINE : RU2EN_LINE;
    const out = text.split(/(\s+)/).map((p) => {
      if (!p || /^\s+$/.test(p) || /^(https?:\/\/|www\.|@|#)/.test(p) || (p.includes('@') && p.includes('.'))) return p;
      return [...p].map((c) => tbl[c] ?? c).join('');
    }).join('');
    return { text: out, lang: target };
  }

  complete(line, word, lang) {
    const t0 = performance.now();
    const fn = lang === 'ru' ? this.w.wasm_ru_complete : this.w.wasm_en_complete;
    const raw = this._withStr(line, (lp, ln) =>
      this._withStr(word, (wp, wn) => this._readRes(fn(lp, ln, wp, wn)))
    );
    const ms = performance.now() - t0;
    if (!raw) return { offering: false, suggestion: '', conf: 0, next: [], ms, nextWord: false };
    const [kind, sug = '', confS = '0', topS = ''] = raw.split('|');
    const next = topS ? topS.split(',').filter((x) => x.includes(':')).map((x) => {
      const [ch, pc] = x.split(':');
      return [ch, Number(pc)];
    }) : [];
    return { offering: Boolean(sug), suggestion: sug, conf: Number(confS), next, ms, nextWord: kind === 'N' };
  }

  checkGuard(line) {
    if (!this.opts.guard) return null;
    if (SECRET_RE.test(line)) return { reason: 'секрет / PIN', score: 1.0, thr: 0.9, kind: 'secret' };
    const sc = this._withStr(line, (p, n) => this.w.wasm_ru_guard(p, n));
    const thr = this.w.wasm_ru_guard_thr();
    if (sc >= thr) return { reason: 'грубость', score: sc, thr, kind: 'toxic' };
    return null;
  }

  guardTelemetry(line) {
    if (!this.ready) return { score: 0, thr: 0.9, secret: false };
    const secret = SECRET_RE.test(line);
    const score = this._withStr(line, (p, n) => this.w.wasm_ru_guard(p, n));
    const thr = this.w.wasm_ru_guard_thr();
    return { score, thr, secret };
  }

  inspectNext(line, lang) {
    if (!this.ready || !this.w.wasm_inspect_next) return null;
    const t0 = performance.now();
    const raw = this._withStr(line, (lp, ln) => this._readRes(this.w.wasm_inspect_next(lp, ln, lang === 'ru' ? 1 : 0)));
    const ms = performance.now() - t0;
    try { return { ...JSON.parse(raw), ms }; } catch { return null; }
  }

  inspectFix(prefixBefore, word) {
    if (!this.ready || !this.w.wasm_inspect_fix) return null;
    const t0 = performance.now();
    const raw = this._withStr(prefixBefore, (pp, pn) =>
      this._withStr(word, (wp, wn) => this._readRes(this.w.wasm_inspect_fix(pp, pn, wp, wn)))
    );
    const ms = performance.now() - t0;
    try { return { ...JSON.parse(raw), ms }; } catch { return null; }
  }
}
