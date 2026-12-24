// Free, fully offline text-to-speech provider for DeepSeek Harness read-aloud.
// Uses the sherpa-onnx Node addon shipped with DSH and the MeloTTS zh+en int8
// model downloaded to $DSH_HOME/text-to-speech/melo-zh-en.
import { createRequire } from 'node:module'
import { spawn } from 'node:child_process'
import { dirname, join } from 'node:path'
import { homedir } from 'node:os'
import { registerGptSoVits } from './gpt-sovits-provider.js'

/** Default runtime options; a deployment may override them through the patch. */
const DEFAULT_CONFIG = {
  // GPT-SoVITS is off by default: it needs a separate Python service running.
  gptSovits: false,
  gptSovitsUrl: 'http://127.0.0.1:9880',
  // Optional: auto-start the TTS service when DSH launches. Give the Python
  // executable and the tts_server.py path; leave empty to start it manually.
  gptSovitsPython: '',
  gptSovitsServerScript: '',
  gptSovitsVoice: 'shen-xinghui',
  // Optional list of voices exposed by the service; omit to use one default.
  gptSovitsVoices: [],
}

const PROVIDER_ID = 'local-melo-tts'
const SAMPLE_RATE = 44100
const VOICE = 'zh-female'

const SPEED = 1
// Synthesis was measured at ~1.05x real time with two threads, which starves
// playback whenever one sentence is slow. The model is small, so extra threads
// buy headroom: four threads measured ~2.1x on the same machine.
const NUM_THREADS = 4
const MAX_CHARACTERS = 1200
const DATA_ROOT = join(
  process.env.DSH_HOME || join(homedir(), '.dsh'),
  'text-to-speech',
  'melo-zh-en',
)

function resolveSherpa(ctx) {
  const anchors = [import.meta.url]
  // The Host process has no DSH_INSTALL_DIR environment variable: shell-env only
  // injects it into shell tool calls. The launcher-provided profileContext
  // installAnchor points at the dsh package.json inside the installation.
  try {
    const profile = ctx?.get?.('profileContext')
    if (profile?.installAnchor) anchors.push(profile.installAnchor)
  } catch {
    // profileContext is optional outside a profile launch.
  }
  if (process.env.DSH_INSTALL_DIR) {
    anchors.push(join(process.env.DSH_INSTALL_DIR, 'anchor.cjs'))
  }
  // Desktop packaged layout fallback:
  // <exe dir>/resources/app.asar/dsh/node_modules/@deepseek-ai/dsh/package.json
  try {
    anchors.push(join(
      dirname(process.execPath), 'resources', 'app.asar', 'dsh',
      'node_modules', '@deepseek-ai', 'dsh', 'package.json',
    ))
  } catch {
    // process.execPath is always defined in Node; kept defensive.
  }
  const errors = []
  for (const anchor of anchors) {
    try {
      const req = createRequire(anchor)
      const mod = req('sherpa-onnx-node')
      if (mod?.OfflineTts) return mod
      errors.push('no OfflineTts export')
    } catch (error) {
      errors.push(error instanceof Error ? error.message : String(error))
    }
  }
  throw new Error(`sherpa-onnx-node is unavailable: ${errors.join('; ')}`)
}

/** Float32 samples from sherpa-onnx -> interleaved 16-bit little-endian PCM. */
function textToInt16Pcm(samples) {
  const pcm = Buffer.allocUnsafe(samples.length * 2)
  for (let i = 0; i < samples.length; i++) {
    const sample = Math.max(-1, Math.min(1, samples[i]))
    pcm.writeInt16LE(sample < 0 ? sample * 0x8000 : sample * 0x7fff, i * 2)
  }
  return pcm
}

/**
 * Level every batch to a common target so consecutive batches do not jump in
 * loudness. The engine renders each sentence separately, so its natural output
 * level drifts with the sentence; without this the reading sounds like it is
 * getting louder and quieter between sentences.
 * @param samples - one batch of float samples, modified in place.
 * @param targetPeak - peak amplitude every batch is scaled toward.
 * @returns the same array, scaled.
 */
function normalizeBatch(samples, targetPeak) {
  let peak = 0
  for (let i = 0; i < samples.length; i++) {
    const value = samples[i] < 0 ? -samples[i] : samples[i]
    if (value > peak) peak = value
  }
  // Silence or near-silence stays untouched: scaling noise up would be worse.
  if (peak < 0.02) return samples
  // The engine's own level varies by sentence length (a short sentence came out
  // at 0.18 against 0.72 for a long one), so the boost range must be wide
  // enough to cover that. The cap only guards against amplifying silence into
  // audible noise.
  const gain = Math.max(0.4, Math.min(8, targetPeak / peak))
  if (Math.abs(gain - 1) < 0.02) return samples
  for (let i = 0; i < samples.length; i++) samples[i] = samples[i] * gain
  return samples
}

/**
 * Short linear fade at both ends of one batch, so joining two independently
 * synthesized batches does not click.
 * @param samples - one batch of float samples, modified in place.
 * @param sampleRate - batch sample rate.
 * @returns the same array, faded.
 */
function fadeEdges(samples, sampleRate) {
  // 5 ms is long enough to remove the click and short enough to be inaudible.
  const ramp = Math.min(Math.round(sampleRate * 0.005), Math.floor(samples.length / 2))
  if (ramp <= 0) return samples
  for (let i = 0; i < ramp; i++) {
    const gain = i / ramp
    samples[i] *= gain
    samples[samples.length - 1 - i] *= gain
  }
  return samples
}

/** Linear-interpolation resample; used when one provider exposes engines with
 * different native rates (local MeloTTS 44.1 kHz vs GPT-SoVITS 32 kHz). */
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

export function apply(ctx, config = {}) {
  const options = { ...DEFAULT_CONFIG, ...config }
  let tts
  let loading
  const listeners = new Set()

  const availability = {
    // The model ships ready on disk; synthesize() awaits the lazy load.
    snapshot() {
      return { phase: 'ready' }
    },
    subscribe(listener) {
      listeners.add(listener)
      return () => listeners.delete(listener)
    },
  }

  function notify() {
    for (const listener of listeners) listener()
  }

  function load() {
    if (!loading) {
      loading = (async () => {
        const sherpa = resolveSherpa(ctx)
        const ruleFsts = ['phone.fst', 'date.fst', 'number.fst', 'new_heteronym.fst']
          .map((name) => join(DATA_ROOT, name))
          .join(',')
        tts = new sherpa.OfflineTts({
          model: {
            vits: {
              model: join(DATA_ROOT, 'model.int8.onnx'),
              tokens: join(DATA_ROOT, 'tokens.txt'),
              lexicon: join(DATA_ROOT, 'lexicon.txt'),
            },
            numThreads: NUM_THREADS,
            provider: 'cpu',
          },
          // One sentence per batch keeps progress callbacks frequent enough to
          // stream; higher values batch sentences and delay every chunk.
          maxNumSentences: 1,
          ruleFsts,
        })
        return tts
      })().catch((error) => {
        loading = undefined
        ctx.logger.warn(
          `Local TTS model failed to load: ${error instanceof Error ? error.message : String(error)}`,
        )
        notify()
        throw error
      })
    }
    return loading
  }

  /**
   * Synthesize with the local MeloTTS engine and yield s16le PCM at the local
   * sample rate. Shared so the GPT-SoVITS provider can expose this voice too.
   */
  async function* synthesizeLocal(text, signal) {
    const engine = await load()
    const frames = []
    let settled = false
    let failure
    let streamed = false
    let notify = () => {}
    const ping = () => { notify() }
    const pending = engine.generateAsync({
      text,
      sid: 0,
      speed: SPEED,
      enableExternalBuffer: false,
      onProgress: ({ samples }) => {
        if (signal.aborted) return false
        if (samples && samples.length > 0) {
          streamed = true
          frames.push(samples)
        }
        ping()
        return true
      },
    }).then((audio) => {
      if (!streamed && audio && audio.samples && audio.samples.length > 0) {
        frames.push(audio.samples)
      }
    }, (error) => { failure = error }).finally(() => { settled = true; ping() })
    const shaped = new WeakSet()
    const shape = (frame) => {
      if (shaped.has(frame)) return frame
      shaped.add(frame)
      normalizeBatch(frame, 0.72)
      fadeEdges(frame, SAMPLE_RATE)
      return frame
    }
    try {
      for (;;) {
        signal.throwIfAborted()
        while (frames.length > 0) {
          const frame = frames.shift()
          signal.throwIfAborted()
          yield textToInt16Pcm(shape(frame))
        }
        if (settled) break
        await new Promise((resolve) => {
          let settledHere = false
          const done = () => { if (settledHere) return; settledHere = true; notify = () => {}; resolve() }
          notify = done
          setTimeout(done, 50)
        })
      }
      signal.throwIfAborted()
      await pending
      if (failure) throw failure
    } finally {
      notify = () => {}
    }
  }

  const localProvider = { synthesizeLocal, sampleRate: SAMPLE_RATE, voice: VOICE }

  ctx.effect(() => {
    load().catch(() => {})
    const dispose = ctx.textToSpeech.register({
      info: {
        id: PROVIDER_ID,
        name: 'Local MeloTTS (offline)',
        location: 'host-local',
        audio: { encoding: 'pcm-s16le', sampleRate: SAMPLE_RATE },
        maxCharacters: MAX_CHARACTERS,
        voices: [VOICE],
      },
      availability,
      async *synthesize(input, signal) {
        signal.throwIfAborted()
        yield* synthesizeLocal(input.text, signal)
      },
    })
    return async () => {
      await dispose()
    }
  })

  // GPT-SoVITS: a separately hosted, fine-tuned voice. It registers only when
  // configured on, because the service is an external process the user starts.
  if (options.gptSovits === true) {
    // Start the local TTS service on demand, so the user never has to run a
    // Python script by hand. The model takes ~20 s to load, so after spawning
    // we keep polling for a while; and we only ever spawn once per DSH start.
    ctx.effect(() => {
      let disposed = false
      let spawned = false
      let timer = 0
      let polls = 0

      const probe = async () => {
        try {
          const res = await fetch(`${options.gptSovitsUrl}/health`, { signal: AbortSignal.timeout(2000) })
          return res.ok
        } catch { return false }
      }

      const tick = async () => {
        if (disposed) return
        if (await probe()) return               // already running: nothing to do
        if (!spawned) {
          spawned = true
          const py = options.gptSovitsPython
          const server = options.gptSovitsServerScript
          if (!py || !server) return
          try {
            const child = spawn(py, [server], {
              cwd: dirname(server),
              env: {
                ...process.env,
                PYTHONPATH: `${dirname(server)};${join(dirname(server), 'GPT_SoVITS')}`,
                PYTHONIOENCODING: 'utf-8',
                PYTHONUTF8: '1',
              },
              stdio: ['ignore', 'ignore', 'ignore'],
              windowsHide: true,
              detached: true,
            })
            child.unref?.()
          } catch (error) {
            ctx.logger?.warn?.(`tts service auto-start failed: ${error}`)
          }
        }
        // Model loading takes ~20 s; keep polling so the provider can pick it
        // up without waiting for its own slower retry loop.
        if (++polls < 40) timer = setTimeout(() => { void tick() }, 2000)
      }

      // Delay a little so DSH finishes booting before we spend CPU on a model.
      timer = setTimeout(() => { void tick() }, 1500)
      timer.unref?.()
      return () => {
        disposed = true
        clearTimeout(timer)
        // Do not kill the service: it is a detached process that may be shared.
      }
    })

    ctx.effect(() => {
      let dispose
      try {
        dispose = registerGptSoVits(ctx, {
          url: options.gptSovitsUrl,
          voice: options.gptSovitsVoice,
          voices: options.gptSovitsVoices,
          local: localProvider,
        })
      } catch (error) {
        ctx.logger?.warn?.(`gpt-sovits provider failed to mount: ${error}`)
        return
      }
      return () => { if (dispose) void dispose() }
    })
  }
}

export const inject = ['textToSpeech']
