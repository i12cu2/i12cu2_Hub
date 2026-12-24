// Client half of the global hotkey dictation plugin.
//
// Two ways to dictate, sharing one capture/segment/transcribe core:
//   1. The composer's microphone button (click to start, click to stop).
//   2. A system-wide hotkey (hold to talk, release to send) driven by the Host
//      process, so it works while DSH is in the background.
window.__ModuleLoader__.load({
  id: '@local/dsh-voice-dictation',
  factory(require) {
    const React = require('react')
    const h = React.createElement
    const { useEffect, useRef, useState } = React
    // ---- live dictation state (one recording at a time) ----
    let dictation = null
    let dictationState = 'idle'
    let dictationError = ''
    let dictationNotice = ''
    /** Last finalized transcript of the current dictation, used by the hotkey sender. */
    let lastTranscript = ''
    let speechBridge = null
    const dictationListeners = new Set()
    function notifyDictation() {
      for (const listener of dictationListeners) {
        try { listener() } catch {}
      }
    }

    function setDictation(next, error) {
      dictationState = next
      dictationError = error || ''
      if (next === 'idle' || next === 'starting' || next === 'recording') dictationNotice = ''
      notifyDictation()
    }

    function setDictationNotice(text) {
      dictationNotice = text || ''
      notifyDictation()
    }

    // ---- top-most overlay window (owned by the Host process) ----
    // The window lives outside the page so it floats above every application and
    // keeps showing while DSH is in the background. The page only pushes what it
    // should display; failures are ignored because the overlay is a nicety.
    function overlay(payload) {
      try {
        void fetch('/dsh-hotkey/overlay', {
          method: 'POST',
          headers: { 'content-type': 'application/json' },
          body: JSON.stringify(payload),
        }).catch(() => {})
      } catch {}
    }

    // Every overlay write bumps this token. A delayed hide from a previous
    // dictation can then tell it is stale and leave a newer window alone,
    // which is what keeps a quick second press from losing its display.
    let overlaySeq = 0

    // The overlay shows a transcript, not one line: finished phrases stay on
    // screen so the user can read back what was already recognized, the phrase
    // still being decoded refreshes in place at the bottom, and older lines
    // scroll up once the window fills.
    /** Finalized phrases for the current dictation, oldest first. */
    let overlayFinalized = []
    /** The phrase currently being decoded; replaced on every refresh. */
    let overlayPartial = ''
    /** Upper bound of retained lines, so a long session cannot grow forever. */
    const OVERLAY_MAX_LINES = 40

    /** @returns the transcript the window should render. */
    function overlayLines() {
      const lines = overlayFinalized.slice(-OVERLAY_MAX_LINES)
      const partial = String(overlayPartial || '').trim()
      if (partial) lines.push(partial)
      return lines
    }

    function overlayShow(state, tone) {
      overlaySeq += 1
      overlay({
        visible: true,
        state: state || '',
        lines: overlayLines(),
        text: String(overlayPartial || ''),
        tone: tone || 'info',
      })
    }

    function overlayRecording() {
      overlayShow('正在录音…（松开右 Ctrl 发送，按 Esc 取消）', 'info')
    }

    function overlayRecognizing(partial) {
      // Only the live phrase changes here; finalized ones stay untouched.
      overlayPartial = String(partial || '')
      overlayShow('识别中…（按 Esc 取消）', 'info')
    }

    function overlaySent() {
      overlayShow('已发送', 'ok')
      const token = overlaySeq
      window.setTimeout(() => {
        // Another dictation started in the meantime: keep its window up.
        if (overlaySeq !== token) return
        overlay({ visible: false })
      }, 5000)
    }

    function overlayError(text) {
      if (text) overlayPartial = String(text)
      overlayShow('出错了，未发送', 'error')
      const token = overlaySeq
      // An error stays longer than a success, so it is readable.
      window.setTimeout(() => {
        if (overlaySeq !== token) return
        overlay({ visible: false })
      }, 10000)
    }

    /** Reset the transcript for a fresh dictation. */
    function overlayReset() {
      overlayFinalized = []
      overlayPartial = ''
    }

    /** Keep a finished phrase, so it stays readable above the live one. */
    function overlayCommit(text) {
      const line = String(text || '').trim()
      if (line) {
        overlayFinalized.push(line)
        if (overlayFinalized.length > OVERLAY_MAX_LINES) overlayFinalized.shift()
      }
      overlayPartial = ''
    }

    function overlayHide() {
      overlaySeq += 1
      overlay({ visible: false })
    }
    function encodeWave(samples) {
      const bytes = new Uint8Array(44 + samples.length * 2)
      const view = new DataView(bytes.buffer)
      const text = (at, value) => { for (let i = 0; i < value.length; i++) bytes[at + i] = value.charCodeAt(i) }
      text(0, 'RIFF'); view.setUint32(4, bytes.length - 8, true); text(8, 'WAVE'); text(12, 'fmt ')
      view.setUint32(16, 16, true); view.setUint16(20, 1, true); view.setUint16(22, 1, true)
      view.setUint32(24, 16000, true); view.setUint32(28, 32000, true)
      view.setUint16(32, 2, true); view.setUint16(34, 16, true); text(36, 'data')
      view.setUint32(40, samples.length * 2, true)
      for (let i = 0; i < samples.length; i++) {
        const value = Math.max(-1, Math.min(1, samples[i]))
        view.setInt16(44 + i * 2, Math.round(value * (value < 0 ? 32768 : 32767)), true)
      }
      return bytes
    }

    function bytesToBase64(bytes) {
      let text = ''
      for (let i = 0; i < bytes.length; i += 8192) text += String.fromCharCode(...bytes.subarray(i, i + 8192))
      return btoa(text)
    }

    function linearResample(input, inputRate) {
      if (inputRate === 16000) return input
      const ratio = inputRate / 16000
      const length = Math.max(1, Math.floor(input.length / ratio))
      const output = new Float32Array(length)
      for (let i = 0; i < length; i++) {
        const pos = i * ratio
        const i0 = Math.floor(pos)
        const frac = pos - i0
        const a = input[i0] || 0
        const b = i0 + 1 < input.length ? input[i0 + 1] : a
        output[i] = a * (1 - frac) + b * frac
      }
      return output
    }

    async function resampleTo16k(samples, inputRate) {
      if (inputRate === 16000) return samples
      try {
        const targetLength = Math.max(1, Math.round(samples.length * 16000 / inputRate))
        const offline = new OfflineAudioContext(1, targetLength, 16000)
        const buffer = offline.createBuffer(1, samples.length, inputRate)
        buffer.copyToChannel(samples, 0)
        const source = offline.createBufferSource()
        source.buffer = buffer
        source.connect(offline.destination)
        source.start()
        const rendered = await offline.startRendering()
        return rendered.getChannelData(0)
      } catch {
        return linearResample(samples, inputRate)
      }
    }
    class LiveDictation {
      constructor(transcribe, overlayEcho, onPhraseFinal) {
        this.transcribe = transcribe
        this.overlayEcho = overlayEcho
        this.onPhraseFinal = onPhraseFinal
        this.active = false
        this.stopping = false
        this.stopPromise = null
        this.stream = null
        this.ctx = null
        this.processor = null
        this.source = null
        this.gain = null
        this.inputActions = null
        this.gen = 0
        this.rate = 16000
        this.chunks = []
        this.buffered = 0
        this.speechActive = false
        this.silenceSamples = 0
        this.lastLoudEnd = 0
        this.noiseFloor = 0.004
        this.preRollSamples = 0
        this.endSilenceSamples = 0
        this.maxPhraseSamples = 0
        this.tasks = []
        this.busy = false
        this.timer = null
        this.ended = false
        this.idleResolve = null
        this.liveText = ''
        this.liveLen = 0
        this.caretSpan = null
      }

      async start(inputActions) {
        if (this.active) return
        const mediaDevices = navigator.mediaDevices
        if (!mediaDevices || !mediaDevices.getUserMedia || typeof window.AudioContext === 'undefined') {
          const error = new Error('microphone unavailable')
          error.name = 'NotSupportedError'
          throw error
        }
        this.gen += 1
        const gen = this.gen
        const stream = await mediaDevices.getUserMedia({
          audio: { echoCancellation: true, noiseSuppression: true }, video: false,
        })
        let context
        try { context = new window.AudioContext({ sampleRate: 16000 }) }
        catch { context = new window.AudioContext() }
        if (context.state === 'suspended') { try { await context.resume() } catch {} }
        const source = context.createMediaStreamSource(stream)
        const processor = context.createScriptProcessor(4096, 1, 1)
        const gain = context.createGain()
        gain.gain.value = 0
        source.connect(processor)
        processor.connect(gain)
        gain.connect(context.destination)
        this.stream = stream
        this.ctx = context
        this.processor = processor
        this.source = source
        this.gain = gain
        this.inputActions = inputActions
        this.caretSpan = inputActions.captureInsertion()
        this.liveText = ''
        this.liveLen = 0
        this.rate = context.sampleRate
        this.preRollSamples = Math.round(this.rate * 0.35)
        this.endSilenceSamples = Math.round(this.rate * 0.9)
        this.maxPhraseSamples = Math.round(this.rate * 20)
        this.chunks = []
        this.buffered = 0
        this.speechActive = false
        this.silenceSamples = 0
        this.lastLoudEnd = 0
        this.noiseFloor = 0.004
        this.tasks = []
        this.busy = false
        this.ended = false
        this.active = true
        this.stopping = false
        this.stopPromise = null
        processor.onaudioprocess = (event) => {
          if (!this.active || this.gen !== gen) return
          const input = event.inputBuffer.getChannelData(0)
          this.onBlock(new Float32Array(input))
        }
        this.timer = window.setInterval(() => this.tick(), 1200)
      }

      onBlock(block) {
        let sum = 0
        for (let i = 0; i < block.length; i++) sum += block[i] * block[i]
        const rms = Math.sqrt(sum / block.length)
        if (rms < 0.02) this.noiseFloor = this.noiseFloor * 0.95 + rms * 0.05
        const threshold = Math.max(0.008, Math.min(0.02, this.noiseFloor * 2.5))
        const loud = rms > threshold
        this.chunks.push(block)
        this.buffered += block.length
        if (loud) {
          this.speechActive = true
          this.silenceSamples = 0
          this.lastLoudEnd = this.buffered
        } else if (this.speechActive) {
          this.silenceSamples += block.length
        }
        if (this.speechActive) {
          if (this.silenceSamples >= this.endSilenceSamples) {
            this.finalizePhrase(Math.min(this.buffered, this.lastLoudEnd + Math.round(this.rate * 0.15)))
          } else if (this.buffered >= this.maxPhraseSamples) {
            this.finalizePhrase(this.buffered)
          }
        } else {
          while (this.buffered > this.preRollSamples && this.chunks.length > 1) {
            const first = this.chunks.shift()
            this.buffered -= first.length
          }
        }
      }

      snapshot(endIndex) {
        const take = Math.max(0, Math.min(endIndex, this.buffered))
        const output = new Float32Array(take)
        let offset = 0
        for (const chunk of this.chunks) {
          if (offset >= take) break
          const remaining = take - offset
          const piece = chunk.length <= remaining ? chunk : chunk.subarray(0, remaining)
          output.set(piece, offset)
          offset += piece.length
        }
        return output
      }

      finalizePhrase(endIndex) {
        const samples = this.snapshot(endIndex)
        this.chunks = []
        this.buffered = 0
        this.speechActive = false
        this.silenceSamples = 0
        this.lastLoudEnd = 0
        if (samples.length > 0) {
          this.tasks.push({ kind: 'final', samples, rate: this.rate })
          void this.pump()
        }
      }

      tick() {
        if (!this.active || this.busy || this.tasks.length > 0) return
        if (!this.speechActive || this.buffered < Math.round(this.rate * 0.3)) return
        this.tasks.push({ kind: 'partial', samples: this.snapshot(this.buffered), rate: this.rate })
        void this.pump()
      }

      async pump() {
        if (this.busy) return
        const task = this.tasks.shift()
        if (!task) { this.checkIdle(); return }
        this.busy = true
        try {
          const samples16k = await resampleTo16k(task.samples, task.rate)
          const audioBase64 = bytesToBase64(encodeWave(samples16k))
          const result = await this.transcribe({ audioBase64, providerId: 'sensevoice-local' }, new AbortController().signal)
          if (result && result.ok && result.value && result.value.text) {
            this.applyText(result.value.text)
            lastTranscript = result.value.text
            setDictationNotice('')
          } else if (result && !result.ok) {
            const message = result.error && result.error.message ? result.error.message : 'unknown error'
            console.warn('[live-dictation] transcription rejected', result.error)
            setDictationNotice('识别失败：' + message)
          }
        } catch (error) {
          console.warn('[live-dictation] transcription failed', error)
          setDictationNotice('识别失败：' + (error && error.message ? error.message : String(error)))
        }
        if (task.kind === 'final') this.commitPhrase()
        this.busy = false
        if (this.tasks.length > 0) void this.pump()
        else this.checkIdle()
      }

      applyText(text) {
        if (!this.inputActions) return
        const clean = text.trim()
        if (!clean) return
        if (!this.caretSpan) this.caretSpan = this.inputActions.captureInsertion()
        let ok = false
        if (this.liveLen > 0) {
          const span = {
            start: Math.max(0, this.caretSpan.start - this.liveLen),
            end: this.caretSpan.end,
            draftRev: this.caretSpan.draftRev,
          }
          ok = this.inputActions.insertText(clean, span)
        } else {
          ok = this.inputActions.insertText(clean, this.caretSpan)
        }
        if (!ok) {
          this.caretSpan = this.inputActions.captureInsertion()
          if (this.liveText && clean.startsWith(this.liveText)) {
            const delta = clean.slice(this.liveText.length)
            ok = delta ? this.inputActions.insertText(delta, this.caretSpan) : true
          } else {
            ok = this.inputActions.insertText(clean, this.caretSpan)
          }
        }
        if (ok) {
          this.liveText = clean
          this.liveLen = clean.length
          this.caretSpan = this.inputActions.captureInsertion()
          // Echo the text being recognized into the top-most window, so a
          // background dictation is still visible.
          if (this.overlayEcho) { try { this.overlayEcho(clean) } catch {} }
        } else {
          console.warn('[live-dictation] draft locked or changed; phrase update dropped')
        }
      }

      commitPhrase() {
        // The phrase is final: move it into the transcript so it stays visible
        // above the next one instead of being overwritten.
        if (this.onPhraseFinal && this.liveText) {
          try { this.onPhraseFinal(this.liveText) } catch {}
        }
        this.liveText = ''
        this.liveLen = 0
        if (this.inputActions) this.caretSpan = this.inputActions.captureInsertion()
      }

      checkIdle() {
        if (this.ended && !this.busy && this.tasks.length === 0) {
          const resolve = this.idleResolve
          this.idleResolve = null
          if (resolve) resolve()
        }
      }

      async stop() {
        if (this.stopping) return this.stopPromise
        this.stopping = true
        this.stopPromise = (async () => {
          this.active = false
          this.gen += 1
          if (this.timer) { window.clearInterval(this.timer); this.timer = null }
          try {
            if (this.buffered > 0 && this.speechActive) {
              const end = Math.min(this.buffered, this.lastLoudEnd + Math.round(this.rate * 0.15))
              this.finalizePhrase(end)
            }
          } catch {}
          this.chunks = []
          this.buffered = 0
          this.speechActive = false
          this.silenceSamples = 0
          this.lastLoudEnd = 0
          try { if (this.processor) this.processor.onaudioprocess = null } catch {}
          try { this.processor && this.processor.disconnect() } catch {}
          try { this.source && this.source.disconnect() } catch {}
          try { this.gain && this.gain.disconnect() } catch {}
          try { this.stream && this.stream.getTracks().forEach((track) => track.stop()) } catch {}
          try { if (this.ctx && this.ctx.state !== 'closed') await this.ctx.close() } catch {}
          this.stream = null; this.ctx = null; this.processor = null; this.source = null; this.gain = null
          this.ended = true
          if (this.busy || this.tasks.length > 0) {
            await new Promise((resolve) => { this.idleResolve = resolve; this.checkIdle() })
          }
        })()
        return this.stopPromise
      }
    }

    async function beginDictation(inputActions, transcribe, hasSpeech, t, overlayEcho, onPhraseFinal) {
      if (dictation) return
      if (!inputActions || typeof transcribe !== 'function') {
        setDictation('error', t('dictErrorFail'))
        window.setTimeout(() => { if (dictationState === 'error') setDictation('idle') }, 3500)
        return
      }
      let available = false
      try { available = hasSpeech ? Boolean(hasSpeech()) : true } catch (error) {
        console.warn('[live-dictation] speech service check failed', error)
      }
      if (!available) {
        setDictation('error', t('dictErrorUnavailable'))
        window.setTimeout(() => { if (dictationState === 'error') setDictation('idle') }, 3500)
        return
      }
      const instance = new LiveDictation(transcribe, overlayEcho, onPhraseFinal)
      dictation = instance
      setDictation('starting')
      try {
        await instance.start(inputActions)
        if (dictation !== instance) { void instance.stop(); return }
        setDictation('recording')
      } catch (error) {
        if (dictation === instance) dictation = null
        console.warn('[live-dictation] start failed', error)
        const name = error && error.name
        const message = name === 'NotAllowedError' || name === 'SecurityError' ? t('dictErrorPerm')
          : name === 'NotFoundError' || name === 'OverconstrainedError' ? t('dictErrorNoMic')
            : name === 'NotSupportedError' ? t('dictUnsupported') : t('dictErrorFail')
        setDictation('error', message)
        window.setTimeout(() => { if (dictationState === 'error') setDictation('idle') }, 3500)
      }
    }

    async function endDictation() {
      const instance = dictation
      if (!instance) return
      dictation = null
      setDictation('stopping')
      try { await instance.stop() } finally { if (!dictation) setDictation('idle') }
    }
    // ---- global hotkey dictation ----
    // The Host process polls the right Ctrl key system-wide, so this works while
    // DSH is in the background. Events arrive over Server-Sent Events. The flow:
    // press -> stop any reading (its audio would be recorded), start dictation,
    // show the window; release -> stop, wait for the final phrase, append to the
    // draft, send; Esc while holding -> cancel without sending.
    let hotkeySource = null
    let hotkeySession = null
    let hotkeyState = 'idle'          // idle | recording | finishing
    let hotkeyStartedAt = 0
    let hotkeySawText = false
    /**
     * The draft as it was when the dictation began writing, or null when it was
     * empty. Cancelling restores this text, which removes every phrase the
     * dictation added without depending on caret arithmetic.
     */
    let hotkeyBaseDraft = null

    /** Shortest press that counts as speech rather than a stray tap. */
    const HOTKEY_MIN_HOLD_MS = 400

    function hotkeyBridge() {
      const speech = speechBridge || {}
      return {
        transcribe: speech.transcribe,
        hasSpeech: speech.hasSpeech,
      }
    }

    function readDraft(inputActions) {
      try {
        const span = inputActions?.captureInsertion?.()
        return span && typeof span.start === 'number' ? span.start : 0
      } catch { return 0 }
    }

    /**
     * Remove what this dictation wrote, leaving any text the user typed before
     * pressing the key untouched. Cancelling a dictation means discarding the
     * speech, not the whole draft.
     * @param session - the composer the dictation wrote into.
     */
    function clearDraft(session) {
      const inputActions = session?.inputActions
      if (!inputActions) return
      try {
        // Restore the draft captured when dictation started. Replacing the whole
        // draft is what makes this reliable across several phrases: deleting a
        // caret range only removed the newest one, because the caret had already
        // moved past the earlier insertions.
        if (typeof inputActions.setDraft === 'function') {
          inputActions.setDraft(hotkeyBaseDraft ?? '')
        } else {
          // Older surface without setDraft: fall back to clearing a caret range.
          const span = inputActions.captureInsertion?.()
          if (!span || typeof span.start !== 'number' || span.end <= 0) return
          inputActions.insertText('', { start: 0, end: span.end, draftRev: span.draftRev })
        }
      } catch (error) {
        console.warn('[hotkey] clearing the dictated text failed', error)
      } finally {
        hotkeyBaseDraft = null
      }
    }

    /** The composer the hotkey should write into; set by the active session slot. */
    let hotkeyTarget = null
    /** Set by Esc while the key is held, so the release does not send. */
    let hotkeyCancelled = false

    // ---- hotkey binding UI ----
    // The active key lives in the Host (the listener polls it), so the page only
    // reads and writes it through the route.
    /** Current binding as reported by the Host. */
    let hotkeyBinding = { vk: 0xA3, name: 'right-ctrl' }
    /** True while the picker is waiting for the user to press a key. */
    let hotkeyCapturing = false
    /**
     * When the capture finished. Events arriving just after it belong to the
     * very press that chose the key, so they are ignored for a short window.
     */
    let hotkeyCaptureEndedAt = 0
    /** Grace period after capture during which hotkey events are discarded. */
    const HOTKEY_CAPTURE_GRACE_MS = 800
    const hotkeyListeners = new Set()

    function notifyHotkey() {
      for (const listener of hotkeyListeners) { try { listener() } catch {} }
    }

    /** Read the active binding from the Host. */
    async function refreshHotkey() {
      try {
        const response = await fetch('/dsh-hotkey/hotkey', { cache: 'no-store' })
        if (!response.ok) return
        const data = await response.json()
        if (data && Number.isInteger(data.vk)) {
          hotkeyBinding = {
            vk: data.vk,
            name: String(data.name || `VK 0x${data.vk.toString(16)}`),
            mods: Array.isArray(data.mods) ? data.mods : [],
          }
          notifyHotkey()
        }
      } catch {}
    }

    /** Write a new binding to the Host; the listener picks it up on its next tick. */
    async function applyHotkey(vk, name, mods = []) {
      try {
        const response = await fetch('/dsh-hotkey/hotkey', {
          method: 'POST',
          headers: { 'content-type': 'application/json' },
          body: JSON.stringify({ vk, name, mods }),
        })
        if (response.ok) {
          hotkeyBinding = { vk, name, mods }
          notifyHotkey()
        }
      } catch {}
    }


    function notifyHotkey() {
      for (const listener of hotkeyListeners) { try { listener() } catch {} }
    }

    /** Read the active binding from the Host. */
    async function refreshHotkey() {
      try {
        const response = await fetch('/dsh-hotkey/hotkey', { cache: 'no-store' })
        if (!response.ok) return
        const data = await response.json()
        if (data && Number.isInteger(data.vk)) {
          hotkeyBinding = {
            vk: data.vk,
            name: String(data.name || `VK 0x${data.vk.toString(16)}`),
            mods: Array.isArray(data.mods) ? data.mods : [],
          }
          notifyHotkey()
        }
      } catch {}
    }

    /** Write a new binding to the Host; the listener picks it up on its next tick. */
    async function applyHotkey(vk, name, mods = []) {
      try {
        const response = await fetch('/dsh-hotkey/hotkey', {
          method: 'POST',
          headers: { 'content-type': 'application/json' },
          body: JSON.stringify({ vk, name, mods }),
        })
        if (response.ok) {
          hotkeyBinding = { vk, name, mods }
          notifyHotkey()
        }
      } catch {}
    }

    /**
     * Turn a DOM keyboard event into a Windows virtual-key code.
     * @param event - the keydown event captured by the picker.
     * @returns the binding, or undefined for keys that cannot be a hotkey.
     */
    function vkFromEvent(event) {
      const code = event.code || ''
      const key = event.key || ''
      // Location tells the two Ctrl/Alt/Shift pairs apart: 1 = left, 2 = right.
      if (code === 'ControlLeft') return { vk: 0xA2, name: 'left-ctrl' }
      if (code === 'ControlRight') return { vk: 0xA3, name: 'right-ctrl' }
      if (code === 'AltLeft') return { vk: 0xA4, name: 'left-alt' }
      if (code === 'AltRight') return { vk: 0xA5, name: 'right-alt' }
      if (code === 'ShiftLeft') return { vk: 0xA0, name: 'left-shift' }
      if (code === 'ShiftRight') return { vk: 0xA1, name: 'right-shift' }
      // Function keys F1..F24 occupy 0x70..0x87 contiguously.
      const fn = /^F(\d{1,2})$/.exec(key)
      if (fn) {
        const index = Number(fn[1])
        // F13..F24 are not physically present on normal keyboards; seeing one
        // means the OS/driver reported a remapped key (right Shift on some
        // layouts arrives as F23), so refuse it rather than bind nonsense.
        if (index >= 1 && index <= 12) return { vk: 0x6F + index, name: key }
      }
      if (code === 'ScrollLock') return { vk: 0x91, name: 'scroll-lock' }
      if (code === 'Pause') return { vk: 0x13, name: 'pause' }
      if (code === 'Insert') return { vk: 0x2D, name: 'insert' }
      if (code === 'Home') return { vk: 0x24, name: 'home' }
      if (code === 'End') return { vk: 0x23, name: 'end' }
      if (code === 'PageUp') return { vk: 0x21, name: 'page-up' }
      if (code === 'PageDown') return { vk: 0x22, name: 'page-down' }
      // Common "second key" choices for a combo.
      if (code === 'Space') return { vk: 0x20, name: 'space' }
      if (code === 'Tab') return { vk: 0x09, name: 'tab' }
      if (code === 'Enter') return { vk: 0x0D, name: 'enter' }
      if (code === 'Backspace') return { vk: 0x08, name: 'backspace' }
      if (code === 'Delete') return { vk: 0x2E, name: 'delete' }
      if (code === 'ArrowUp') return { vk: 0x26, name: 'up' }
      if (code === 'ArrowDown') return { vk: 0x28, name: 'down' }
      if (code === 'ArrowLeft') return { vk: 0x25, name: 'left' }
      if (code === 'ArrowRight') return { vk: 0x27, name: 'right' }
      if (code === 'Backquote') return { vk: 0xC0, name: '`' }
      // Keys around the right-hand cluster: the Menu/Context key (right of
      // right-Alt), the Windows keys, and other dedicated keys.
      if (code === 'ContextMenu') return { vk: 0x5D, name: 'menu' }
      if (code === 'MetaLeft') return { vk: 0x5B, name: 'left-win' }
      if (code === 'MetaRight') return { vk: 0x5C, name: 'right-win' }
      if (code === 'CapsLock') return { vk: 0x14, name: 'caps-lock' }
      if (code === 'NumLock') return { vk: 0x90, name: 'num-lock' }
      if (code === 'PrintScreen') return { vk: 0x2C, name: 'print-screen' }
      if (code === 'NumpadAdd') return { vk: 0x6B, name: 'num-plus' }
      if (code === 'NumpadSubtract') return { vk: 0x6D, name: 'num-minus' }
      if (code === 'NumpadMultiply') return { vk: 0x6A, name: 'num-star' }
      if (code === 'NumpadDivide') return { vk: 0x6F, name: 'num-slash' }
      if (code === 'NumpadDecimal') return { vk: 0x6E, name: 'num-dot' }
      // A single printable character maps through its ASCII upper-case code.
      if (key.length === 1) {
        const upper = key.toUpperCase()
        const ascii = upper.charCodeAt(0)
        if (ascii >= 0x30 && ascii <= 0x5A) return { vk: ascii, name: upper }
      }
      // Last resort: the browser still exposes the Windows virtual-key code for
      // almost every physical key, including ones with no `code` mapping above
      // (vendor keys, the Menu key on some layouts). Using it means no key is
      // silently ignored and mis-bound to whatever the user presses next.
      const legacy = Number(event.keyCode) || 0
      if (legacy >= 1 && legacy <= 255) {
        const label = key && key.length <= 12 && key !== 'Unidentified'
          ? key.toLowerCase()
          : `VK 0x${legacy.toString(16)}`
        return { vk: legacy, name: label }
      }
      return undefined
    }

    /**
     * Subscribe to the Host's key stream.
     * @param getTarget - resolves the live composer actions for the active session.
     * @returns disposer closing the stream.
     */
    function connectHotkey(getTarget) {
      try { hotkeySource?.close() } catch {}
      let source
      let retryTimer = 0
      let stopped = false

      /**
       * Reconnect ourselves instead of trusting EventSource's built-in retry.
       * When the Host plugin is reloaded its routes are unregistered for a
       * moment, so a reconnect attempt during that window answers 404. Per the
       * HTML spec a non-200 response fails the connection for good and the
       * browser never retries, which is why the overlay silently stopped
       * working after every plugin reload until the page was refreshed.
       */
      function schedule() {
        if (stopped || retryTimer) return
        retryTimer = window.setTimeout(() => {
          retryTimer = 0
          open()
        }, 1500)
      }

      function open() {
        if (stopped) return
        try { source?.close() } catch {}
        try {
          source = new EventSource('/dsh-hotkey/events')
        } catch (error) {
          console.warn('[hotkey] EventSource unavailable', error)
          schedule()
          return
        }
        hotkeySource = source
        source.onopen = () => { console.log('[hotkey] SSE connected') }
        source.onerror = () => {
          console.warn('[hotkey] SSE lost; reconnecting')
          // Close first: an EventSource that failed on an HTTP status would
          // otherwise sit idle forever and never reconnect on its own.
          try { source?.close() } catch {}
          schedule()
        }
        source.onmessage = (message) => onHotkeyEvent(message)
      }

      /** Handle one SSE frame; identical for every reconnected EventSource. */
      function onHotkeyEvent(message) {
        let event
        try { event = JSON.parse(message.data) } catch { return }
        // While the picker is capturing, the key the user presses to rebind is
        // also a real press on the previous binding. Acting on it would start a
        // dictation with no microphone intent and leave an error on screen, so
        // the capture window swallows hotkey events entirely.
        // Only the press that rebinds the key may be swallowed. A stale flag
        // would mute the hotkey forever, so the elapsed check is bounded and a
        // capture older than the grace period is treated as finished.
        const capturingNow = hotkeyCapturing
          && Date.now() - hotkeyCaptureEndedAt <= HOTKEY_CAPTURE_GRACE_MS
        const inGrace = Date.now() - hotkeyCaptureEndedAt < HOTKEY_CAPTURE_GRACE_MS
        if (capturingNow || inGrace) {
          console.log('[hotkey] ignoring', event.kind, 'while capturing a new key')
          return
        }
        const target = getTarget()
        console.log('[hotkey] event', event.kind, 'target?', Boolean(target))
        // Even without a composer (no session on screen yet), show that the key
        // was pressed: a silent no-op here is indistinguishable from a broken
        // listener.
        if (!target && event.kind === 'down') {
          overlayShow('检测到按键，但没有可用输入框', 'error')
          window.setTimeout(() => { overlay({ visible: false }) }, 3000)
          return
        }
        if (!target) return
        if (event.kind === 'down') {
          hotkeyCancelled = false
          lastTranscript = ''
          void hotkeyBegin(target)
        } else if (event.kind === 'up') {
          void hotkeyEnd(target, Number(event.heldMs) || 0, hotkeyCancelled)
        } else if (event.kind === 'cancel') {
          // Esc is detected by the listener, so it also works while DSH is in
          // the background and the page receives no key events.
          if (hotkeyState === 'recording') {
            hotkeyCancelled = true
            // Clear immediately: the user aborted, so what was already dictated
            // should disappear now rather than after the key is released.
            clearDraft(target)
            hotkeyBaseDraft = null
            overlayShow('已取消 · 识别内容已清空，松开不会发送', 'error')
            // Stop capturing right away; the release then only settles state.
            void endDictation().catch(() => {})
          }
        }
      }

      open()
      return () => {
        stopped = true
        if (retryTimer) { window.clearTimeout(retryTimer); retryTimer = 0 }
        try { source?.close() } catch {}
      }
    }

    /** Begin a hotkey-driven dictation on the given composer. */
    async function hotkeyBegin(session) {
      const { inputActions, t } = session
      if (hotkeyState !== 'idle' || dictation) return
      hotkeyState = 'recording'
      hotkeyStartedAt = Date.now()
      hotkeySawText = false
      hotkeyBaseDraft = null
      // A new dictation starts a new transcript; the previous one is done.
      overlayReset()
      const bridge = hotkeyBridge()
      if (typeof bridge.transcribe !== 'function') {
        overlayError('语音识别服务未就绪')
        hotkeyState = 'idle'
        return
      }
      // Remember the draft before the first phrase lands: cancelling restores
      // exactly this text, so the earlier phrases disappear with the latest one.
      hotkeyBaseDraft = typeof session.draft === 'string' ? session.draft : null
      overlayRecording()
      try {
        await beginDictation(
          inputActions, bridge.transcribe, bridge.hasSpeech, t,
          (text) => {
            hotkeySawText = hotkeySawText || Boolean(text)
            overlayRecognizing(text)
          },
          // A finalized phrase moves into the transcript and stays there.
          (finalText) => { overlayCommit(finalText) },
        )
      } catch (error) {
        overlayError(error && error.message ? error.message : '无法开始录音')
        hotkeyState = 'idle'
      }
    }

    /** Finish a hotkey dictation: stop capture, wait for the final phrase, send. */
    async function hotkeyEnd(session, heldMs, cancelled) {
      if (hotkeyState !== 'recording') return
      hotkeyState = 'finishing'
      const { inputActions, t } = session
      const tooShort = heldMs < HOTKEY_MIN_HOLD_MS && !hotkeySawText
      // Stop capture first; this also flushes a still-open phrase. The settle is
      // bounded, because a stalled recognition would otherwise leave the state
      // stuck at "finishing" forever and the control would never send.
      try {
        await Promise.race([
          endDictation(),
          new Promise((resolve) => setTimeout(resolve, 8000)),
        ])
      } catch {}
      if (cancelled || tooShort) {
        hotkeyState = 'idle'
        // Cancelling also clears what was already dictated, so the draft does
        // not keep a half-finished sentence the user explicitly aborted.
        if (cancelled) clearDraft(session)
        overlayHide()
        return
      }
      const text = (lastTranscript || '').trim()
      if (!text) {
        hotkeyState = 'idle'
        overlayError('没有识别到语音，未发送')
        return
      }
      try {
        // A locked composer refuses submission without an error, so check
        // before sending rather than reporting a send that never happened.
        if (session.locked) {
          hotkeyState = 'idle'
          overlayError('输入框已锁定（正在提交或生成中），未发送')
          return
        }
        // Send the draft as it stands: the dictation was appended to it.
        inputActions?.submit?.()
      } catch (error) {
        hotkeyState = 'idle'
        overlayError(error && error.message ? error.message : '发送失败')
        return
      }
      hotkeyState = 'idle'
      overlaySent()
    }

    /**
     * Hotkey picker: click, then press any key to bind it.
     *
     * Capturing through the DOM event is what allows arbitrary keys without a
     * fixed list. The Host writes the code into a file the listener polls, so a
     * new key takes effect within one poll tick and needs no restart.
     */
    function HotkeyPicker({ t }) {
      const [, bump] = useState(0)
      const [capturing, setCapturing] = useState(false)
      useEffect(() => {
        const listener = () => bump((n) => n + 1)
        hotkeyListeners.add(listener)
        void refreshHotkey()
        return () => { hotkeyListeners.delete(listener) }
      }, [])
      // While capturing, the next keydown becomes the binding.
      useEffect(() => {
        if (!capturing) return
        // A modifier held on its own is a valid binding (e.g. right-ctrl), but
        // it may also be the first half of a combo. Wait for either a second
        // key (combo) or the modifier's release (single key).
        let pendingModifier = null
        const heldMods = new Map()
        // Identify modifiers from `key` + `location`, never from `event.code`:
        // some keyboards report an empty code for Shift, which used to fall
        // through to the generic keyCode path and produce nonsense names like
        // "shift+shift" or "shift+F23".
        const modifierInfo = (event) => {
          const right = (event.location || 0) === 2
          switch (event.key) {
            case 'Shift': return { vk: right ? 0xA1 : 0xA0, name: right ? 'right-shift' : 'left-shift' }
            case 'Control': return { vk: right ? 0xA3 : 0xA2, name: right ? 'right-ctrl' : 'left-ctrl' }
            case 'Alt': return { vk: right ? 0xA5 : 0xA4, name: right ? 'right-alt' : 'left-alt' }
            case 'Meta': return { vk: right ? 0x5C : 0x5B, name: right ? 'right-win' : 'left-win' }
            default: return null
          }
        }
        const finish = (vk, name, mods) => {
          void applyHotkey(vk, name, mods)
          setCapturing(false)
          hotkeyCapturing = false
          // Swallow the listener's echo of this same press.
          hotkeyCaptureEndedAt = Date.now()
        }
        const onKeyDown = (event) => {
          event.preventDefault()
          event.stopPropagation()
          // Record what the browser actually reports so a mis-mapped key can be
          // diagnosed from overlay-state.json instead of guessed.
          try {
            void fetch('/dsh-hotkey/overlay', {
              method: 'POST',
              headers: { 'content-type': 'application/json' },
              body: JSON.stringify({
                visible: false,
                state: `CAP code=${event.code} key=${event.key} shift=${event.shiftKey} ctrl=${event.ctrlKey} alt=${event.altKey}`,
                text: '', tone: 'info', lines: [],
              }),
            }).catch(() => {})
          } catch {}
          if (event.key === 'Escape') {
            setCapturing(false)
            hotkeyCapturing = false
            hotkeyCaptureEndedAt = Date.now()
            return
          }
          const mod = modifierInfo(event)
          if (mod) {
            heldMods.set(mod.vk, mod.name)
            pendingModifier = mod
            return
          }
          const binding = vkFromEvent(event)
          // An unsupported key leaves the picker open, which is intended, but
          // the module-level capture flag must not keep suppressing hotkey
          // events: it is only meant to swallow the press that rebinds.
          if (!binding) {
            hotkeyCaptureEndedAt = Date.now()
            // Tell the user rather than silently ignoring the press, which made
            // people bind the wrong key by accident.
            overlayShow('这个键无法识别，请换一个键', 'error')
            window.setTimeout(() => { overlay({ visible: false }) }, 2000)
            return
          }
          // Modifiers physically held become the combo prefix, taken from the
          // tracked set. event.shiftKey is unusable here: it is also true when
          // the Shift key itself is the key being pressed.
          const mods = [...heldMods.keys()].filter((vk) => vk !== binding.vk)
          const parts = [...new Set(mods.map((vk) => heldMods.get(vk).replace(/^(left|right)-/, '')))]
          let name = parts.length ? `${parts.join('+')}+${binding.name}` : binding.name
          // The Copilot key on recent laptops is defined by Windows as
          // Win+Shift+F23; that IS one physical key, so label it plainly.
          if (binding.vk === 0x86 && mods.includes(0x5B) && mods.includes(0xA0)) {
            name = 'copilot'
          }
          pendingModifier = null
          finish(binding.vk, name, mods)
        }
        const onKeyUp = (event) => {
          const mod = modifierInfo(event)
          if (!mod) return
          heldMods.delete(mod.vk)
          if (!pendingModifier || pendingModifier.vk !== mod.vk) return
          // Released without a partner key: bind the modifier alone.
          pendingModifier = null
          finish(mod.vk, mod.name, [])
        }
        // A missed keyup (focus lost) must not leave a modifier stuck.
        const onBlur = () => { heldMods.clear(); pendingModifier = null }
        window.addEventListener('keydown', onKeyDown, true)
        window.addEventListener('keyup', onKeyUp, true)
        window.addEventListener('blur', onBlur)
        return () => {
          window.removeEventListener('keydown', onKeyDown, true)
          window.removeEventListener('keyup', onKeyUp, true)
          window.removeEventListener('blur', onBlur)
          // Unmounting mid-capture must not leave the flag stuck, or every
          // later hotkey press is silently ignored.
          hotkeyCapturing = false
        }
      }, [capturing])
      const label = capturing ? t('hotkeyPress') : `${t('hotkeyLabel')}${hotkeyBinding.name}`
      const onClick = () => {
        const next = !capturing
        setCapturing(next)
        hotkeyCapturing = next
      }
      return h('button', {
        type: 'button',
        onClick,
        title: capturing ? t('hotkeyPressHint') : t('hotkeyHint'),
        'aria-pressed': capturing,
        'data-hotkey-picker': capturing ? 'capturing' : 'idle',
        style: {
          display: 'inline-flex', alignItems: 'center', gap: '6px',
          padding: '2px 10px', borderRadius: '999px', fontSize: '12px', lineHeight: '18px',
          cursor: 'pointer',
          border: capturing
            ? '1px solid var(--dsw-alias-brand-primary, #4c7dff)'
            : '1px solid var(--dsw-alias-border-primary, currentColor)',
          background: capturing ? 'color-mix(in srgb, #4c7dff 16%, transparent)' : 'transparent',
          color: capturing
            ? 'var(--dsw-alias-brand-primary, currentColor)'
            : 'var(--dsw-alias-text-secondary, currentColor)',
        },
      }, h('span', { 'aria-hidden': true }, '⌨'), label)
    }

    function MicButton({ sessionId, inputActions, locked, t, transcribe, hasSpeech, useInput }) {
      const [, bump] = useState(0)
      useEffect(() => {
        const listener = () => bump((n) => n + 1)
        dictationListeners.add(listener)
        return () => { dictationListeners.delete(listener) }
      }, [])
      useEffect(() => () => { void endDictation() }, [sessionId])
      const tr = typeof t === 'function' ? t : (key) => (zh[key] || key)
      const bridge = speechBridge || {}
      const doTranscribe = typeof transcribe === 'function' ? transcribe : bridge.transcribe
      const doHasSpeech = typeof hasSpeech === 'function' ? hasSpeech : bridge.hasSpeech
      // The live draft text feeds the base a cancel restores.
      const draftText = useInput ? useInput((state) => state.draft) : ''
      const draftRef = useRef('')
      draftRef.current = typeof draftText === 'string' ? draftText : ''
      // Keep the latest lock state readable from the hotkey path, which runs
      // outside this render.
      const lockedRef = useRef(locked)
      lockedRef.current = locked
      // Publish this session's composer as the hotkey target, so a background
      // press writes into the session the user was last looking at.
      useEffect(() => {
        // `locked` is read live at release time, so the stored value stays fresh.
        hotkeyTarget = {
          sessionId,
          inputActions,
          t: tr,
          get locked() { return Boolean(lockedRef.current) },
          // Read live, so the snapshot is the draft as it is at that moment.
          get draft() { return draftRef.current },
        }
        return () => { if (hotkeyTarget && hotkeyTarget.sessionId === sessionId) hotkeyTarget = null }
      }, [sessionId, inputActions])
      const dictating = dictationState === 'starting' || dictationState === 'recording' || dictationState === 'stopping'
      const label = dictationState === 'starting' ? tr('dictStarting')
        : dictationState === 'stopping' ? tr('dictStopping')
          : dictationState === 'recording' ? tr('dictStop')
            : dictationState === 'error' ? (dictationError || tr('dictErrorFail')) : tr('dictStart')
      const onClick = (event) => {
        if (event && typeof event.preventDefault === 'function') event.preventDefault()
        if (locked) return
        if (dictation) { void endDictation(); return }
        try { void beginDictation(inputActions, doTranscribe, doHasSpeech, tr) } catch (error) {
          console.warn('[live-dictation] click failed', error)
          setDictation('error', tr('dictErrorFail'))
          window.setTimeout(() => { if (dictationState === 'error') setDictation('idle') }, 3500)
        }
      }
      const icon = dictationState === 'recording'
        ? h('svg', { viewBox: '0 0 24 24', width: 18, height: 18, 'aria-hidden': true },
            h('rect', { x: 6, y: 6, width: 12, height: 12, rx: 2, fill: 'currentColor' }))
        : h('svg', {
            viewBox: '0 0 24 24', width: 18, height: 18, fill: 'none', stroke: 'currentColor',
            strokeWidth: 2, strokeLinecap: 'round', strokeLinejoin: 'round', 'aria-hidden': true,
          },
          h('path', { d: 'M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3z' }),
          h('path', { d: 'M19 10v2a7 7 0 0 1-14 0v-2' }),
          h('line', { x1: 12, y1: 19, x2: 12, y2: 22 }))
      return h('button', {
        type: 'button',
        onClick,
        onMouseDown: (event) => { event.preventDefault() },
        disabled: locked || dictationState === 'stopping',
        'aria-pressed': dictating,
        'aria-label': label,
        title: label,
        'data-live-dictation': dictationState,
        style: {
          display: 'inline-flex', alignItems: 'center', justifyContent: 'center',
          width: 28, height: 28, padding: 0, borderRadius: 8, border: 'none',
          background: 'transparent', cursor: locked || dictationState === 'stopping' ? 'default' : 'pointer',
          opacity: locked ? 0.5 : 1,
          color: dictating ? 'var(--dsw-alias-brand-primary, #4c7dff)' : 'var(--dsw-alias-text-secondary, currentColor)',
        },
      }, icon)
    }
    const NS = 'voice-dictation'
    const zh = {
      dictStart: '实时听写：点击开始，边说边出字', dictStop: '停止听写',
      dictStarting: '正在启动麦克风…',
      dictRecording: '正在听写…', dictStopping: '正在识别最后一句…',
      dictErrorPerm: '麦克风权限被拒绝', dictErrorNoMic: '找不到麦克风设备',
      dictErrorUnavailable: '语音识别服务未就绪，请确认语音输入插件已启用',
      dictErrorFail: '听写失败，请重试', dictUnsupported: '此环境不支持麦克风录音',
      hotkeyLabel: '热键：', hotkeyPress: '请按键…',
      hotkeyHint: '点击后按下任意键，设为语音输入热键',
      hotkeyPressHint: '按下想用的键（Esc 取消）',
    }
    const en = {
      dictStart: 'Live dictation: click to start', dictStop: 'Stop dictation',
      dictStarting: 'Starting microphone…',
      dictRecording: 'Dictating…', dictStopping: 'Transcribing the last phrase…',
      dictErrorPerm: 'Microphone permission denied', dictErrorNoMic: 'No microphone found',
      dictErrorUnavailable: 'Speech service is not ready; check that voice input is enabled',
      dictErrorFail: 'Dictation failed, try again', dictUnsupported: 'This environment cannot record audio',
      hotkeyLabel: 'Hotkey: ', hotkeyPress: 'Press a key…',
      hotkeyHint: 'Click, then press any key to bind it as the dictation hotkey',
      hotkeyPressHint: 'Press the key you want (Esc to cancel)',
    }
    return {
      inject: ['remote', 'slots', 'locale'],
      apply(ctx) {
        ctx.effect(() => ctx.locale.register(NS, { zh, en }))
        const getSpeech = () => ctx.get('remote.speech')
        const transcribe = (request, signal) => {
          const speech = getSpeech()
          if (!speech) throw new Error('speech service unavailable')
          return speech.transcribe(request, signal)
        }
        const hasSpeech = () => Boolean(getSpeech())
        speechBridge = { transcribe, hasSpeech }
        // The hotkey bridge lives in the Host process; these hooks only need the
        // page to relay events into the active composer.
        const targetFor = () => (hotkeyTarget ? { ...hotkeyTarget } : null)
        ctx.effect(() => connectHotkey(targetFor))
        ctx.slots.inject('conversation.composer.dock', () => ctx.slots.register({
          name: 'conversation.composer.dock', id: 'hotkey-picker', order: 41, locale: NS,
        }, HotkeyPicker))
        ctx.slots.inject('conversation.input.activity', () => ctx.slots.register({
          name: 'conversation.input.activity', priority: -1, locale: NS,
          inject: () => ({ transcribe, hasSpeech }),
        }, MicButton))
      },
    }
  },
})
