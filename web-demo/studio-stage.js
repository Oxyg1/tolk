// TOLK Bright Studio Stage: sculpted 3D floating keycaps, curved SVG branches & tactile PBT audio
const $ = id => document.getElementById(id)
const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
const pct = v => (v * 100).toLocaleString('ru-RU', { maximumFractionDigits: 1 }) + '%'

let audioCtx = null
export function isSoundOn() {
  const b = $('soundToggle')
  return b ? b.getAttribute('aria-pressed') === 'true' : false
}

export function playSwitchSound(kind = 'key') {
  if (!isSoundOn()) return
  try {
    const AC = window.AudioContext || window.webkitAudioContext
    if (!AC) return
    if (!audioCtx) audioCtx = new AC()
    if (audioCtx.state === 'suspended') audioCtx.resume()
    const now = audioCtx.currentTime
    const osc = audioCtx.createOscillator()
    const gain = audioCtx.createGain()
    const filter = audioCtx.createBiquadFilter()
    filter.type = 'lowpass'
    if (kind === 'guard') {
      // Metallic lock stop + low thud
      osc.type = 'triangle'; osc.frequency.setValueAtTime(195, now); osc.frequency.exponentialRampToValueAtTime(52, now + 0.14)
      gain.gain.setValueAtTime(0.20, now); gain.gain.exponentialRampToValueAtTime(0.001, now + 0.16)
      filter.frequency.setValueAtTime(2400, now)
      const ping = audioCtx.createOscillator(), pg = audioCtx.createGain()
      ping.type = 'sine'; ping.frequency.setValueAtTime(2360, now)
      pg.gain.setValueAtTime(0.06, now); pg.gain.exponentialRampToValueAtTime(0.001, now + 0.05)
      ping.connect(pg); pg.connect(audioCtx.destination); ping.start(now); ping.stop(now + 0.06)
    } else if (kind === 'fix' || kind === 'tab') {
      osc.type = 'sine'; osc.frequency.setValueAtTime(kind === 'tab' ? 523.25 : 440, now)
      osc.frequency.exponentialRampToValueAtTime(kind === 'tab' ? 659.25 : 554.37, now + 0.08)
      gain.gain.setValueAtTime(0.075, now); gain.gain.exponentialRampToValueAtTime(0.001, now + 0.14)
      filter.frequency.setValueAtTime(3200, now)
    } else if (kind === 'space') {
      osc.type = 'triangle'; osc.frequency.setValueAtTime(170, now); osc.frequency.exponentialRampToValueAtTime(72, now + 0.065)
      gain.gain.setValueAtTime(0.14, now); gain.gain.exponentialRampToValueAtTime(0.001, now + 0.075)
      filter.frequency.setValueAtTime(1400, now)
    } else {
      const f = 260 + Math.random() * 55
      osc.type = 'triangle'; osc.frequency.setValueAtTime(f, now); osc.frequency.exponentialRampToValueAtTime(115, now + 0.032)
      gain.gain.setValueAtTime(0.075, now); gain.gain.exponentialRampToValueAtTime(0.001, now + 0.04)
      filter.frequency.setValueAtTime(2200, now)
    }
    osc.connect(filter); filter.connect(gain); gain.connect(audioCtx.destination)
    osc.start(now); osc.stop(now + 0.18)
  } catch {}
}

export function describeEdit(raw, cand, isLayout = false) {
  if (isLayout) return 'сменить раскладку'
  const a = raw.toLowerCase(), b = cand.toLowerCase()
  if (a === b) return 'оставить как есть'
  if (a.length === b.length) {
    const diffs = []
    for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) diffs.push(i)
    if (diffs.length === 2 && diffs[1] === diffs[0] + 1 && a[diffs[0]] === b[diffs[1]] && a[diffs[1]] === b[diffs[0]]) {
      return `поменять «${a[diffs[0]]}» и «${a[diffs[1]]}»`
    }
    if (diffs.length === 1) return `заменить «${a[diffs[0]]}» на «${b[diffs[0]]}»`
  }
  if (b.length === a.length + 1) {
    for (let i = 0; i < b.length; i++) {
      if (b.slice(0, i) + b.slice(i + 1) === a) return `добавить «${b[i]}»`
    }
  }
  if (a.length === b.length + 1) {
    for (let i = 0; i < a.length; i++) {
      if (a.slice(0, i) + a.slice(i + 1) === b) return `убрать «${a[i]}»`
    }
  }
  return 'по смыслу фразы'
}

export function diffIndices(raw, winner, isLayout = false) {
  const set = new Set()
  if (!raw) return set
  if (isLayout) {
    for (let i = 0; i < raw.length; i++) set.add(i)
    return set
  }
  if (!winner) return set
  const a = raw.toLowerCase(), b = winner.toLowerCase()
  const len = Math.min(a.length, b.length)
  for (let i = 0; i < len; i++) if (a[i] !== b[i]) set.add(i)
  if (a.length > b.length) for (let i = b.length; i < a.length; i++) set.add(i)
  if (set.size === 0 && b.length > a.length) set.add(a.length - 1)
  return set
}

function makeCap(label, cls = '', anim = '', delayMs = 0, onClick = null) {
  const el = document.createElement(onClick ? 'button' : 'span')
  if (onClick) { el.type = 'button'; el.onclick = onClick }
  el.className = ['cap3d', cls, anim].filter(Boolean).join(' ')
  el.textContent = label
  if (delayMs) el.style.animationDelay = delayMs + 'ms'
  return el
}

function drawBranches(svg, count, isWinSingle = false, isCoralSingle = false) {
  svg.replaceChildren()
  const ns = 'http://www.w3.org/2000/svg'
  const add = (tag, attrs) => {
    const el = document.createElementNS(ns, tag)
    for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v)
    svg.append(el)
  }
  if (count === 1) {
    add('path', { d: 'M 320 6 L 320 62' })
    add('circle', { cx: 320, cy: 62, r: 5.5, class: isWinSingle ? 'win' : (isCoralSingle ? '' : '') })
  } else if (count >= 2) {
    add('path', { d: 'M 294 6 C 294 42, 165 24, 165 62' })
    add('circle', { cx: 165, cy: 62, r: 5.5 })
    add('path', { d: 'M 346 6 C 346 42, 475 24, 475 62' })
    add('circle', { cx: 475, cy: 62, r: 5.5 })
  }
}

let lastStageKey = ''

export function renderStage(state, cbs = {}) {
  const kicker = $('stage-kicker')
  const metric = $('stage-metric')
  const prompt = $('stage-prompt')
  const caps = $('stage-caps')
  const svg = $('stage-svg')
  const cands = $('stage-cands')
  if (!caps) return

  // Update context five/one toggle visibility
  const ctxBox = $('ctx-switch')
  if (ctxBox) {
    ctxBox.hidden = !state.showCtxToggle
    if (state.showCtxToggle) {
      $('ctx-five').setAttribute('aria-pressed', state.ctxWord === 'пять')
      $('ctx-one').setAttribute('aria-pressed', state.ctxWord === 'одну')
    }
  }

  const key = JSON.stringify([state.mode, state.word, state.winner, state.tag, state.tabSug, state.guardReason, state.items?.map(x => x[0] + Math.round(x[1] * 1000))])
  const animate = key !== lastStageKey
  lastStageKey = key

  caps.replaceChildren()
  cands.replaceChildren()
  metric.classList.remove('coral')

  if (state.mode === 'guard') {
    kicker.textContent = 'Enter Guard · защита от утечек'
    metric.textContent = 'Удержано до отправки'
    metric.classList.add('coral')
    prompt.textContent = 'Защищает от случайной отправки'
    caps.append(makeCap('Enter', 'wide coral', animate ? 'anim-slam' : '', 0, cbs.onEnter))
    drawBranches(svg, 1, false, true)
    const col = document.createElement('div')
    col.className = 'cand-col is-coral'
    col.innerHTML = `<div class="cand-word">Секрет не уйдёт в чат</div><div class="cand-hint">${esc(state.guardReason || 'Обнаружен API-ключ или пароль')} · нажмите Enter ещё раз для отправки</div>`
    cands.append(col)
    return
  }

  if (state.mode === 'tab') {
    kicker.textContent = 'Предсказание продолжения'
    metric.textContent = state.conf ? `Уверенность ${state.conf}%` : 'Подсказка Tab'
    prompt.textContent = 'Договаривает фразы по Tab'
    caps.append(makeCap('Tab', 'wide mint', animate ? 'anim-pop' : '', 0, cbs.onTab))
    drawBranches(svg, 1, true)
    const col = document.createElement('div')
    col.className = 'cand-col is-win'
    col.onclick = () => cbs.onTab?.()
    col.innerHTML = `<div class="cand-word">+${esc(state.tabSug)}</div><div class="cand-hint">Нажмите Tab или кликните по клавише, чтобы дополнить фразу</div>`
    cands.append(col)
    return
  }

  if (state.mode === 'fixed') {
    kicker.textContent = state.tag || 'Исправлено локально'
    metric.textContent = state.ms ? `${state.ms} · локально` : '0 Б в сеть'
    prompt.textContent = state.isLayout ? 'TOLK перевёл раскладку сам.' : 'TOLK исправил слово на лету.'
    const chars = [...state.winner.slice(0, 12)]
    const anim = animate ? (state.isLayout ? 'anim-flip' : 'anim-pop') : ''
    chars.forEach((ch, i) => caps.append(makeCap(ch.toUpperCase(), 'mint', anim, i * 42)))
    drawBranches(svg, 1, true)
    const col = document.createElement('div')
    col.className = 'cand-col is-win'
    col.innerHTML = `<div class="cand-word">${esc(state.winner)}</div><div class="cand-hint">Было «${esc(state.word)}» · 0 нажатий Backspace</div>`
    cands.append(col)
    return
  }

  if (state.mode === 'candidates' && state.word) {
    const isLayout = Boolean(state.isLayout)
    kicker.textContent = isLayout ? 'Неверная раскладка' : 'Разбор опечатки'
    metric.textContent = state.ms ? `${state.ms} · локально` : 'Нажмите пробел'
    prompt.textContent = isLayout ? 'Забыли раскладку?' : 'Какое слово вы имели в виду?'
    const chars = [...state.word.slice(0, 12)]
    const bad = diffIndices(state.word, state.winner, isLayout)
    chars.forEach((ch, i) => caps.append(makeCap(ch.toUpperCase(), bad.has(i) ? 'coral' : '', animate ? 'anim-drop' : '', i * 28)))
    const top2 = (state.items || []).slice(0, 2)
    drawBranches(svg, top2.length)
    top2.forEach(([label, prob, isWin]) => {
      const col = document.createElement('div')
      col.className = 'cand-col' + (isWin ? ' is-win' : '')
      col.onclick = () => cbs.onPick?.(label)
      const hint = describeEdit(state.word, label, isLayout && isWin)
      col.innerHTML = `<div class="cand-word">${esc(label)}</div><div class="cand-hint">${esc(hint)}</div><div class="cand-bar"><span class="cand-track"><i style="width:${Math.max(2, prob * 100)}%"></i></span><span>${pct(prob)}</span></div>`
      cands.append(col)
    })
    return
  }

  // Idle hero state
  kicker.textContent = 'Локальная нейросеть · 0 Б в сеть'
  metric.textContent = '4 модели в браузере'
  prompt.textContent = 'Печатайте свободно. Ошибайтесь — TOLK исправит.'
  ;['T', 'O', 'L', 'K'].forEach((ch, i) => caps.append(makeCap(ch, i === 3 ? 'coral' : '', animate ? 'anim-drop' : '', i * 40)))
  drawBranches(svg, 0)
}
