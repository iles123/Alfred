export function init() {
  if (window.__alfred) return                       // prevents double start in dev mode
  window.__alfred = true

  const API = process.env.NEXT_PUBLIC_API
  const TOKEN = process.env.NEXT_PUBLIC_TOKEN
  const $ = id => document.getElementById(id)
  const card = $('card'), statusEl = $('status'), cap = $('caption'), acc = $('acc'), msg = $('msg')
  const appEl = $('alfred'), launcher = $('launcher')
  const desk = !!window.desk
  if (desk) document.documentElement.classList.add('desk')
  appEl.dataset.open = desk ? 'true' : 'false'      // web starts collapsed as a bubble

  let awake = false, busy = false, history = [], sleepTimer, scanTimer, ac

  if (!desk && 'serviceWorker' in navigator) {
    window.addEventListener('load', () => navigator.serviceWorker.register('/sw.js').catch(() => {}))
  }

  const openPanel = () => { appEl.dataset.open = 'true' }
  const closePanel = () => { appEl.dataset.open = 'false' }
  const ACC = { confused: '?', sleepy: 'z', surprised: '!' }
  const LABEL = { sleep: 'Asleep. Tap the face.', idle: 'Awake', listening: 'Listening', thinking: 'Thinking' }
  const SCAN = [[-3,-4],[3,-4],[0,-5],[-4,0],[4,0],[-2,-2],[2,-2]]
  const audioCtx = () => (ac ||= new (window.AudioContext || window.webkitAudioContext)())

  function scan() {                                 // eyes dart around while thinking
    const p = SCAN[Math.floor(Math.random() * SCAN.length)]
    card.style.setProperty('--lx', p[0] + 'cqw'); card.style.setProperty('--ly', p[1] + 'cqw')
    scanTimer = setTimeout(scan, 420 + Math.random() * 600)
  }
  function setState(s) {
    clearTimeout(scanTimer)
    card.style.removeProperty('--lx'); card.style.removeProperty('--ly')
    card.dataset.state = s; statusEl.textContent = LABEL[s] || s; acc.textContent = ACC[s] || ''
    if (s === 'thinking') scan()
  }
  setInterval(() => {                               // blink
    if (card.dataset.state === 'sleep') return
    card.classList.add('blink'); setTimeout(() => card.classList.remove('blink'), 130)
  }, 3500)

  function speak(text, emotion) {
    return new Promise(res => {
      cap.textContent = 'Alfred: ' + text
      setState(emotion && emotion !== 'idle' ? emotion : 'idle'); card.classList.add('talking')
      const done = () => { card.classList.remove('talking'); res() }
      if (!('speechSynthesis' in window)) return setTimeout(done, text.length * 70)
      speechSynthesis.cancel()
      const u = new SpeechSynthesisUtterance(text); u.onend = u.onerror = done
      speechSynthesis.speak(u)
    })
  }

  async function ask(text) {
    history.push({ role: 'user', content: text }); setState('thinking')
    const r = await fetch(API + '/chat', { method: 'POST',
      headers: { 'Content-Type': 'application/json', 'x-token': TOKEN },
      body: JSON.stringify({ messages: history }) })
    if (!r.ok) throw new Error('chat ' + r.status)
    const out = await r.json()
    history.push({ role: 'assistant', content: out.text })
    await speak(out.text, out.emotion)
  }

  async function transcribe(blob) {
    const fd = new FormData()
    fd.append('file', blob, 'audio.' + (blob.type.includes('mp4') ? 'mp4' : 'webm'))
    const r = await fetch(API + '/transcribe', { method: 'POST', headers: { 'x-token': TOKEN }, body: fd })
    if (!r.ok) throw new Error('stt ' + r.status)
    return (await r.json()).text
  }

  async function recordUntilSilence() {             // stops about 1.2s after you stop talking
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
    const mime = ['audio/webm;codecs=opus', 'audio/mp4'].find(t => MediaRecorder.isTypeSupported(t))
    const rec = new MediaRecorder(stream, mime ? { mimeType: mime } : {}), chunks = []
    rec.ondataavailable = e => chunks.push(e.data)
    const an = audioCtx().createAnalyser()
    audioCtx().createMediaStreamSource(stream).connect(an)
    const buf = new Uint8Array(an.fftSize)
    return new Promise(resolve => {
      let heard = false, quiet = 0
      const t0 = Date.now()
      rec.onstop = () => {
        stream.getTracks().forEach(t => t.stop())
        resolve(heard ? new Blob(chunks, { type: rec.mimeType }) : null)
      }
      rec.start()
      const tick = setInterval(() => {
        an.getByteTimeDomainData(buf)
        let peak = 0
        for (const v of buf) peak = Math.max(peak, Math.abs(v - 128))
        if (peak > 12) { heard = true; quiet = 0 } else quiet += 100   // raise 12 in a noisy room
        const ms = Date.now() - t0
        if ((heard && quiet > 1200) || (!heard && ms > 6000) || ms > 15000) {
          clearInterval(tick); rec.stop()
        }
      }, 100)
    })
  }

  async function converse() {                       // one turn: listen, think, speak
    busy = true
    try {
      setState('listening')
      const audio = await recordUntilSilence()
      if (audio) {
        setState('thinking')
        const text = await transcribe(audio)
        if (text.trim()) { cap.textContent = 'You: ' + text; await ask(text) }
      }
    } catch (e) {
      console.error(e)
      await speak('Sorry, something went wrong.', 'sad')
    }
    busy = false; rest()
  }
  async function wake() {
    if (awake || busy) return
    openPanel()
    awake = true; busy = true
    await speak('Hello. How can I help?', 'happy')
    busy = false; converse()
  }
  function rest() {
    setState(awake ? 'idle' : 'sleep')
    clearTimeout(sleepTimer)
    if (!desk) sleepTimer = setTimeout(goSleep, 30000)  // web collapses to the bubble; desktop stays put
  }
  function resetSleep() {
    awake = false; busy = false; clearTimeout(sleepTimer)
    setState('sleep'); cap.textContent = ''
    try { speechSynthesis.cancel() } catch {}
  }
  function goSleep() {
    resetSleep()
    if (desk) window.desk.hide()                    // desktop: hide the overlay window
    else closePanel()                               // web: collapse back into the bubble
  }
  const deactivate = goSleep
  document.addEventListener('keydown', e => { if (e.key === 'Escape') deactivate() })
  $('close')?.addEventListener('click', deactivate)
  window.desk?.onSleep(resetSleep)

  const activate = () => {
    audioCtx().resume()
    if (!awake) wake(); else if (!busy) converse()
  }
  card.onclick = activate
  launcher.onclick = activate
  async function sendText() {
    const t = msg.value.trim()
    if (!t || busy) return
    msg.value = ''; awake = true; busy = true; cap.textContent = 'You: ' + t
    try { await ask(t) } catch { await speak('Sorry, something went wrong.', 'sad') }
    busy = false; rest()
  }
  $('send').onclick = sendText
  msg.onkeydown = e => { if (e.key === 'Enter') sendText() }

  window.desk?.onWake(() => wake())                 // desktop app: wake from outside
  setState('sleep')
}