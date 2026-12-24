# DSH 自动朗读模块复现文档

> **本文档完全自包含**：不依赖任何其他文档或已有代码。按步骤执行即可从零复现。
> 目标环境：DeepSeek Harness `0.3.0-rc.1`（Windows Desktop 打包版）。
> 读者：能够读写 DSH 插件与 JavaScript 的 AI 或开发者。

---

## 0. 成品是什么

助手每次回复完，**自动用中文语音朗读这条回复**。全程离线（本地 MeloTTS 模型），不联网、不花钱。

界面表现：
- 输入框下方**只有一个**控制条，状态随场景变化：
  - 空闲可用：`🔊 自动朗读：开`（点击 → 关闭）
  - 空闲禁用：`🔊 自动朗读：关`（点击 → 开启）
- 正在朗读：`⏹ 朗读中 2/5`（点击 → **立即停止**）；⚠️ 注意只保留 **一个** 停止符号，图标与文案不要重复写（见 §5.1）
- 被朗读的那条回复外面出现**一圈蓝色边框**（无背景色），并自动滚动到视野中央。
- 打开旧会话、上下滚动历史，**不会**误读历史消息。
- 音量经逐句归一化，句间无「咔」声，不重复念。

---

## 1. 环境与依赖

### 1.1 必需组件

| 组件 | 作用 | 是否需要自己写 |
|---|---|---|
| DSH Desktop `0.3.0-rc.1` | 运行环境 | 否 |
| 随 DSH 分发的 `sherpa-onnx-node` 原生模块 | 本地 TTS 推理后端 | 否，DSH 自带 |
| `@deepseek-ai/dsh-text-to-speech` | TTS provider 注册表 | 否，DSH 自带 |
| `@deepseek-ai/dsh-read-aloud` | 文本切段 + 朗读 Remote | 否，DSH 自带 |
| `@deepseek-ai/dsh-client-ui-read-aloud` | 官方朗读按钮 UI（保留它，别禁用） | 否，DSH 自带 |
| 你自己的 plugin bundle | 本地 TTS provider + 自动朗读逻辑 | **是，本文档教你写** |

> 关键认知：文本切分（跳过代码块/表格/公式）、分段、文本读取这些复杂逻辑**由 `dsh-read-aloud` 提供**，我们只做两件事：
> ① 实现一个 TTS provider（文字 → 音频）；
> ② 在回复结束时调用它并自己播放。

### 1.2 下载并放置 TTS 模型

MeloTTS 中英双语模型（int8，约 54 MB 解压后）：

```bash
# 下载（约 167 MB 压缩包）
curl -L -o vits-melo-tts-zh_en.tar.bz2 \
  https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/vits-melo-tts-zh_en.tar.bz2

# 解压
tar -xjf vits-melo-tts-zh_en.tar.bz2
```

解压后得到 `vits-melo-tts-zh_en/`，把其中文件放到：

```
<DSH_HOME>/text-to-speech/melo-zh-en/
```

`<DSH_HOME>` 默认是 `~/.dsh`（Windows: `C:\Users\<用户名>\.dsh`）。

最终该目录下应恰好有这 7 个文件：

| 文件 | 大小（参考） |
|---|---|
| `model.int8.onnx` | ~53.5 MB |
| `lexicon.txt` | ~6.8 MB |
| `tokens.txt` | ~655 B |
| `phone.fst` | ~88 KB |
| `date.fst` | ~59 KB |
| `number.fst` | ~64 KB |
| `new_heteronym.fst` | ~22 KB |

> 下载源也可换成 `https://hf-mirror.com` 上的对应仓库；GitHub 渠道已验证可用（HTTP 200）。
> Windows 下可用 PowerShell：`Invoke-WebRequest -Uri <url> -OutFile <file>`；`.tar.bz2` 可用 `tar -xjf`（Win10+ 自带）。

---

## 2. 需要理解的五个 DSH 机制

这五点是最容易出错的地方，务必先读。

### 2.1 解析 `sherpa-onnx-node`：Desktop 的 Host 进程没有 `DSH_INSTALL_DIR`

Desktop 打包版的 Host 进程**不设置** `DSH_INSTALL_DIR` 环境变量（它只注入给 shell 工具子进程）。所以解析这个原生模块必须准备多个锚点，并优先用启动器提供的安装锚点：

```js
function resolveSherpa(ctx) {
  const anchors = [import.meta.url]
  // ① 启动器提供的安装锚点（最可靠）
  try {
    const profile = ctx?.get?.('profileContext')
    if (profile?.installAnchor) anchors.push(profile.installAnchor)
  } catch {}
  // ② 环境变量（源码启动 / 普通 Node 场景存在）
  if (process.env.DSH_INSTALL_DIR) {
    anchors.push(join(process.env.DSH_INSTALL_DIR, 'anchor.cjs'))
  }
  // ③ 打包布局兜底
  try {
    anchors.push(join(dirname(process.execPath), 'resources', 'app.asar', 'dsh',
      'node_modules', '@deepseek-ai', 'dsh', 'package.json'))
  } catch {}

  const errors = []
  for (const anchor of anchors) {
    try {
      const mod = createRequire(anchor)('sherpa-onnx-node')
      if (mod?.OfflineTts) return mod
      errors.push('no OfflineTts export')
    } catch (e) {
      errors.push(e instanceof Error ? e.message : String(e))
    }
  }
  throw new Error(`sherpa-onnx-node is unavailable: ${errors.join('; ')}`)
}
```

> **实际踩过的坑**：最初只用 `import.meta.url` + 环境变量，两者在 Host 里都拿不到，模型加载失败，前端只显示官方的通用提示「朗读中断」，看不出原因。加上 `profileContext.installAnchor` 后一次解决。

### 2.2 访问 Remote 命名空间：用 `ctx.get()`

Cordis 的 `ctx.remote.<ns>` **要求当前插件显式 `inject` 该命名空间**。朗读命名空间 `remote.readAloud` 由内置 UI 挂载，我们不是拥有者，必须用：

```js
const readAloud = ctx.get('remote.readAloud')   // 不需要 inject
```

返回 `undefined` 表示该能力未挂载（未启用内置朗读 bundle），应提示而非静默失败。

### 2.3 两个 Remote 的返回形状不同

| 方法 | 类型 | 调用结果 |
|---|---|---|
| `readAloud.plan(target, signal)` | 普通 Remote | `{ ok: true, value: ReadingPlan }` 或 `{ ok: false, error }` |
| `readAloud.synthesize(req, signal)` | stream Remote | **直接是 `AsyncIterable<AudioFrame>`**，元素为 `{ pcm }`（base64） |

stream 方法**没有** `.ok` 包装，直接 `for await` 即可：

```js
for await (const frame of readAloud.synthesize(req, signal)) {
  player.enqueue(base64ToBytes(frame.pcm), plan.sampleRate)
}
```

### 2.4 不要点官方喇叭按钮，自己播放

官方 `ReadAloudAction` 只在两个条件同时满足时才渲染按钮：
- `readAloudStatus.state === 'ready'`
- 当前 Peer 拥有 `readAloud/synthesize` 权限

条件不满足时页面上**根本没有可点的按钮**。而且即使存在，`element.click()` **不构成浏览器用户激活**，官方播放器里 `new AudioContext()` 会停在 `suspended` 状态，出现「操作栏动画在走、却一点声音都没有」。

所以：**自己调用同一个 Remote，自建 `AudioContext` 播放，并在播放前显式 `resume()`**。

### 2.5 单占位 slot 与优先级

虽然本方案不替换官方按钮，但会用到这些 slot：

| slot | 类型 | 用途 |
|---|---|---|
| `conversation.input.overlay` | list | 挂一个不渲染 UI 的 Watcher（侦测流式） |
| `conversation.chat.assistant-actions` | list | 每条**已定稿**回复的操作行，用于定位与高亮 |
| `conversation.composer.dock` | list | 输入框下方常驻行，放那个唯一控件 |

list 类 slot 用 `id` 区分，**同 id 同优先级会抛错**，换新 id 即并列添加。

---

## 3. Host 端实现：本地 TTS provider

### 3.1 引擎配置

```js
import { createRequire } from 'node:module'
import { dirname, join } from 'node:path'
import { homedir } from 'node:os'

const PROVIDER_ID = 'local-melo-tts'
const VOICE = 'zh-female'
const SAMPLE_RATE = 44100
const SPEED = 1
const MAX_CHARACTERS = 1200
// 2 线程实测只有 1.05 倍实时（几乎跟不上播放），4 线程约 2.1 倍
const NUM_THREADS = 4
const DATA_ROOT = join(process.env.DSH_HOME || join(homedir(), '.dsh'), 'text-to-speech', 'melo-zh-en')

const tts = new sherpa.OfflineTts({
  model: {
    vits: {
      model: join(DATA_ROOT, 'model.int8.onnx'),
      tokens: join(DATA_ROOT, 'tokens.txt'),
      lexicon: join(DATA_ROOT, 'lexicon.txt'),
    },
    numThreads: NUM_THREADS,
    provider: 'cpu',
  },
  maxNumSentences: 1,     // 关键：1 句一批，进度回调才够频繁
  ruleFsts: ['phone.fst', 'date.fst', 'number.fst', 'new_heteronym.fst']
    .map(n => join(DATA_ROOT, n)).join(','),
})
```

`ruleFsts` 负责数字、日期、多音字的读法，缺了会读错。

### 3.2 注册到 DSH

```js
export const inject = ['textToSpeech']

export function apply(ctx) {
  let tts, loading
  const listeners = new Set()

  const availability = {
    snapshot() { return { phase: 'ready' } },   // 模型随包就绪，synthesize 内部再 await 加载
    subscribe(listener) { listeners.add(listener); return () => listeners.delete(listener) },
  }

  function load() {
    if (!loading) {
      loading = (async () => { tts = new sherpa.OfflineTts(/* 上面的配置 */); return tts })()
        .catch((error) => { loading = undefined; throw error })
    }
    return loading
  }

  ctx.effect(() => {
    load().catch(() => {})                     // 后台懒加载，不阻塞插件激活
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
      async *synthesize(input, signal) { /* 见 3.3 */ },
    })
    return async () => { await dispose() }
  })
}
```

### 3.3 流式合成（性能与正确性的核心）

`sherpa-onnx` 的 `generateAsync` 支持 **`onProgress` 回调**，能边合成边吐样本。**必须用它**，否则：
- 首字节要等整段合成完（用户感知为「点了半天没声音」）；
- 吞吐只有 1.05 倍实时，播放必然断续。

```js
async *synthesize(input, signal) {
  signal.throwIfAborted()
  const engine = await load()

  const frames = []
  let settled = false
  let failure
  let streamed = false          // ← 必须是独立标志位！见下方「必读坑」
  let notify = () => {}
  const ping = () => { notify() }

  const pending = engine.generateAsync({
    text: input.text,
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
  }).then(
    (audio) => {
      // 引擎若不回调 onProgress，则整段一次给出；只在从未流式时追加，避免翻倍
      if (!streamed && audio && audio.samples && audio.samples.length > 0) {
        frames.push(audio.samples)
      }
    },
    (error) => { failure = error },
  ).finally(() => { settled = true; ping() })

  const shaped = new WeakSet()
  const shape = (frame) => {
    if (shaped.has(frame)) return frame
    shaped.add(frame)
    normalizeBatch(frame, 0.72)     // 响度归一化，见 3.4
    fadeEdges(frame, SAMPLE_RATE)   // 句间去咔声，见 3.4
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
      // 等待新块 / 结束 / 中止；绝不忙等
      await new Promise((resolve) => {
        let done = false
        const wake = () => { if (!done) { done = true; notify = () => {}; resolve() } }
        notify = wake
        setTimeout(wake, 50)
      })
    }
    signal.throwIfAborted()
    await pending
    if (failure) throw failure
  } finally {
    notify = () => {}
  }
}
```

> **必读坑（会导致每句念两遍）**：第一版把「是否流式输出过」判断写成
> `if (frames.reduce((n, f) => n + f.length, 0) === 0) frames.push(audio.samples)`。
> 但这个判断在**消费端已经把 frames 取空之后**才执行，条件恒为真，于是整段音频被追加第二次，听起来就是「每句话念完一遍又念一遍」。
> **修法：用独立的 `streamed` 变量记录，永远不要看队列剩余长度来判断历史行为。**

Float32 → 16-bit PCM：

```js
function textToInt16Pcm(samples) {
  const pcm = Buffer.allocUnsafe(samples.length * 2)
  for (let i = 0; i < samples.length; i++) {
    const s = Math.max(-1, Math.min(1, samples[i]))
    pcm.writeInt16LE(s < 0 ? s * 0x8000 : s * 0x7fff, i * 2)
  }
  return pcm
}
```

### 3.4 响度归一化 + 句间去咔声

引擎对**每句话独立合成**，各句自然音量差异很大（实测长句峰值 0.72，短句仅 0.18，差 4 倍），直接连起来就是「忽高忽低」。

```js
function normalizeBatch(samples, targetPeak) {
  let peak = 0
  for (let i = 0; i < samples.length; i++) {
    const v = samples[i] < 0 ? -samples[i] : samples[i]
    if (v > peak) peak = v
  }
  if (peak < 0.02) return samples       // 静音不动，否则把噪声放大
  // 增益区间必须够宽：短句要 ~4 倍才能拉到 0.72
  const gain = Math.max(0.4, Math.min(8, targetPeak / peak))
  if (Math.abs(gain - 1) < 0.02) return samples
  for (let i = 0; i < samples.length; i++) samples[i] *= gain
  return samples
}

function fadeEdges(samples, sampleRate) {
  // 5ms 足够消除爆音，又不会被听出来
  const ramp = Math.min(Math.round(sampleRate * 0.005), Math.floor(samples.length / 2))
  if (ramp <= 0) return samples
  for (let i = 0; i < ramp; i++) {
    const g = i / ramp
    samples[i] *= g
    samples[samples.length - 1 - i] *= g
  }
  return samples
}
```

实测效果：批峰值 `[0.37, 0.42, 0.54, 0.54]` / `[0.18, 0.18]` → 统一到 `[0.72, 0.72, 0.72, 0.72]` / `[0.60, 0.60]`。

### 3.5 bundle 的 Host 入口

`index.js` 就是上面 `apply()` 的完整实现，`inject: ['textToSpeech']`。

---

## 4. Client 端实现：自动触发与播放

### 4.1 判断「正在流式生成」

```js
const streaming = Boolean(snapshot?.legacy?.partial)
```

`legacy.partial` 是 `PartialAssistant | null`，非空即正在输出。

> 不要写成 `partial !== null`：字段可能是 `undefined`，那样会被误判为正在流式。

### 4.2 拿到「最新定稿回复的 messageId」

这是避免误读历史的关键。`turn-tail` 节点的 `data.closing.finalNode.messageId` 正是 `readAloud.plan()` 需要的 id：

```js
function latestTurnOf(snapshot) {
  const order = snapshot?.timeline?.turnOrder
  return order && order.length > 0 ? order[order.length - 1] : undefined
}

function closingMessageOf(snapshot, turn) {
  if (!snapshot?.nodes || !Array.isArray(snapshot.order)) return undefined
  for (let i = snapshot.order.length - 1; i >= 0; i--) {
    const node = snapshot.nodes.get(snapshot.order[i])
    if (!node || node.kind !== 'turn-tail') continue
    const data = node.data
    if (!data || (turn !== undefined && data.turn !== turn)) continue
    const id = data.closing?.finalNode?.messageId
    if (id !== undefined) return id
  }
  return undefined
}
```

### 4.3 Watcher：侦测流式并「待命」

```js
let armed = false          // 是否已看到流式，等待定稿
let armedSession

function Watcher({ sessionId, useChat }) {
  const state = useChat((snapshot) => {
    const streaming = Boolean(snapshot?.legacy?.partial)
    const turn = latestTurnOf(snapshot)
    return streaming ? `stream:${turn}` : `idle:${turn}`
  })

  useEffect(() => {
    if (sessionId !== armedSession) {
      armedSession = sessionId
      armed = false
      stopAutoReading()
    }
    if (!enabled) { armed = false; return }
    if (typeof state !== 'string' || !state.startsWith('stream:')) return
    armed = true                 // 看到流式 → 待命
    stopAutoReading()            // 新回复开始 → 停掉上一段，避免重叠
  }, [sessionId, state])

  return null
}

ctx.slots.inject('conversation.input.overlay', () => ctx.slots.register({
  name: 'conversation.input.overlay', id: 'auto-read-watcher', order: 4,
}, Watcher))
```

### 4.4 Trigger：只在「最新定稿回复」上触发

```js
function Trigger({ sessionId, messageId, useChat }) {
  const latestClosing = useChat((s) => closingMessageOf(s, latestTurnOf(s)))

  useEffect(() => {
    if (!enabled || sessionId !== armedSession || !armed) return
    // 只有最新定稿回复可以消费待命信号。
    // 否则滚动长对话导致历史消息行重新挂载时，旧消息会抢走信号 → 朗读历史。
    if (latestClosing !== undefined && String(latestClosing) !== String(messageId)) return

    armed = false
    const readAloud = ctx.get('remote.readAloud')
    if (!readAloud) { setStatus('朗读服务不可用'); return }
    void playReply({ messageId, sessionId, readAloud })
  }, [sessionId, messageId, latestClosing])

  return h(ReadingMarker, { messageId })     // 只负责高亮，不渲染任何可见控件
}

ctx.slots.inject('conversation.chat.assistant-actions', () => ctx.slots.register({
  name: 'conversation.chat.assistant-actions', id: 'auto-read-trigger', order: 30,
}, Trigger))
```

> **坑**：`armed` 是模块级变量。若不做 `latestClosing` 比对，滚动列表时历史消息重新挂载会消费它，**朗读一条历史回复**。

### 4.5 播放（自行驱动，不点按钮）

```js
let autoReading = null
let autoAudio = null

async function playReply({ messageId, sessionId, readAloud }) {
  if (!enabled || !readAloud) return
  stopAutoReading()

  const abort = new AbortController()
  const run = { abort }
  autoReading = run
  publishView({ messageId, phase: 'preparing', index: 0, total: 0 })

  try {
    // plan：普通 Remote，返回 { ok, value } 或 { ok, error }
    const planResult = await readAloud.plan({ sessionId, messageId }, abort.signal)
    if (autoReading !== run) return
    if (!planResult || !planResult.ok) {
      fail(planResult?.error?.message)
      return
    }
    const plan = planResult.value
    if (!plan.segments || plan.segments.length === 0) { fail('这条回复没有可读文字'); return }

    const context = new window.AudioContext()
    // 程序化播放没有用户手势，浏览器可能给 suspended，必须显式 resume
    if (context.state === 'suspended') { try { await context.resume() } catch {} }
    if (autoReading !== run) { try { context.close() } catch {}; return }

    // 时钟不前进 = 输出从未启动，用于避免下面的循环空转
    let advanced = context.state === 'running'
    const startedAt = context.currentTime
    const player = createPlayer(context, () => context.currentTime > startedAt && (advanced = true))
    run.player = player                 // 让 stop 能切断已入队音频
    autoAudio = player

    const LEAD_SECONDS = 6              // 预取余量，见第 6 节
    const total = plan.segments.length

    for (const [index, segment] of plan.segments.entries()) {
      if (autoReading !== run) return

      // 控制预取深度：队列够长就等，避免一次性把所有文本都合成完
      let waited = 0
      while (player.bufferedSeconds() > LEAD_SECONDS) {
        if (autoReading !== run) return
        await sleep(120); waited += 120
        if (!advanced && waited > 4000) throw new Error('audio output did not start')
      }
      if (autoReading !== run) return

      publishView({ messageId, phase: 'speaking', index: index + 1, total })

      // synthesize：stream Remote，直接 for await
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
        // 分段不匹配（stale-plan）意味着计划失效。此时应停止而非重排，
        // 重新 plan 会把已读的内容再读一遍。
        if (autoReading !== run) return
        fail(error?.message)
        autoReading = null; autoAudio = null
        player.close()
        publishView(null)
        return
      }
    }

    // 等队列放完再释放设备
    let drained = 0
    while (player.bufferedSeconds() > 0.05) {
      if (autoReading !== run) return
      await sleep(120); drained += 120
      if (!advanced && drained > 4000) break     // 时钟不前进则不再死等
    }

    autoReading = null; autoAudio = null
    player.close()
    publishView(null)
  } catch (error) {
    if (autoReading !== run) return
    autoReading = null; autoAudio = null
    publishView(null)
    fail(error?.message ?? String(error))
  }
}
```

播放器（PCM16LE 无缝拼接）：

```js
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

function createPlayer(context, markAdvanced) {
  const sources = new Set()
  let end = 0
  let closed = false
  return {
    enqueue(pcm, sampleRate) {
      if (closed) return
      const f = int16ToFloat(pcm)
      if (f.length === 0) return
      markAdvanced()
      const buffer = context.createBuffer(1, f.length, sampleRate)
      buffer.copyToChannel(f, 0)
      const source = context.createBufferSource()
      source.buffer = buffer
      source.connect(context.destination)
      // 第一块留 50ms 提前量，避免开头被切
      const start = Math.max(end, context.currentTime + 0.05)
      source.start(start)
      end = start + buffer.duration
      sources.add(source)
      source.addEventListener('ended', () => sources.delete(source), { once: true })
    },
    bufferedSeconds() { return Math.max(0, end - context.currentTime) },
    close() {
      if (closed) return              // 幂等：显式停止与自身清理都会调用
      closed = true
      for (const s of sources) { try { s.stop() } catch {} }
      sources.clear()
      try { void context.close() } catch {}
    },
  }
}
```

### 4.6 停止：必须切断已入队的音频

```js
function stopAutoReading() {
  const run = autoReading
  autoReading = null
  if (run) {
    try { run.abort.abort() } catch {}
    // 关键：只 abort 请求不够。已经交给 WebAudio 的 buffer 仍会播完，
    // 与下一次朗读重叠，听起来就像同一段念了两遍。
    try { if (run.player) run.player.close() } catch {}
  }
  autoAudio = null
  publishView(null)     // 必须清空视图，否则按钮会卡在「停止」状态
  setStatus('')
}
```

---

## 5. UI 实现

### 5.1 单控件（一个按钮承担三种状态）

用户明确要求「只要一个控件」。把开关与停止合并：

```js
function AutoReadToggle({ t }) {
  const [autoOn, setAutoOn] = useState(enabled)
  const [reading, setReading] = useState(view !== null)
  useEffect(() => {
    const listener = () => setReading(view !== null)
    viewListeners.add(listener)
    setReading(view !== null)
    return () => viewListeners.delete(listener)
  }, [])

  const toggle = () => {
    enabled = !enabled
    if (!enabled) armed = false
    try { window.localStorage.setItem('dsh-auto-read-aloud-enabled', enabled ? '1' : '0') } catch {}
    setAutoOn(enabled)
  }

  const label = view === null
    ? (autoOn ? '自动朗读：开' : '自动朗读：关')
    : view.phase === 'preparing' ? '停止朗读'
      // 不要在这里再写 ⏹：下面的图标已经渲染了它，
      // 两处都写会显示成「⏹ ⏹ 朗读中 2/5」两个方块。
      : `朗读中 ${view.index}/${view.total}`

  const onClick = () => {
    // 朗读中 → 停止；空闲 → 切换开关
    if (view !== null) { stopAutoReading(); return }
    toggle()
  }

  return h('button', {
    type: 'button', onClick,
    title: reading ? '停止当前朗读' : autoOn ? '点击关闭自动朗读' : '点击开启自动朗读',
    style: {
      display: 'inline-flex', alignItems: 'center', gap: '6px',
      padding: '2px 10px', borderRadius: '999px', fontSize: '12px', lineHeight: '18px',
      cursor: 'pointer',
      border: reading ? '1px solid var(--dsw-alias-brand-primary, #4c7dff)'
                      : '1px solid var(--dsw-alias-border-primary, currentColor)',
      background: reading ? 'color-mix(in srgb, #4c7dff 16%, transparent)' : 'transparent',
      color: reading || autoOn ? 'var(--dsw-alias-brand-primary, currentColor)'
                               : 'var(--dsw-alias-text-secondary, currentColor)',
    },
  }, h('span', { 'aria-hidden': true }, reading ? '⏹' : '🔊'), label)
}

ctx.slots.inject('conversation.composer.dock', () => ctx.slots.register({
  name: 'conversation.composer.dock', id: 'auto-read-toggle', order: 40,
}, AutoReadToggle))
```

持久化：启动时读回

```js
try {
  const saved = window.localStorage.getItem('dsh-auto-read-aloud-enabled')
  if (saved === '0') enabled = false
  else if (saved === '1') enabled = true
} catch {}
```

### 5.2 回复边框高亮（只有框，没有底色）

用户明确要求「不要蓝色背景，只要框，且不要压到字」。用 `outline` + `outlineOffset` **向外扩**，不影响布局、不遮文字：

```js
function ReadingMarker({ messageId }) {
  const [view, setView] = useState(currentView)
  const anchorRef = useRef(null)

  const mine = view !== null && view.messageId === messageId

  useEffect(() => {
    const anchor = anchorRef.current
    if (!mine || !anchor) return
    const target = findReplyElement(anchor) || anchor.closest('[data-chat-turn]')
    if (!target) return

    target.style.outline = '2px solid color-mix(in srgb, #4c7dff 85%, transparent)'
    target.style.outlineOffset = '10px'      // 外扩 10px，给文字留白
    target.style.borderRadius = '14px'
    target.style.transition = 'outline-color 160ms ease'
    try { target.scrollIntoView({ block: 'center', behavior: 'smooth' }) } catch {}

    return () => {
      target.style.outline = ''
      target.style.outlineOffset = ''
      target.style.borderRadius = ''
      target.style.transition = ''
    }
  }, [mine])

  return h('span', { ref: anchorRef, style: { display: 'none' } })   // 不渲染可见元素
}
```

定位回复元素（DOM 结构：同一 Turn 的多行是兄弟节点，带 `data-chat-turn`、`data-chat-flow-kind`）：

```js
function findReplyElement(anchor) {
  const seat = anchor.closest('[data-chat-turn]')
  if (!seat) return null
  const turn = seat.getAttribute('data-chat-turn')

  // 行可能被分组容器包裹，逐层向上找能容纳整轮（多于 1 行）的祖先
  let container = seat.parentElement
  let seats = []
  for (let depth = 0; depth < 4 && container; depth++) {
    seats = [...container.querySelectorAll(`[data-chat-turn="${turn}"]`)]
    if (seats.length > 1) break
    container = container.parentElement
  }
  if (seats.length === 0) return null

  // 从后往前取正文行，跳过页脚/过程/触发器，并排除「包含锚点自身」的那一行
  for (let i = seats.length - 1; i >= 0; i--) {
    const kind = seats[i].getAttribute('data-chat-flow-kind') || ''
    if (kind === 'turn-tail' || kind === 'turn-process' || kind === 'turn-trigger') continue
    if (seats[i].contains(anchor)) continue
    return seats[i]
  }
  return null
}
```

> **坑**：不要用 `data-chat-node`（不存在）或单层 `parentElement`。正确属性是 `data-chat-turn` / `data-chat-flow-kind` / `data-chat-node-key`。用错会只框住操作行一小块，夜间模式还几乎看不见。

### 5.3 不要做多余的 UI

- **不要**在回复操作行里再加「朗读中」标签（重复且碍眼）。
- **不要**在输入框上方加横幅（会占住输入框）。
- 进度就写在那唯一按钮的文字里。

---

### 5.4 音色选择：悬停面板

多音色模型下需要让用户选音色。DSH 官方把音色选择器放在**插件详情页**（`plugins.bundle.config` slot，key 为 `@deepseek-ai/dsh-read-aloud-bundle`），使用起来要跳好几层。

更方便的做法：在自动朗读按钮上做**悬停面板**。

#### 5.4.1 交互设计

```
        ┌─────────────────┐
        │ 选择音色         │
        │ ● zh-female     │  ← 当前音色：实心圆 + 高亮边框
        │ ○ shen-xinghui  │
        │ ○ ...           │
        └─────────────────┘
               ↑
        [🔊 自动朗读：开]      ← 鼠标悬停这里
```

- 鼠标移入按钮 → 面板从上方浮出
- 鼠标移出 → **延迟 220ms** 后关闭（让指针能移到面板上）
- 点击音色 → 立即通过 Host 保存并生效

#### 5.4.2 状态与数据来源

音色列表**不由页面自己维护**，而是从 Host 读：

| 用途 | Remote 方法 | 返回 |
|---|---|---|
| 读可用音色 | `readAloud.follow(signal)` | 流式 `ReadAloudStatus`，取首帧 |
| 保存选择 | `readAloud.configure({ voice })` | `RemoteResult<void>` |

`ReadAloudStatus` 的形状：

```ts
{
  state: 'ready' | 'sign-in-required' | 'unavailable',
  synthesis?: {
    voices: readonly string[]   // 可用音色 id
    voice: string               // 当前选中的
    sampleRate: number
  }
}
```

> **关键点**：页面不要自己缓存音色列表当权威。`follow()` 是长连接流，只取首帧然后 abort，避免长期占用。真正的"当前音色"始终以 Host 为准。

#### 5.4.3 实现

```js
// 模块级：Host 报告的最近一次状态
let voiceStatus = null
const voiceListeners = new Set()

function notifyVoices() {
  for (const listener of voiceListeners) { try { listener() } catch {} }
}

/** 读一次音色列表：follow() 是长流，取首帧后立刻断开。 */
async function refreshVoices() {
  const readAloud = autoReadBridge && autoReadBridge.get()
  if (!readAloud || typeof readAloud.follow !== 'function') return
  const controller = new AbortController()
  try {
    for await (const status of readAloud.follow(controller.signal)) {
      if (status) {
        voiceStatus = status
        notifyVoices()
      }
      break                      // 只要首帧
    }
  } catch {}
  finally { try { controller.abort() } catch {} }
}

/** 保存音色：交给 Host 持久化，成功后镜像到本地状态。 */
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

function VoicePanel({ t }) {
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
      bottom: '100%',                 // 贴着按钮上方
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
```

把悬停逻辑挂在按钮的**外层容器**上（不是按钮本身，否则面板会跟着按钮一起消失）：

```js
function AutoReadToggle({ t }) {
  // ……原有的 autoOn / reading / toggle 逻辑……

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
    }, 220)                            // 给指针留出移动到面板的时间
  }
  useEffect(() => () => {
    if (closeTimer.current) window.clearTimeout(closeTimer.current)
  }, [])

  return h('div', {
    style: { position: 'relative', display: 'inline-flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' },
    onMouseEnter: openPanel,
    onMouseLeave: scheduleClose,
  },
    panelOpen ? h(VoicePanel, { t }) : null,
    h('button', {
      type: 'button',
      onClick,
      onFocus: openPanel,              // 键盘用户也能打开
      // ……原有样式……
    }, h('span', { 'aria-hidden': true }, reading ? '⏹' : '🔊'), label))
}
```

文案：

```js
voicePanelTitle: '选择音色',
voicePanelEmpty: '当前朗读服务未报告可用音色',
```

#### 5.4.4 为什么用绝对定位

面板用 `position: absolute; bottom: 100%` 浮在按钮**上方**：

- 不参与文档流，**不会撑开输入框**（这点很关键，你把输入框看得比什么都重）
- `bottom: 100%` 让面板底边贴着容器顶边，向上生长
- 面板在容器内部，所以 `onMouseLeave` 不会被误触发

#### 5.4.5 音色列表为什么可能为空

`voices.length === 0` 时面板显示提示而不是空白。常见原因：

| 原因 | 排查 |
|---|---|
| TTS provider 只报了一个音色 | 属正常，列表里就一项 |
| `readAloudStatus.state !== 'ready'` | provider 未注册或模型加载失败 |
| `follow()` 首帧还没到 | 面板首次打开时的正常延迟，重开一次即可 |

#### 5.4.6 换成多音色模型

本地 MeloTTS 的 `numSpeakers` 是 **1**，所以列表只有一项。想真正多音色，需要换支持多说话人的模型：

| 模型 | 音色数 | 采样率 | 克隆 |
|---|---|---|---|
| MeloTTS（默认） | 1 | 44.1 kHz | ❌ |
| vits-icefall-zh-aishell3 | 174 | 8 kHz | ❌ |
| vits-zh-hf-fanchen-C | 187 | 16 kHz | ❌ |
| ZipVoice（distill） | — | 24 kHz | ✅ 零样本克隆 |

换模型后**面板会自动出现多个选项，无需改代码**——因为列表本来就是从 provider 的 `info.voices` 读的。

> 换模型的具体做法：把 `info.voices` 改成一个数组（例如 `['sid-0', 'sid-5', 'sid-34']`），并在 `synthesize()` 里把 voice id 解析成 `sid` 传给引擎。

---

## 6. 性能调优（实测数据）

本地 MeloTTS 的合成速度是瓶颈。在 32 核 Ryzen 9 9955HX 上实测：

| 配置 | 吞吐（音频秒/实际秒） |
|---|---|
| 2 线程 + 整段返回 | **1.05x**（几乎跟不上，必然卡顿） |
| 4 线程 + `onProgress` 流式 | **2.2x** |

按收益排序的四项优化：

1. **`onProgress` 流式**（最重要）：1.05x → 2.2x，且首字节不必等整段。
2. **`numThreads: 2 → 4`**：增加余量（模型很小，多线程收益明显）。
3. **`segmentSeconds` / `dispatchBelowSeconds`**：内置默认 `30 / 15` 对 2x 引擎太激进，改 `20 / 10`，每段文本更短、更早请求下一段。
   **不要低于 `10 / 4`**：`plan` 与每次 `synthesize` 会用同一规则**重新切分**并校验区间，规则太碎时易失配，引发重复朗读。
4. **客户端预取 `LEAD_SECONDS = 6`**：维持约 6 秒已合成缓冲。设太大（如 12）会与 Host 的 dispatch 余量打架；设太小（2）会断供。

> 分段参数必须**整场朗读保持不变**。若中途变化导致 `readAloud/stale-plan`，应**停止并提示**，**不要重新 plan**——那会把已读内容再读一遍。

---

## 7. bundle 文件结构与安装

### 7.1 目录

```
your-read-aloud-bundle/
├── package.json
├── cordis.patch.yml
├── index.js          # Host 端：本地 TTS provider
└── client.js         # Client 端：自动触发 + 播放 + UI
```

### 7.2 package.json

```json
{
  "name": "@your/local-read-aloud",
  "version": "1.0.0",
  "private": true,
  "type": "module",
  "engines": { "dsh": "^0.3.0-rc.1" },
  "exports": {
    ".": "./index.js",
    "./client": "./client.js"
  },
  "files": ["index.js", "client.js", "cordis.patch.yml"],
  "dsh": {
    "bundle": { "patch": "./cordis.patch.yml" },
    "client": {
      "platform": "web",
      "immediately": true,
      "inject": [
        "@deepseek-ai/dsh-client-ui-conversation",
        "@deepseek-ai/dsh-client-ui-chat"
      ]
    }
  }
}
```

### 7.3 cordis.patch.yml

```yaml
- insert:
    - id: text-to-speech
      name: '@deepseek-ai/dsh-text-to-speech'
      config:
        defaultProvider: local-melo-tts
    # 本地合成约 2x 实时，默认 30/15 太激进。20/10 每段更短、更早请求下一段。
    # 不要低于 10/4：分段规则太碎时 plan 与 synthesize 的重切容易失配。
    - id: read-aloud
      name: '@deepseek-ai/dsh-read-aloud'
      config:
        segmentSeconds: 20
        dispatchBelowSeconds: 10
    - id: ui-read-aloud
      name: '@deepseek-ai/dsh-client-ui-read-aloud'
    - id: local-tts
      name: '@your/local-read-aloud'
```

### 7.4 client.js 外壳

```js
window.__ModuleLoader__.load({
  id: '@your/local-read-aloud',        // 必须与 package.json 的 name 一致
  factory(require) {
    const React = require('react')
    const h = React.createElement
    const { useEffect, useRef, useState } = React

    // 本文档第 4、5 节的全部实现写在这里

    return {
      inject: ['slots', 'locale'],     // 不 inject remote.readAloud
      apply(ctx) { /* 注册三个 slot */ },
    }
  },
})
```

### 7.5 安装与生效

1. 把目录放到任意位置，通过 profile 的 `package.json`（`file:` 链接）或 `plugin_manager`（`action: install_bundle`）安装。
2. 用 `plugin_manager`（`action: set_plugin`，`enabled: true`）启用，返回 `application: applied` 即生效。
3. **客户端代码改动后必须刷新页面**（`Ctrl+R`）或重启 DSH。
4. 修改 `cordis.patch.yml` 后需重新启用插件（或重启 DSH）才会重读配置。

---

## 8. 验收清单

逐条做，全部通过才算复现成功：

1. **Host 能力**：模拟 Host 环境（无 `DSH_INSTALL_DIR`）跑一次 `synthesize`，应得到非零 PCM 字节。
2. **流式生效**：首字节时间应远小于总合成时间（不是等整段）。
3. **不重复**：输出每字符时长约 **0.17 秒**（正常中文）。若约 **0.34 秒**说明音频翻倍了。
4. **音量一致**：逐批峰值应接近同一目标值（如都 ≈0.72），不再一句大一句小。
5. **不误读历史**：打开旧会话、上下滚动 → 朗读调用次数应为 0。
6. **只读最新**：新回复定稿 → 只触发 1 次 `plan`。
7. **停止干净**：朗读中点击按钮 → 立刻静音，按钮恢复「自动朗读：开」。
8. **单控件**：界面上与朗读相关的可见控件**只有 1 个**。
9. **高亮正确**：朗读时被读回复外有一圈蓝框，不压文字、无背景色。
10. **只有一个停止符号**：朗读中按钮显示 `⏹ 朗读中 2/5`，**不能**出现 `⏹ ⏹`（图标与文案重复写会这样）。
11. **悬停面板**：鼠标移到朗读按钮上 → 上方浮出音色面板；移开 220ms 后消失。
12. **面板不撑开输入框**：面板出现/消失时，输入框位置不发生任何位移（绝对定位）。
13. **音色可选**：面板里点击某个音色 → 立即生效，`GET` 或下一次 `follow()` 应反映新选择。

---

## 9. 已知限制（如实说明）

- 只有中文女声一个音色（`zh-female`），无语速、暂停、进度拖拽。
- **音色面板的列表只反映 provider 报的 `info.voices`**：本地 MeloTTS 的 `numSpeakers` 是 1，所以面板里只有一项。换多说话人模型后才会出现多个选项。
- **方块不要写两遍**：图标区和文案区都写 `⏹` 会显示成 `⏹ ⏹ 朗读中 2/5`。只保留图标那一处即可。
- 首句仍需等该段合成完成（约 1–3 秒），本地引擎无法零延迟。
- 文本切分（跳过代码块、表格、公式等）完全交给 `dsh-read-aloud`。**不要自己实现 Markdown 转语音**，规则不一致会导致高亮与语音对不上。
- 自行播放与官方喇叭按钮相互独立：两者同时触发会叠音，属预期外行为，建议只用其一。
- 若浏览器强制阻止自动播放（极少见于桌面端），会提示「audio output did not start」，此时需用户先与页面交互一次。

---

## 10. 外部 TTS 服务自动启动（2026-12-17 增补）

> 本章针对"用外部 Python 服务提供音色"的部署（GPT-SoVITS / Qwen3-TTS）。
> 本地 MeloTTS 在进程内合成，不需要这一节。

**问题**：外部 TTS 服务（`tts_server.py`）要手动启动；DSH 不会自动拉起它。
每次打开 DSH 都得先开一个终端跑脚本，否则自动朗读提示"服务未就绪"。

**解决**：让插件在 Host 端启动时探测服务，没在跑就自动 spawn 一个 Python 进程。

### 10.1 插件侧实现（`index.js`）

配置项（`cordis.patch.yml`）：

```yaml
- id: local-tts
  config:
    gptSovits: true
    gptSovitsUrl: http://127.0.0.1:9880
    gptSovitsPython: C:/.../miniconda3/envs/gptsovits/python.exe
    gptSovitsServerScript: C:/.../GPT-SoVITS/tts_server.py
```

`index.js` 里在注册 provider 之前加一个 effect：

```js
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
    if (await probe()) return            // 已在运行：什么都不做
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
    // 模型加载约 20 秒，持续轮询让 provider 能尽快拿到就绪状态
    if (++polls < 40) timer = setTimeout(() => { void tick() }, 2000)
  }

  // 延迟 1.5 秒，等 DSH 启动完成再花 CPU 加载模型
  timer = setTimeout(() => { void tick() }, 1500)
  timer.unref?.()
  return () => { disposed = true; clearTimeout(timer) }
})
```

要点：

- **先探 `/health`**：服务已在跑就不 spawn（避免重复进程）。
- **只 spawn 一次**（`spawned` 标志），之后每 2 秒轮询直到就绪（最多 40 次）。
- **不杀服务**：`detached: true` + `child.unref()`，DSH 退出后服务可继续存在。
- 环境变量必须带上 `PYTHONPATH`（GPT-SoVITS 需要）和 UTF-8 编码。

### 10.2 坑：不要用 PowerShell `Start-Process` 启动

最初的做法是让插件 spawn 一个 `.ps1`，脚本里用 `Start-Process` 拉起 Python。
**在隐藏/非交互会话下 `Start-Process` 会立即退出，Python 根本没起来**，
而且脚本退出码是 0，看不出任何错误。

**结论**：插件**直接 spawn Python**，不要再经过一层 PowerShell。
需要设的环境变量（`PYTHONPATH` 等）在 Node 的 `spawn` 的 `env` 里传即可。

### 10.3 验证

```powershell
# 停掉服务
Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
  Where-Object { $_.CommandLine -match 'tts_server' } |
  ForEach-Object { Stop-Process -Id $_.ProcessId -Force }

# 重载插件（禁→启），等约 30 秒
# 应出现 1 个 python 进程，且 health 返回 ok
Invoke-WebRequest -Uri 'http://127.0.0.1:9880/health' -UseBasicParsing | Select-Object -Expand Content
```

**验收**：

- 服务已停 → 重载插件 → **自动启动 1 个进程**，约 20 秒后就绪
- 服务在跑 → 重载插件 → **不重复启动**，仍 1 个
- 模型加载期间 `/health` 返回连接失败是正常的，等它起来即可

> 注意：多次重载插件（每次 effect 都跑）时，如果前一次 spawn 的进程还在加载，
> 可能短暂出现 2 个 python 进程；等第一个就绪后多余的会因端口占用退出，
> 或手动清理一次即可。

