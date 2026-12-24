// TTS provider backed by the local GPT-SoVITS HTTP service.
//
// The heavy model runs in a separate Python process (tts_server.py), so this
// side only forwards text and streams the returned PCM. Keeping it out of
// process means the model does not bloat the Host and can be restarted alone.
const SERVICE_URL = 'http://127.0.0.1:9880'
const PROVIDER_ID = 'gpt-sovits-local'
const SAMPLE_RATE = 32000
const VOICE = 'shen-xinghui'
// Qwen3-TTS runs at RTF ~1.6, so a 120-character segment would take ~48 s to
// produce before any sound plays. 40 characters cap the wait for the first
// segment at roughly 15 s while keeping sentences intact.
const MAX_CHARACTERS = 40

/** Linear-interpolation resample; keeps the one advertised sample rate honest
 * when the local engine (44.1 kHz) is routed through this 32 kHz provider. */
function resampleFloats(samples, fromRate, toRate) {
  if (fromRate === toRate) return samples
  const outCount = Math.floor(samples.length * toRate / fromRate)
  const out = new Float32Array(outCount)
  const ratio = fromRate / toRate
  for (let i = 0; i < outCount; i++) {
    const pos = i * ratio
    const i0 = Math.floor(pos)
    const frac = pos - i0
    const a = samples[i0] ?? 0
    const b = i0 + 1 < samples.length ? samples[i0 + 1] : a
    out[i] = a + (b - a) * frac
  }
  return out
}

/** Strip the 44-byte RIFF header; the Host expects raw s16le. */
function toPcm(buffer) {
  if (buffer.length < 44) return new Uint8Array(0)
  // Walk the chunks instead of assuming a fixed 44-byte header, because the data
  // chunk offset depends on whether extra chunks were written.
  let offset = 12
  while (offset + 8 <= buffer.length) {
    const id = String.fromCharCode(buffer[offset], buffer[offset + 1], buffer[offset + 2], buffer[offset + 3])
    const size = buffer.readUInt32LE(offset + 4)
    if (id === 'data') {
      return new Uint8Array(buffer.subarray(offset + 8, Math.min(offset + 8 + size, buffer.length)))
    }
    offset += 8 + size + (size % 2)
  }
  return new Uint8Array(buffer.subarray(44))
}

/**
 * Register the GPT-SoVITS provider.
 * @param ctx - Host context providing textToSpeech.
 * @param options - service address overrides.
 * @returns disposer.
 */
export function registerGptSoVits(ctx, options = {}) {
  const base = typeof options.url === 'string' ? options.url : SERVICE_URL
  const voice = typeof options.voice === 'string' ? options.voice : VOICE
  // A deployment may expose several fine-tuned voices; the service decides which
  // ones exist. `voice` stays the default when the list is not configured.
  const voices = Array.isArray(options.voices) && options.voices.length > 0
    ? options.voices
    : [voice]
  // The offline local engine is exposed through this provider too, so the hover
  // panel (which only lists the selected provider's voices) keeps a fallback
  // voice that works without the Python service.
  const local = options.local ?? null

  /** The service may start after DSH; report readiness by probing it. */
  let ready = false
  let lastProbe = 0
  /**
   * Debug trace. The host plugin has no visible console here, so append to a
   * file that can be tailed when the user reports silence.
   */
  function trace(line) {
    try {
      const fs = require('node:fs')
      fs.appendFileSync(
        'C:\\Users\\Admin\\Downloads\\dsh\\voice-clone\\output\\tts-provider.log',
        `${new Date().toISOString()} ${line}\n`,
      )
    } catch {}
  }
  /**
   * Check the service, optionally bypassing the rate limit.
   *
   * The rate limit must return the *last known* state, never `false`: reporting
   * "down" just because a probe ran <5 s ago made synthesis silently skip right
   * after the service was restarted, so the user waited and heard nothing at
   * all. Synthesis also forces a fresh probe so a stale `ready=false` can never
   * suppress a request the user explicitly triggered.
   */
  async function probe(force = false) {
    if (ready && !force) return true
    const now = Date.now()
    if (!force && now - lastProbe < 2000) return ready
    lastProbe = now
    try {
      const res = await fetch(`${base}/health`, { signal: AbortSignal.timeout(4000) })
      ready = res.ok
      trace(`probe force=${force} -> ${res.status}`)
    } catch {
      ready = false
      trace(`probe force=${force} -> ERROR`)
    }
    return ready
  }

  const availability = {
    snapshot() {
      // Refresh in the background so a stale "unavailable" heals on its own
      // instead of blocking the next read until the 10 s timer fires.
      if (!ready) void probe()
      // Always advertise ready: the read-aloud planner refuses to synthesize
      // for an "unavailable" provider, and a stale flag then produces total
      // silence with no error. A real outage instead surfaces as an explicit
      // synthesis error from `synthesize` below.
      trace(`snapshot ready=${ready}`)
      return { phase: 'ready' }
    },
    subscribe() {
      // Readiness is polled lazily on the next synthesize; no push channel.
      const timer = setInterval(() => { void probe() }, 5000)
      timer.unref?.()
      return () => clearInterval(timer)
    },
  }

  const dispose = ctx.textToSpeech.register({
    info: {
      id: PROVIDER_ID,
      name: '本地克隆音色（GPT-SoVITS + Qwen3-TTS）',
      location: 'host-local',
      audio: { encoding: 'pcm-s16le', sampleRate: SAMPLE_RATE },
      maxCharacters: MAX_CHARACTERS,
      voices: local ? [...voices, local.voice] : voices,
    },
    availability,
    async *synthesize(input, signal) {
      signal.throwIfAborted()
      trace(`synthesize text=${JSON.stringify((input.text || '').slice(0, 20))} voice=${input.voice}`)
      // The player passes the chosen voice as input.voice; fall back to the
      // configured default when it is absent.
      const chosen = typeof input.voice === 'string' && input.voice.length > 0
        ? input.voice
        : voice
      // The local offline voice runs in-process and is the fallback when the
      // Python service is down, so it must not depend on probe().
      if (local && chosen === local.voice) {
        for await (const chunk of local.synthesizeLocal(input.text, signal)) {
          // Local engine is 44.1 kHz while this provider advertises 32 kHz;
          // resample so the player, which is told one rate, decodes correctly.
          const samples = new Int16Array(chunk.buffer, chunk.byteOffset, chunk.byteLength / 2)
          const floats = new Float32Array(samples.length)
          for (let i = 0; i < samples.length; i++) floats[i] = samples[i] / 32768
          const out = resampleFloats(floats, local.sampleRate, SAMPLE_RATE)
          const pcm = new Uint8Array(out.length * 2)
          for (let i = 0; i < out.length; i++) {
            const v = Math.max(-1, Math.min(1, out[i]))
            new DataView(pcm.buffer).setInt16(i * 2, v < 0 ? v * 0x8000 : v * 0x7fff, true)
          }
          const CHUNK = SAMPLE_RATE * 2 * 0.2
          for (let offset = 0; offset < pcm.length; offset += CHUNK) {
            signal.throwIfAborted()
            yield pcm.subarray(offset, Math.min(offset + CHUNK, pcm.length))
          }
        }
        return
      }
    if (!(await probe(true))) {
        throw new Error('GPT-SoVITS 服务未就绪（127.0.0.1:9880）')
      }
      const res = await fetch(`${base}/synthesize`, {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify({ text: input.text, speed: 1.0, voice: chosen }),
        signal,
      }).catch((error) => {
        // The service died mid-flight; make the next status check re-probe
        // instead of trusting a stale "ready".
        ready = false
        throw error
      })
      if (!res.ok) {
        const detail = await res.text().catch(() => '')
        throw new Error(`GPT-SoVITS 合成失败: HTTP ${res.status} ${detail.slice(0, 200)}`)
      }
      const wav = Buffer.from(await res.arrayBuffer())
      const pcm = toPcm(wav)
      // Yield in chunks so the player can start before the whole clip arrives.
      const CHUNK = SAMPLE_RATE * 2 * 0.2 // 200 ms of s16 mono
      for (let offset = 0; offset < pcm.length; offset += CHUNK) {
        signal.throwIfAborted()
        yield pcm.subarray(offset, Math.min(offset + CHUNK, pcm.length))
      }
    },
  })

  // Probe once at startup so the voice appears in the list without waiting for a
  // first read.
  void probe()

  return dispose
}

export { PROVIDER_ID as GPT_SOVITS_PROVIDER_ID, SERVICE_URL as GPT_SOVITS_URL }
