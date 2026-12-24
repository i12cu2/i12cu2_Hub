// Client half of the local read-aloud plugin.
//
// Adds three things on top of the shipped read-aloud UI:
//   1. Auto read-aloud: after a reply finalizes, read it without clicking.
//   2. A self-driven PCM player (the shipped button's programmatic click has no
//      user activation, so its AudioContext stays suspended and stays silent).
//   3. A hover voice panel that lists the provider's voices.
window.__ModuleLoader__.load({
  id: '@local/dsh-read-aloud',
  factory(require) {
    const React = require('react')
    const h = React.createElement
    const { useEffect, useRef, useState } = React

    const STORAGE_KEY = 'dsh-auto-read-aloud-enabled'
    let enabled = true
    let armed = false
    // Turn whose stream armed the reader; only its final reply may read.
    let armedTurn
    let armedSession

    let autoReadStatus = ''
    let autoReadBridge = null
    function setAutoReadStatus(text) {
      autoReadStatus = text || ''
    }
    // ---- automatic read-aloud playback (self-driven) ----
    // Clicking the shipped speaker button is unreliable here: the programmatic
    // click carries no user activation (the browser leaves the new AudioContext
    // suspended, so the row animates without sound), and the button is rendered
    // only while the Host reports synthesis ready and the Peer is allowed. This
    // path calls the same read-aloud Remote the button calls and plays the PCM
    // itself, resuming the output before the first frame.
    let autoReading = null
    let autoAudio = null
    // What the UI shows about the reading in progress: which reply, which
    // segment of how many, and the text of the current segment as a preview.
    let autoReadView = null
    const readViewListeners = new Set()

    function publishReadView(next) {
      autoReadView = next
      for (const listener of readViewListeners) {
        try { listener(next) } catch {}
      }
    }

    function stopAutoReading() {
      const run = autoReading
      autoReading = null
      if (run) {
        try { run.abort.abort() } catch {}
        // Closing the player is what actually silences audio already handed to
        // WebAudio: aborting the request alone leaves queued buffers playing,
        // so a new reading would overlap the old one and sound like the same
        // sentence being read twice.
        try { if (run.player) run.player.close() } catch {}
        if (autoAudio === run.player) autoAudio = null
      }
      autoAudio = null
      // Always clear the published view: a stale one would leave the control
      // stuck on its stop state with nothing playing.
      publishReadView(null)
      setAutoReadStatus('')
    }

    function int16ToFloat(pcm) {
      const view = new DataView(pcm.buffer, pcm.byteOffset, pcm.byteLength)
      const out = new Float32Array(pcm.byteLength >> 1)
      for (let i = 0; i < out.length; i++) out[i] = view.getInt16(i * 2, true) / 32768
      return out
    }

    function base64ToBytes(text) {
      const binary = atob(text)
      const bytes = new Uint8Array(binary.length)
      for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i)
      return bytes
    }

    async function playReply({ messageId, sessionId, readAloud, t }) {
      if (!enabled || !readAloud) return
      stopAutoReading()
      const abort = new AbortController()
      const run = { abort }
      autoReading = run
      setAutoReadStatus(t('autoReading'))
      publishReadView({ messageId, phase: 'preparing', index: 0, total: 0 })
      try {
        const planResult = await readAloud.plan({ sessionId, messageId }, abort.signal)
        if (autoReading !== run) return
        if (!planResult || !planResult.ok) {
          const message = planResult && planResult.error ? planResult.error.message : 'unknown error'
          setAutoReadStatus(t('autoReadFailed') + message)
          autoReading = null
          publishReadView(null)
          return
        }
        const plan = planResult.value
        if (!plan.segments || plan.segments.length === 0) {
          setAutoReadStatus(t('autoReadNoText'))
          autoReading = null
          publishReadView(null)
          return
        }
        const context = new window.AudioContext()
        // Programmatic playback has no user activation, so an autoplay policy
        // may hand back a suspended context; resume it explicitly.
        if (context.state === 'suspended') {
          try { await context.resume() } catch {}
        }
        if (autoReading !== run) { try { context.close() } catch {}; return }
        // A context an autoplay policy refuses to start never advances its
        // clock, so the drain loops below would spin forever. Detect that on
        // the first frames and report it instead of hanging.
        let advanced = context.state === 'running'
        const startedAt = context.currentTime
        const player = (() => {
          const sources = new Set()
          let end = 0
          let closed = false
          return {
            enqueue(pcm, sampleRate) {
              if (closed) return
              const samples = int16ToFloat(pcm)
              if (samples.length === 0) return
              if (context.currentTime > startedAt) advanced = true
              const buffer = context.createBuffer(1, samples.length, sampleRate)
              buffer.copyToChannel(samples, 0)
              const source = context.createBufferSource()
              source.buffer = buffer
              source.connect(context.destination)
              const start = Math.max(end, context.currentTime + 0.05)
              source.start(start)
              end = start + buffer.duration
              sources.add(source)
              source.addEventListener('ended', () => { sources.delete(source) }, { once: true })
            },
            bufferedSeconds() { return Math.max(0, end - context.currentTime) },
            close() {
              // Idempotent: both an explicit stop and the run's own cleanup close it.
              if (closed) return
              closed = true
              for (const source of sources) { try { source.stop() } catch {} }
              sources.clear()
              try { void context.close() } catch {}
            },
          }
        })()
        autoAudio = player
        // Record the player on the run so a later stop can silence audio that is
        // already queued, not just the request still in flight.
        run.player = player
        const total = plan.segments.length
        // The plan's segments are disjoint ranges, so requesting each one once
        // and playing them in order can never repeat text. A large lead only
        // buffers that same sequence ahead of the playhead; it does not cause
        // requests to overlap. The lead must stay below the Host's own dispatch
        // margin (`dispatchBelowSeconds`) to keep one segment in flight.
        const LEAD_SECONDS = 6
        for (const [index, segment] of plan.segments.entries()) {
          if (autoReading !== run) return
          let waited = 0
          while (player.bufferedSeconds() > LEAD_SECONDS) {
            if (autoReading !== run) return
            await new Promise((resolve) => setTimeout(resolve, 120))
            waited += 120
            if (!advanced && waited > 4000) throw new Error('audio output did not start')
          }
          if (autoReading !== run) return
          publishReadView({ messageId, phase: 'speaking', index: index + 1, total, chars: segment.end - segment.start })
          setAutoReadStatus(t('autoReadingProgress').replace('{index}', String(index + 1)).replace('{total}', String(total)))
          const frames = readAloud.synthesize({
            sessionId, messageId, seq: plan.seq, voice: plan.voice,
            start: segment.start, end: segment.end,
          }, abort.signal)
          try {
            for await (const frame of frames) {
              if (autoReading !== run) return
              player.enqueue(base64ToBytes(frame.pcm), plan.sampleRate)
            }
          } catch (error) {
            // A range the Host no longer considers a segment means the plan is
            // stale. Stopping is correct: re-planning mid-read would restart
            // text that was already spoken.
            if (autoReading !== run) return
            const message = error && error.message ? error.message : String(error)
            setAutoReadStatus(t('autoReadFailed') + message)
            autoReading = null
            autoAudio = null
            player.close()
            publishReadView(null)
            return
          }
        }
        if (autoReading !== run) return
        // Let the queued audio finish, then release the device.
        let drained = 0
        while (player.bufferedSeconds() > 0.05) {
          if (autoReading !== run) return
          await new Promise((resolve) => setTimeout(resolve, 120))
          drained += 120
          // The queue cannot outlast its own audio; a clock that never advances
          // means the output was never running, so stop waiting.
          if (!advanced && drained > 4000) break
        }
        autoReading = null
        autoAudio = null
        player.close()
        publishReadView(null)
        setAutoReadStatus('')
      } catch (error) {
        if (autoReading !== run) return
        autoReading = null
        autoAudio = null
        console.warn('[auto-read] playback failed', error)
        const message = error && error.message ? error.message : String(error)
        setAutoReadStatus(t('autoReadFailed') + message)
        publishReadView(null)
      }
    }
    // A reply is eligible only while its Turn is the newest one, which keeps a
    // re-render of older history from starting a reading.
    function latestTurnOf(snapshot) {
      const order = snapshot && snapshot.timeline ? snapshot.timeline.turnOrder : undefined
      return order && order.length > 0 ? order[order.length - 1] : undefined
    }

    // The durable message of a Turn's closing reply. The Turn footer node
    // carries it as `closing.finalNode.messageId`, which is exactly what the
    // read-aloud Remote accepts, so playback no longer depends on a row
    // remounting or on finding a button in the DOM.
    function closingMessageOf(snapshot, turn) {
      if (!snapshot || !snapshot.nodes || !Array.isArray(snapshot.order)) return undefined
      for (let i = snapshot.order.length - 1; i >= 0; i--) {
        const node = snapshot.nodes.get(snapshot.order[i])
        if (!node || node.kind !== 'turn-tail') continue
        const data = node.data
        if (!data || (turn !== undefined && data.turn !== turn)) continue
        const closing = data.closing
        const id = closing && closing.finalNode ? closing.finalNode.messageId : undefined
        if (id !== undefined) return id
      }
      return undefined
    }

    function Watcher({ sessionId, useChat }) {
      const state = useChat((snapshot) => {
        const streaming = Boolean(snapshot && snapshot.legacy && snapshot.legacy.partial)
        const turn = latestTurnOf(snapshot)
        return streaming ? `stream:${turn}` : `idle:${turn}`
      })
      useEffect(() => {
        if (sessionId !== armedSession) {
          armedSession = sessionId
          armed = false
          armedTurn = undefined
          stopAutoReading()
        }
        if (!enabled) { armed = false; armedTurn = undefined; return }
        if (typeof state !== 'string' || !state.startsWith('stream:')) return
        // A new reply starts: drop the previous reading so the two never overlap.
        armed = true
        const turn = Number(state.slice('stream:'.length))
        armedTurn = Number.isFinite(turn) ? turn : undefined
        stopAutoReading()
      }, [sessionId, state])
      return null
    }

    // The reply being read is marked on its own action row: a colored outline
    // around the whole reply plus a "reading" badge, so the reader is obvious
    // without needing the exact spoken character. The anchor lives inside that
    // row, so the reply element is the closest node carrying the row.
    // Locate the reply element of one Turn. The action row sits in the Turn's
    // footer seat (`data-chat-turn`), and the answer itself is the last sibling
    // seat of the same Turn that is not the footer or the process disclosure.
    function findReplyElement(anchor) {
      const seat = anchor.closest('[data-chat-turn]')
      if (!seat) return null
      const turn = seat.getAttribute('data-chat-turn')
      // Rows of one Turn can sit inside a group wrapper, so search from the
      // nearest ancestor that also contains the Turn's other rows.
      let container = seat.parentElement
      let seats = []
      for (let depth = 0; depth < 4 && container; depth++) {
        seats = [...container.querySelectorAll(`[data-chat-turn="${turn}"]`)]
        if (seats.length > 1) break
        container = container.parentElement
      }
      if (seats.length === 0) return null
      for (let i = seats.length - 1; i >= 0; i--) {
        const kind = seats[i].getAttribute('data-chat-flow-kind') || ''
        if (kind === 'turn-tail' || kind === 'turn-process' || kind === 'turn-trigger') continue
        if (seats[i].contains(anchor)) continue
        return seats[i]
      }
      return null
    }

    function ReadingMarker({ sessionId, messageId }) {
      const [view, setView] = useState(autoReadView)
      const anchorRef = useRef(null)
      useEffect(() => {
        const listener = (next) => setView(next)
        readViewListeners.add(listener)
        setView(autoReadView)
        return () => { readViewListeners.delete(listener) }
      }, [])
      const mine = view !== null && view.messageId === messageId
      useEffect(() => {
        const anchor = anchorRef.current
        if (!mine || !anchor) return
        const target = findReplyElement(anchor) || anchor.closest('[data-chat-turn]')
        if (!target) return
        // A plain ring only, no tint: the user wants the reading framed, not
        // recolored. The frame is grown outward with padding and pulled back
        // with an equal negative margin, so it encloses the reply with breathing
        // room without covering or shifting any text.
        target.setAttribute('data-auto-read-active', '')
        const ring = '2px solid color-mix(in srgb, #4c7dff 85%, transparent)'
        target.style.outline = ring
        target.style.outlineOffset = '10px'
        target.style.borderRadius = '14px'
        target.style.transition = 'outline-color 160ms ease'
        try { target.scrollIntoView({ block: 'center', behavior: 'smooth' }) } catch {}
        return () => {
          target.removeAttribute('data-auto-read-active')
          target.style.outline = ''
          target.style.outlineOffset = ''
          target.style.borderRadius = ''
          target.style.transition = ''
        }
      }, [mine])
      // The reply itself carries the state: no extra badge in its action row.
      return h('span', { ref: anchorRef, style: { display: 'none' } })
    }

    function Trigger({ sessionId, messageId, useChat }) {
      // The closing message identity of the newest Turn. A row whose message is
      // not that one belongs to history, so remounting it while scrolling can
      // never consume the flag and start reading an old reply.
      const latestClosing = useChat
        ? useChat((snapshot) => closingMessageOf(snapshot, latestTurnOf(snapshot)))
        : undefined
      useEffect(() => {
        if (!enabled) return
        if (sessionId !== armedSession) return
        if (!armed) return
        if (latestClosing !== undefined && String(latestClosing) !== String(messageId)) return
        armed = false
        armedTurn = undefined
        const readAloud = autoReadBridge && autoReadBridge.get()
        if (!readAloud) {
          setAutoReadStatus(zh.autoReadUnavailable)
          return
        }
        void playReply({
          messageId, sessionId, readAloud,
          t: (key) => (zh[key] || key),
        })
      }, [sessionId, messageId, latestClosing])
      return h(ReadingMarker, { sessionId, messageId })
    }
    // ---- voice picker (hover panel) ----
    // The Host owns the voice list and the saved choice: `readAloud.follow()`
    // streams the current status, and `configure()` persists a new voice. The
    // panel only mirrors that state, so it never disagrees with what the next
    // reading will actually use.
    /** Latest status from the Host: { state, synthesis?: { voices, voice, sampleRate } }. */
    let voiceStatus = null
    const voiceListeners = new Set()

    function notifyVoices() {
      for (const listener of voiceListeners) { try { listener() } catch {} }
    }

    /** Read the voice list once; used when the panel first opens. */
    async function refreshVoices() {
      const readAloud = autoReadBridge && autoReadBridge.get()
      if (!readAloud || typeof readAloud.follow !== 'function') return
      const controller = new AbortController()
      // Take the first frame only: follow() is a long-lived stream.
      try {
        for await (const status of readAloud.follow(controller.signal)) {
          if (status) {
            voiceStatus = status
            notifyVoices()
          }
          break
        }
      } catch {}
      finally { try { controller.abort() } catch {} }
    }

    /** Persist a voice through the Host, then mirror it locally. */
    async function chooseVoice(voice) {
      const readAloud = autoReadBridge && autoReadBridge.get()
      if (!readAloud || typeof readAloud.configure !== 'function') return
      try {
        const result = await readAloud.configure({ voice })
        if (result && result.ok === false) {
          console.warn('[voice] configure rejected', result.error)
          return
        }
        if (voiceStatus && voiceStatus.synthesis) {
          voiceStatus = { ...voiceStatus, synthesis: { ...voiceStatus.synthesis, voice } }
          notifyVoices()
        }
      } catch (error) {
        console.warn('[voice] configure failed', error)
      }
    }

    /**
     * The hover panel: appears above the auto-read control, disappears when the
     * pointer leaves. It is absolutely positioned so opening it never reflows
     * the composer.
     */
    function VoicePanel({ t, onClose }) {
      const [, bump] = useState(0)
      useEffect(() => {
        const listener = () => bump((n) => n + 1)
        voiceListeners.add(listener)
        void refreshVoices()
        return () => { voiceListeners.delete(listener) }
      }, [])
      const synthesis = voiceStatus && voiceStatus.synthesis
      const voices = synthesis && Array.isArray(synthesis.voices) ? synthesis.voices : []
      const current = synthesis ? synthesis.voice : ''
      return h('div', {
        role: 'group',
        'aria-label': t('voicePanelTitle'),
        style: {
          position: 'absolute',
          bottom: '100%',
          left: 0,
          marginBottom: '8px',
          minWidth: '220px',
          maxWidth: '320px',
          padding: '8px',
          borderRadius: '10px',
          border: '1px solid var(--dsw-alias-border-l2, currentColor)',
          background: 'var(--dsw-specific-input-major, #1c1c1f)',
          boxShadow: '0 8px 24px rgba(0,0,0,0.35)',
          zIndex: 30,
          display: 'flex',
          flexDirection: 'column',
          gap: '6px',
        },
      },
      h('div', { style: { fontSize: '11px', opacity: 0.7 } }, t('voicePanelTitle')),
      voices.length === 0
        ? h('div', { style: { fontSize: '12px', opacity: 0.6 } }, t('voicePanelEmpty'))
        : h('div', { style: { display: 'flex', flexDirection: 'column', gap: '2px', maxHeight: '220px', overflowY: 'auto' } },
            voices.map((voice) => h('button', {
              key: voice,
              type: 'button',
              onClick: () => { void chooseVoice(voice) },
              'aria-pressed': voice === current,
              style: {
                display: 'flex', alignItems: 'center', gap: '6px',
                padding: '4px 8px', borderRadius: '6px', fontSize: '12px',
                textAlign: 'left', cursor: 'pointer',
                border: '1px solid ' + (voice === current
                  ? 'var(--dsw-alias-brand-primary, #4c7dff)'
                  : 'transparent'),
                background: voice === current
                  ? 'color-mix(in srgb, #4c7dff 18%, transparent)'
                  : 'transparent',
                color: voice === current
                  ? 'var(--dsw-alias-brand-primary, currentColor)'
                  : 'var(--dsw-alias-text-primary, currentColor)',
              },
            },
            h('span', { 'aria-hidden': true }, voice === current ? '●' : '○'),
            h('span', null, voice)))))
    }
    function AutoReadToggle({ t }) {
      // ……（下方是原有的自动朗读开关实现）
      const [autoOn, setAutoOn] = useState(enabled)
      // One control for the whole feature: it shows the setting while idle and
      // the progress (plus the stop verb) while a reply is being read, so the
      // composer never grows a second button or an extra row.
      const [reading, setReading] = useState(autoReadView !== null)
      useEffect(() => {
        const listener = () => setReading(autoReadView !== null)
        readViewListeners.add(listener)
        setReading(autoReadView !== null)
        return () => { readViewListeners.delete(listener) }
      }, [])
      const toggle = () => {
        enabled = !enabled
        if (!enabled) armed = false
        try { window.localStorage.setItem(STORAGE_KEY, enabled ? '1' : '0') } catch {}
        setAutoOn(enabled)
      }
      const status = ''
      // Reading progress lives on the button itself; only actionable failure
      // text is worth a second line, so the row does not repeat the state.
      const readingNow = autoReadView !== null
      const shown = status || (readingNow ? '' : autoReadStatus)
      const failing = autoReadStatus !== '' && autoReadStatus.indexOf('未找到') >= 0
      const view = autoReadView
      const readLabel = view === null ? ''
        : view.phase === 'preparing' ? t('autoReadingShort')
          : t('autoReadingShortProgress').replace('{index}', String(view.index)).replace('{total}', String(view.total))
      const onClick = () => {
        // While reading, the same control stops it; otherwise it toggles auto read.
        if (autoReadView !== null) { stopAutoReading(); return }
        toggle()
      }
      // Hover opens the voice panel; leaving closes it. A short close delay lets
      // the pointer travel from the button onto the panel without it vanishing.
      const [panelOpen, setPanelOpen] = useState(false)
      const closeTimer = useRef(0)
      const openPanel = () => {
        if (closeTimer.current) { window.clearTimeout(closeTimer.current); closeTimer.current = 0 }
        setPanelOpen(true)
      }
      const scheduleClose = () => {
        if (closeTimer.current) window.clearTimeout(closeTimer.current)
        closeTimer.current = window.setTimeout(() => {
          closeTimer.current = 0
          setPanelOpen(false)
        }, 220)
      }
      useEffect(() => () => {
        if (closeTimer.current) window.clearTimeout(closeTimer.current)
      }, [])
      return h('div', {
        style: { position: 'relative', display: 'inline-flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' },
        onMouseEnter: openPanel,
        onMouseLeave: scheduleClose,
      },
        panelOpen ? h(VoicePanel, { t, onClose: () => setPanelOpen(false) }) : null,
        h('button', {
          type: 'button',
          onClick,
          onFocus: openPanel,
          'aria-pressed': reading ? undefined : autoOn,
          title: reading ? t('autoReadStopHint') : autoOn ? t('onHint') : t('offHint'),
          style: {
            display: 'inline-flex', alignItems: 'center', gap: '6px',
            padding: '2px 10px', borderRadius: '999px', fontSize: '12px', lineHeight: '18px',
            cursor: 'pointer',
            border: reading
              ? '1px solid var(--dsw-alias-brand-primary, #4c7dff)'
              : '1px solid var(--dsw-alias-border-primary, currentColor)',
            background: reading ? 'color-mix(in srgb, #4c7dff 16%, transparent)' : 'transparent',
            color: reading || autoOn
              ? 'var(--dsw-alias-brand-primary, currentColor)'
              : 'var(--dsw-alias-text-secondary, currentColor)',
          },
        },
        h('span', { 'aria-hidden': true }, reading ? '⏹' : '🔊'),
        reading ? readLabel : (autoOn ? t('on') : t('off'))),
        shown ? h('span', {
          role: 'status',
          title: shown,
          style: {
            fontSize: '12px', lineHeight: '18px',
            color: failing
              ? 'var(--dsw-alias-state-error-primary, #e5484d)'
              : 'var(--dsw-alias-text-secondary, currentColor)',
          },
        }, shown) : null)
    }
    const NS = 'auto-read-aloud'
    const zh = {
      on: '自动朗读：开', off: '自动朗读：关',
      onHint: '回复完成后自动朗读，点击关闭', offHint: '点击开启自动朗读',
      autoReading: '正在准备朗读…',
      autoReadNoText: '这条回复没有可朗读的文字',
      autoReadFailed: '朗读失败：',
      autoReadingProgress: '朗读中 {index}/{total}',
      voicePanelTitle: '音色',
      voicePanelEmpty: '朗读服务没有上报音色',
    }
    const en = {
      on: 'Auto read: on', off: 'Auto read: off',
      onHint: 'Read replies automatically; click to turn off',
      offHint: 'Click to turn auto read on',
      autoReading: 'Preparing to read…',
      autoReadNoText: 'This reply has no readable text',
      autoReadFailed: 'Read-aloud failed: ',
      autoReadingProgress: 'Reading {index}/{total}',
      voicePanelTitle: 'Voice',
      voicePanelEmpty: 'The read-aloud service reports no voices',
    }
    return {
      inject: ['remote', 'slots', 'locale'],
      apply(ctx) {
        try {
          const saved = window.localStorage.getItem(STORAGE_KEY)
          if (saved === '0') enabled = false
          else if (saved === '1') enabled = true
        } catch {}
        ctx.effect(() => ctx.locale.register(NS, { zh, en }))
        // The read-aloud namespace is mounted by the official read-aloud UI; read
        // it without an inject requirement so absence degrades to a status line.
        autoReadBridge = { get: () => ctx.get('remote.readAloud') }
        ctx.slots.inject('conversation.input.overlay', () => ctx.slots.register({
          name: 'conversation.input.overlay', id: 'auto-read-aloud-watcher', order: 4,
        }, Watcher))
        ctx.slots.inject('conversation.chat.assistant-actions', () => ctx.slots.register({
          name: 'conversation.chat.assistant-actions', id: 'auto-read-aloud-trigger', order: 30,
        }, Trigger))
        ctx.slots.inject('conversation.composer.dock', () => ctx.slots.register({
          name: 'conversation.composer.dock', id: 'auto-read-aloud-toggle', order: 40, locale: NS,
        }, AutoReadToggle))
      },
    }
  },
})
