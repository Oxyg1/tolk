import { TolkWasmEngine, isRuChar } from './engine.js'
import { renderStage, playSwitchSound } from './studio-stage.js'

const $ = id => document.getElementById(id)
const all = q => [...document.querySelectorAll(q)]

const SAMPLES = {
  five: { text: 'Буду через пять минту', label: 'контекст (пять → минут)', lang: 'ru' },
  one: { text: 'Буду через одну минту', label: 'контекст (одну → минуту)', lang: 'ru' },
  typo: { text: 'Спсаибо', label: 'опечатка', lang: 'ru' },
  layout: { text: 'Ghbdtn', label: 'неверная раскладка', lang: 'en' },
  grammar: { text: 'Всё получиться', label: 'грамматика -тся/-ться', lang: 'ru' },
  tab: { text: 'Доброе', label: 'подсказка по Tab', lang: 'ru' },
  guard: { text: 'OPENAI_KEY=sk-proj-9kL2xP7mQ4vR8wN2aB', label: 'Enter Guard — нажмите Enter', lang: 'en' },
}

const LAYOUTS = {
  ru: [
    ['й','ц','у','к','е','н','г','ш','щ','з','х','ъ'],
    ['ф','ы','в','а','п','р','о','л','д','ж','э'],
    ['ё','я','ч','с','м','и','т','ь','б','ю',{ k:'Backspace', t:'⌫', c:'mod' }],
    [{ k:'Lang', t:'EN', c:'mod' },{ k:'Tab', t:'Tab', c:'mod' },{ k:' ', t:'Пробел', c:'wide' },{ k:'Enter', t:'↵', c:'mod' }],
  ],
  en: [
    ['q','w','e','r','t','y','u','i','o','p'],
    ['a','s','d','f','g','h','j','k','l'],
    ['z','x','c','v','b','n','m',{ k:'Backspace', t:'⌫', c:'mod' }],
    [{ k:'Lang', t:'RU', c:'mod' },{ k:'Tab', t:'Tab', c:'mod' },{ k:' ', t:'Space', c:'wide' },{ k:'Enter', t:'↵', c:'mod' }],
  ],
}

const eng = new TolkWasmEngine()
const keyMap = new Map()
let kbLang = 'ru'
let curSug = null
let lastWordFix = null
let undoSnap = null
let guardHold = null
let guardUntil = 0
let pauseTimer = null
let inspectTimer = null
let lastFixView = null
let lastFixedMeta = null
let lastGuardReason = ''

function updateGhost() {
  const g = $('ghost'), ed = $('input')
  if (!g || !ed) return
  if (curSug?.suggestion && ed.selectionStart === ed.value.length) {
    g.innerHTML = esc(ed.value) + `<span class="gsuf">${esc(curSug.suggestion)}</span>`
  } else {
    g.textContent = ''
  }
}

function stageCallbacks() {
  return {
    onTab: () => acceptSuggestion(),
    onEnter: () => handleEnter(),
    onPick: word => {
      const { ed, before, after, rawW } = getCursorContext()
      if (!rawW) return
      const newBefore = before.slice(0, before.length - rawW.length) + word
      undoSnap = { before: ed.value, caret: before.length }
      ed.value = newBefore + ' ' + after
      ed.setSelectionRange(newBefore.length + 1, newBefore.length + 1)
      lastFixedMeta = { word: rawW, winner: word, tag: 'Выбрано', isLayout: /[a-zA-Z]/.test(rawW) && [...word].some(isRuChar) }
      playSwitchSound('fix')
      setFeedback(`Исправлено: <s>${esc(rawW)}</s> <b>${esc(word)}</b>`, true)
      renderPanel(true)
    },
  }
}

const pct = v => (v * 100).toLocaleString('ru-RU', { maximumFractionDigits: 1 }) + '%'
const msFmt = v => v.toLocaleString('ru-RU', { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + ' мс'
const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')

function matchCase(src, rep) {
  if (!src || !rep) return rep
  if (src.length > 1 && src === src.toUpperCase() && src !== src.toLowerCase()) return rep.toUpperCase()
  if (src[0] === src[0].toUpperCase() && src[0] !== src[0].toLowerCase()) return rep[0].toUpperCase() + rep.slice(1)
  return rep
}

function setFeedback(html, showUndo = false) {
  $('feedback').innerHTML = html
  $('undo').hidden = !showUndo
}

function detectLang(text) {
  const ru = (text.match(/[а-яА-ЯёЁ]/g) || []).length
  const en = (text.match(/[a-zA-Z]/g) || []).length
  if (!ru && !en) return kbLang
  return ru >= en ? 'ru' : 'en'
}

function buildKeyboard(lang) {
  kbLang = lang
  const kb = $('keyboard')
  kb.replaceChildren()
  keyMap.clear()
  for (const row of LAYOUTS[lang]) {
    const line = document.createElement('div')
    for (const item of row) {
      const spec = typeof item === 'string' ? { k: item, t: item.toUpperCase(), c: '' } : item
      const btn = document.createElement('button')
      btn.type = 'button'
      if (spec.c) btn.className = spec.c
      btn.dataset.key = spec.k
      btn.innerHTML = `<span class="kl">${spec.t}</span><i class="kp"></i>`
      btn.onclick = () => onVirtualKey(spec.k)
      line.append(btn)
      keyMap.set(spec.k.toLowerCase(), btn)
    }
    kb.append(line)
  }
}

function flashKey(key, cls = 'press', dur = 110) {
  const btn = keyMap.get(key.toLowerCase())
  if (!btn) return
  btn.classList.add(cls)
  setTimeout(() => btn.classList.remove(cls), dur)
}

function paintKeyboard(chars, tabReady, guardActive) {
  for (const btn of keyMap.values()) {
    btn.classList.remove('top1', 'top2', 'top3', 'tab-ready', 'guard-hot')
    const kp = btn.querySelector('.kp')
    if (kp) kp.textContent = ''
  }
  const top = (chars || []).slice(0, 3)
  top.forEach(([ch, p], idx) => {
    const code = ch === ' ' ? ' ' : ch.toLowerCase()
    const btn = keyMap.get(code)
    if (!btn) return
    btn.classList.add('top' + (idx + 1))
    const kp = btn.querySelector('.kp')
    const n = Math.round(p * 100)
    if (kp && n >= 1) kp.textContent = n + '%'
  })
  if (tabReady) keyMap.get('tab')?.classList.add('tab-ready')
  if (guardActive) keyMap.get('enter')?.classList.add('guard-hot')
  $('likelihood').textContent = top.length
    ? top.map(([ch, p]) => `${ch === ' ' ? 'пробел' : ch} ${pct(p)}`).join('  /  ')
    : ''
}

function renderRanks(title, items, winner) {
  $('decision').textContent = title
  const box = $('ranks')
  box.replaceChildren()
  if (!items || !items.length) {
    const empty = document.createElement('p')
    empty.className = 'empty-rank'
    empty.textContent = 'Напечатайте слово с опечаткой и нажмите пробел, чтобы увидеть оценки кандидатов.'
    box.append(empty)
    return
  }
  items.slice(0, 4).forEach(([label, prob, isWin]) => {
    const row = document.createElement('div')
    row.className = 'bar' + ((isWin ?? (label === winner)) ? ' mint' : '')
    row.innerHTML = '<div><span></span><b></b></div><div><i></i></div>'
    row.querySelector('span').textContent = label
    row.querySelector('b').textContent = pct(prob)
    row.querySelector('i').style.width = Math.max(2, prob * 100) + '%'
    box.append(row)
  })
}

function getCursorContext() {
  const ed = $('input')
  const pos = ed.selectionStart ?? ed.value.length
  const before = ed.value.slice(0, pos)
  const after = ed.value.slice(pos)
  const line = before.split('\n').pop() || ''
  const m = line.match(/([^\s]+)$/)
  const rawW = m ? m[1] : ''
  const beforeW = rawW ? line.slice(0, line.length - rawW.length) : line
  return { ed, pos, before, after, line, rawW, beforeW }
}

function renderPanel(keepFix = false) {
  if (!eng.ready) return
  const { line, rawW, beforeW } = getCursorContext()
  const lang = detectLang(line)
  if (lang !== kbLang && line.trim()) buildKeyboard(lang)

  const probe = line.length ? line : 'Буду через пять '
  const info = eng.inspectNext(probe, lang)
  if (info) {
    $('speed').textContent = msFmt(info.ms)
    const charsBox = $('chars')
    charsBox.replaceChildren()
    ;(info.chars || []).slice(0, 6).forEach(([ch, p]) => {
      const sp = document.createElement('span')
      sp.innerHTML = `${ch === ' ' ? '␣' : esc(ch)} <b>${pct(p)}</b>`
      charsBox.append(sp)
    })
    const tokBox = $('tokens')
    tokBox.replaceChildren()
    const toks = info.tokens && info.tokens.length ? info.tokens : [['<BOS>', 0]]
    toks.slice(-6).forEach(([tok, id]) => {
      const sp = document.createElement('span')
      const t = document.createTextNode(tok + ' ')
      const b = document.createElement('b')
      b.textContent = '#' + id
      sp.append(t, b)
      tokBox.append(sp)
    })
    paintKeyboard(info.chars || [], Boolean(curSug?.suggestion), Boolean(guardHold && Date.now() < guardUntil))
  }

  updateGhost()
  const showCtx = /(^|\s)буду через (пять|одну)(\s|$)/i.test(line)
  const ctxWord = /(^|\s)одну(\s|$)/i.test(line) ? 'одну' : 'пять'
  const guardHot = Boolean(guardHold && Date.now() < guardUntil)
  const cbs = stageCallbacks()

  if (guardHot) {
    renderStage({ mode: 'guard', guardReason: lastGuardReason, showCtxToggle: false }, cbs)
    renderRanks('Enter Guard · проверка строки', [[`Удержано: ${lastGuardReason || 'секрет'}`, 1.0, true]], `Удержано: ${lastGuardReason || 'секрет'}`)
    return
  }

  if (keepFix && lastFixView) {
    renderRanks(lastFixView.title, lastFixView.items, lastFixView.winner)
    if (lastFixedMeta) {
      renderStage({ mode: 'fixed', ...lastFixedMeta, showCtxToggle: showCtx, ctxWord }, cbs)
    }
    return
  }
  if (rawW && rawW.length >= 2) {
    const hasRu = [...rawW].some(isRuChar)
    const hasEn = /[a-zA-Z]/.test(rawW)
    const lay = hasEn && !hasRu ? eng.checkLayoutEnToRu(rawW) : (hasRu ? eng.checkLayoutRuToEnPriority(rawW) : null)
    if (lay) {
      const items = [[lay.newWord, 0.98, true], [rawW, 0.02, false]]
      renderRanks(`Раскладка для «${rawW}»`, items, lay.newWord)
      renderStage({ mode: 'candidates', word: rawW, winner: lay.newWord, items, isLayout: true, ms: info ? msFmt(info.ms) : '', showCtxToggle: showCtx, ctxWord }, cbs)
      return
    }
    if (hasRu && !hasEn) {
      const insp = eng.inspectFix(beforeW, rawW)
      if (insp?.cands?.length) {
        const win = matchCase(rawW, insp.winner)
        const items = insp.cands.slice(0, 4).map(c => {
          const cw = matchCase(rawW, c.w)
          return [cw, typeof c.prob === 'number' ? c.prob : 0, cw === win]
        })
        renderRanks(`Кандидаты для «${rawW}»`, items, win)
        if (win.toLowerCase() !== rawW.toLowerCase() || items.length >= 2) {
          renderStage({ mode: 'candidates', word: rawW, winner: win, items, isLayout: false, ms: info ? msFmt(info.ms) : '', showCtxToggle: showCtx, ctxWord }, cbs)
          return
        }
      }
    }
    if (eng.checkGuard(line)) {
      renderStage({ mode: 'guard', guardReason: 'Обнаружен секрет — нажмите Enter для проверки', showCtxToggle: false }, cbs)
      renderRanks('Enter Guard · обнаружен секрет', [['Секрет / API-ключ (удержание)', 1.0, true]], 'Секрет / API-ключ (удержание)')
      return
    }
  }
  if (curSug?.suggestion) {
    renderStage({ mode: 'tab', tabSug: curSug.suggestion, conf: curSug.conf, showCtxToggle: showCtx, ctxWord }, cbs)
  } else {
    renderStage({ mode: 'idle', showCtxToggle: showCtx, ctxWord }, cbs)
  }
  if (info?.words?.length && lang === 'ru') {
    renderRanks('Ожидаемые следующие слова', info.words.slice(0, 4).map(([w, p], i) => [w, p, i === 0]))
  } else if (lastFixView) {
    renderRanks(lastFixView.title, lastFixView.items, lastFixView.winner)
  } else {
    renderRanks('Варианты исправления', [])
  }
}

function runComplete() {
  if (!eng.ready) return
  const { line, rawW } = getCursorContext()
  if (line.trim().length < 2) { curSug = null; updateGhost(); return }
  const lang = detectLang(line)
  const res = eng.complete(line, rawW, lang)
  if (res.offering && res.suggestion) {
    curSug = res
    updateGhost()
    if ($('undo').hidden) {
      setFeedback(`Подсказка Tab: <b>+${esc(res.suggestion)}</b> (${res.conf}%)`)
    }
    renderPanel(Boolean(lastFixView && !rawW))
  } else if (curSug) {
    curSug = null
    updateGhost()
    renderPanel(Boolean(lastFixView && !rawW))
  }
}

function acceptSuggestion() {
  if (!curSug?.suggestion) return false
  const { ed, pos, before, after } = getCursorContext()
  const sug = curSug.suggestion
  ed.value = before + sug + after
  const np = pos + sug.length
  ed.setSelectionRange(np, np)
  curSug = null
  updateGhost()
  flashKey('tab')
  playSwitchSound('tab')
  setFeedback(`Дополнено по Tab: <b>+${esc(sug)}</b>`)
  renderPanel(false)
  return true
}

function applyDelimiter(delim = ' ') {
  if (!eng.ready) return
  const { ed, before, after, line, rawW, beforeW } = getCursorContext()
  const isPunct = delim !== ' '
  let newBefore = before
  let fixed = null
  let fixPanel = null
  const prevFix = lastWordFix

  if (rawW) {
    const hasRu = [...rawW].some(isRuChar)
    const hasEn = /[a-zA-Z]/.test(rawW)
    const punctOk = !isPunct || (hasRu && !hasEn && /^[а-яА-ЯёЁ]+$/.test(rawW) && (delim !== '.' || rawW.length >= 4))
    let finalW = rawW

    const layRuEn = (!isPunct && hasRu) ? eng.checkLayoutRuToEnPriority(rawW) : null
    const layEnRu = (!isPunct && !layRuEn && hasEn && !hasRu) ? eng.checkLayoutEnToRu(rawW) : null
    const lay = layRuEn || layEnRu

    if (lay) {
      lastWordFix = null; eng.resetAmbig()
      newBefore = before.slice(0, before.length - rawW.length) + lay.newWord
      finalW = lay.newWord
      fixed = { old: rawW, rep: lay.newWord, tag: 'Раскладка' }
      fixPanel = { title: `Раскладка: «${rawW}»`, items: [[lay.newWord, 0.98, true], [rawW, 0.02, false]], winner: lay.newWord }
    } else if ((hasRu || hasEn) && punctOk) {
      const spFix = hasRu ? eng.ruFixSpacePair(beforeW, lastWordFix, rawW) : null
      if (spFix) {
        lastWordFix = null; eng.resetAmbig()
        newBefore = before.slice(0, before.length - spFix.oldWord.length) + spFix.newWord
        finalW = spFix.newWord
        fixed = { old: spFix.oldWord, rep: spFix.newWord, ms: spFix.ms, tag: 'Пробел' }
        fixPanel = { title: `Склейка: «${spFix.oldWord}»`, items: [[spFix.newWord, spFix.conf / 100, true], [spFix.oldWord, Math.max(0.01, 1 - spFix.conf / 100), false]], winner: spFix.newWord }
      } else {
        const insp = hasRu ? eng.inspectFix(beforeW, rawW) : null
        const fix = hasRu ? eng.ruFindFix(beforeW, rawW) : eng.enFindFix(beforeW, rawW)
        const repWord = fix ? matchCase(rawW, fix.newWord) : null
        if (insp?.cands?.length) {
          fixPanel = {
            title: `Выбор для «${rawW}»`,
            items: insp.cands.slice(0, 4).map(c => {
              const cw = matchCase(rawW, c.w)
              return [cw, typeof c.prob === 'number' ? c.prob : 0, cw === (repWord || matchCase(rawW, insp.winner))]
            }),
            winner: repWord || matchCase(rawW, insp.winner),
          }
        }
        if (fix && repWord !== rawW) {
          newBefore = before.slice(0, before.length - rawW.length) + repWord
          finalW = repWord
          lastWordFix = [rawW, repWord]
          fixed = { old: rawW, rep: repWord, ms: fix.ms, tag: 'Исправлено' }
          if (!fixPanel) fixPanel = { title: `Выбор для «${rawW}»`, items: [[repWord, fix.conf / 100, true], [rawW, Math.max(0.01, 1 - fix.conf / 100), false]], winner: repWord }
        } else {
          lastWordFix = null
        }
      }
    }

    if (punctOk && [...finalW].some(isRuChar)) {
      const rc = eng.ruRecheckPrev(beforeW, prevFix, finalW) || eng.checkPostPair(beforeW, finalW)
      if (rc) {
        const idx = newBefore.lastIndexOf(rc.oldWord)
        if (idx >= 0 && idx + rc.oldWord.length === newBefore.length) {
          newBefore = newBefore.slice(0, idx) + rc.newWord
          fixed = { old: rc.oldWord, rep: rc.newWord, ms: rc.ms, tag: 'Контекст' }
          fixPanel = { title: `Уточнено по контексту`, items: [[rc.newWord, (rc.conf || 98) / 100, true], [rc.oldWord, Math.max(0.01, 1 - (rc.conf || 98) / 100), false]], winner: rc.newWord }
        }
      }
    }
  }

  if (isPunct) { lastWordFix = null; eng.resetAmbig() }
  const prevVal = ed.value
  ed.value = newBefore + delim + after
  const np = newBefore.length + delim.length
  ed.setSelectionRange(np, np)
  curSug = null
  flashKey(delim === ' ' ? ' ' : delim)

  if (fixed) {
    undoSnap = { before: prevVal, caret: before.length }
    lastFixView = fixPanel
    lastFixedMeta = {
      word: fixed.old,
      winner: fixed.rep,
      tag: fixed.tag,
      ms: fixed.ms ? msFmt(fixed.ms) : '',
      isLayout: fixed.tag === 'Раскладка',
    }
    flashKey(' ', 'fix-flash', 420)
    playSwitchSound('fix')
    const timePart = fixed.ms ? ` · ${msFmt(fixed.ms)}` : ''
    setFeedback(`${fixed.tag}: <s>${esc(fixed.old)}</s> <b>${esc(fixed.rep)}</b>${timePart}`, true)
    renderPanel(true)
  } else {
    undoSnap = null
    lastFixedMeta = null
    playSwitchSound('space')
    if (fixPanel) lastFixView = fixPanel
    setFeedback('Пробел вставлен. Продолжайте печатать или выберите пример.')
    renderPanel(false)
  }
  clearTimeout(pauseTimer)
  pauseTimer = setTimeout(runComplete, 220)
}

function handleEnter() {
  const { ed, pos, before, after, line } = getCursorContext()
  if (eng.ready && line.trim()) {
    const g = eng.checkGuard(line)
    if (g && !(guardHold === line && Date.now() < guardUntil)) {
      guardHold = line
      guardUntil = Date.now() + 4500
      lastGuardReason = g.reason || 'Секрет или токен'
      playSwitchSound('guard')
      setFeedback(`Enter Guard удержал отправку (${esc(lastGuardReason)}) — нажмите Enter ещё раз для переноса`)
      renderPanel(Boolean(lastFixView))
      return
    }
  }
  guardHold = null
  lastGuardReason = ''
  eng.resetAmbig()
  ed.value = before + '\n' + after
  ed.setSelectionRange(pos + 1, pos + 1)
  curSug = null
  playSwitchSound('space')
  renderPanel(false)
}

function onVirtualKey(key) {
  const ed = $('input')
  if (ed.disabled) return
  ed.focus()
  if (key === 'Lang') { buildKeyboard(kbLang === 'ru' ? 'en' : 'ru'); renderPanel(Boolean(lastFixView)); return }
  if (key === 'Backspace') {
    const s = ed.selectionStart ?? ed.value.length, e = ed.selectionEnd ?? s
    if (e > s) { ed.value = ed.value.slice(0, s) + ed.value.slice(e); ed.setSelectionRange(s, s) }
    else if (s > 0) { ed.value = ed.value.slice(0, s - 1) + ed.value.slice(s); ed.setSelectionRange(s - 1, s - 1) }
    onInput(); return
  }
  if (key === 'Tab') { acceptSuggestion(); return }
  if (key === 'Enter') { handleEnter(); return }
  if (key === ' ') { applyDelimiter(' '); return }
  const s = ed.selectionStart ?? ed.value.length, e = ed.selectionEnd ?? s
  ed.value = ed.value.slice(0, s) + key + ed.value.slice(e)
  ed.setSelectionRange(s + key.length, s + key.length)
  onInput()
}

function onInput() {
  curSug = null; undoSnap = null; lastFixedMeta = null; guardHold = null
  updateGhost()
  if (!$('undo').hidden) $('undo').hidden = true
  clearTimeout(inspectTimer)
  inspectTimer = setTimeout(() => renderPanel(false), 30)
  clearTimeout(pauseTimer)
  pauseTimer = setTimeout(runComplete, 240)
}

function loadExample(key, focus = false) {
  const sample = SAMPLES[key] || SAMPLES.five
  const ed = $('input')
  ed.value = sample.text
  ed.setSelectionRange(sample.text.length, sample.text.length)
  lastWordFix = null; undoSnap = null; curSug = null; lastFixView = null; lastFixedMeta = null; guardHold = null; lastGuardReason = ''
  eng.resetAmbig()
  all('#samples button').forEach(b => b.setAttribute('aria-pressed', b.dataset.eg === key || (key === 'one' && b.dataset.eg === 'five')))
  if (sample.lang !== kbLang) buildKeyboard(sample.lang)
  const hint = key === 'guard'
    ? 'Нажмите Enter (или кнопку Enter), чтобы проверить защиту от утечки.'
    : key === 'tab'
      ? 'Подождите долю секунды и нажмите Tab, чтобы принять подсказку.'
      : `Пример: ${sample.label}. Нажмите пробел, чтобы проверить исправление.`
  setFeedback(hint)
  if (focus && !ed.disabled) ed.focus()
  if (eng.ready) {
    renderPanel(false)
    if (key === 'tab') { clearTimeout(pauseTimer); pauseTimer = setTimeout(runComplete, 60) }
  }
}

function switchCtxWord(target) {
  const ed = $('input')
  const updated = ed.value.replace(/(Буду через )(пять|одну)/i, `$1${target}`)
  if (updated !== ed.value) {
    ed.value = updated
    ed.setSelectionRange(ed.value.length, ed.value.length)
    lastFixedMeta = null; lastFixView = null; guardHold = null
    playSwitchSound('key')
    renderPanel(false)
  }
}

export async function launch() {
  buildKeyboard('ru')
  const ed = $('input'), st = $('state'), sp = $('space'), eb = $('enterBtn')
  const initialKey = new URLSearchParams(location.search).get('example') || 'five'
  loadExample(initialKey, false)

  all('#samples button').forEach(b => { b.onclick = () => { playSwitchSound('key'); loadExample(b.dataset.eg, true) } })
  sp.onclick = () => { ed.focus(); applyDelimiter(' ') }
  if (eb) eb.onclick = () => { ed.focus(); handleEnter() }
  if ($('ctx-five')) $('ctx-five').onclick = () => switchCtxWord('пять')
  if ($('ctx-one')) $('ctx-one').onclick = () => switchCtxWord('одну')
  if ($('soundToggle')) {
    $('soundToggle').onclick = () => {
      const b = $('soundToggle')
      const next = b.getAttribute('aria-pressed') !== 'true'
      b.setAttribute('aria-pressed', String(next))
      if (next) playSwitchSound('key')
    }
  }
  $('clear').onclick = () => {
    ed.value = ''; lastWordFix = null; undoSnap = null; curSug = null; lastFixView = null; lastFixedMeta = null; guardHold = null
    updateGhost(); eng.resetAmbig(); setFeedback('Нажмите пробел, чтобы исправить слово')
    if (!ed.disabled) ed.focus(); renderPanel(false)
  }
  $('undo').onclick = () => {
    if (!undoSnap) return
    ed.value = undoSnap.before; ed.setSelectionRange(undoSnap.caret, undoSnap.caret)
    undoSnap = null; lastWordFix = null; lastFixedMeta = null; setFeedback('Замена отменена'); ed.focus(); renderPanel(false)
  }
  ed.addEventListener('keydown', e => {
    if (e.key === 'Tab' && curSug?.suggestion) { e.preventDefault(); acceptSuggestion(); return }
    if (e.key === ' ' && !e.ctrlKey && !e.altKey) { e.preventDefault(); applyDelimiter(' '); return }
    if (',.!?;:'.includes(e.key) && !e.ctrlKey && !e.altKey && detectLang(ed.value) === 'ru') { e.preventDefault(); applyDelimiter(e.key); return }
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); handleEnter(); return }
    if (e.key.length === 1) { flashKey(e.key); playSwitchSound('key') }
  })
  ed.addEventListener('input', onInput)

  await eng.init(
    (_pct, label) => { st.textContent = label },
    (tag, status) => {
      if (tag === 'encore' && status === 'ready') {
        ed.disabled = false; sp.disabled = false; if (eb) eb.disabled = false
        st.textContent = 'Ядро готово · загружаю RuPhrase v3…'
        renderPanel(false)
      }
      if (tag === 'ruphrase' && status === 'ready') {
        st.classList.add('ok')
        st.textContent = '4 нейросети готовы · 0 Б в сеть'
        renderPanel(Boolean(lastFixView))
      }
    },
    './assets',
    true
  )
}
