# 自动朗读插件 — 实现细节

> 面向要改代码或排查问题的人。普通安装使用看 [README](../README.md)。

---

## 1. 整体数据流

```
用户发消息
   ↓
助手流式回复
   ↓
[Watcher] 侦测流式结束 → armed = true，记下 turn
   ↓
[Trigger] 该 turn 定稿 → 拿到 messageId
   ↓
[playReply] 调 readAloud.plan({sessionId, messageId})
   ↓
拿到 segments[]（文本已按规则切好、带字符区间）
   ↓
逐段：readAloud.synthesize({start, end, voice}) → PCM 帧
   ↓
[player] WebAudio 排队播放
   ↓
[ReadingMarker] 给正在读的回复画蓝框
```

三段式（Watcher / Trigger / playReply）分开是有原因的：**Watcher 只关心"流式结束"这个时机**，**Trigger 只关心"是不是最新定稿的那条"**，避免历史消息重渲染时误触发。

---

## 2. 为什么不能直接点官方喇叭按钮

看起来最省事的做法是：回复定稿后 `document.querySelector('button[aria-label*="朗读"]').click()`。

**不行**，两个原因：

### 2.1 程序化点击没有 user activation

浏览器的自动播放策略要求 `AudioContext` 在**用户手势**中创建或 resume。程序化 `click()` 不携带这个标记，于是：

```js
const ctx = new AudioContext()
ctx.state  // → 'suspended'，永远不会变 running
```

表现：**按钮动画走了、高亮闪了，但一点声音都没有**。这个坑很难定位，因为控制台没有任何报错。

**解法**：自己创建 AudioContext 并显式 resume（即使 suspended 也尝试），自己解码 PCM 自己播。代价是要处理排队、缓冲、停止。

### 2.2 按钮的渲染条件很苛刻

官方按钮只在「Host 报告 synthesis ready」**且**「Peer 被允许」时才渲染。任意一条不满足，`querySelector` 返回 `null`，你连点都点不到。

**解法**：绕过 UI，直接调 `ctx.get('remote.readAloud')`。

---

## 3. 必须理解的 5 个 DSH 机制

### 3.1 `ctx.get()` 而不是 `ctx.remote.xxx`

```js
// ✅ 正确
const getSpeech = () => ctx.get('remote.speech')

// ❌ 运行时抛错
ctx.remote.speech.transcribe(...)
```

`ctx.remote.<ns>` 要求当前插件 fiber **显式 inject** 该命名空间。`remote.speech` / `remote.readAloud` 是内置 bundle 挂载的，我们不是拥有者。

> **踩过的坑**：一开始写 `ctx.remote.speech.transcribe(...)`，点按钮直接抛错，而 `void beginDictation(...)` 把 Promise 拒绝吞掉了——表现是「按了完全没反应、也没提示」，查了很久。**务必给点击处理加 try/catch 并把错误显示到界面上。**

### 3.2 单占位 slot 靠 priority 抢占

输入框左侧的麦克风按钮位于 `conversation.input.activity`，类型是 **single（单占位）**，官方优先级 `0`。

- 同 id 同优先级会直接抛错
- 用**更低的优先级**抢占：`priority: -1`

```js
ctx.slots.inject('conversation.input.activity', () => ctx.slots.register({
  name: 'conversation.input.activity',
  priority: -1,
  locale: NS,
  inject: () => ({ transcribe, hasSpeech }),
}, MicButton))
```

> **取舍**：替换后，官方的语音输入设置弹窗、服务商选择界面不再出现。

### 3.3 `inputActions` 写入与替换

session 作用域的 slot 组件能直接拿到 `inputActions`：

```js
const span = inputActions.captureInsertion()   // { start, end, draftRev }
inputActions.insertText('文字', span)          // false = 版本变了或编辑器锁了
```

**「替换临时文字」而不是「越加越长」**：把 `span.start` 设为 `光标位置 - 已插入长度`：

```js
const span = {
  start: caret.start - liveLen,
  end: caret.end,
  draftRev: caret.draftRev,
}
```

- `liveLen === 0` → 纯插入（新一句追加）
- 插入成功后**必须重新 `captureInsertion()`**，因为 `draftRev` 变了，旧 span 失效

### 3.4 `webServer` 可能还没就绪

`webServer` 由**独立 fiber** 提供。插件激活时 `ctx.get('webServer')` 很可能拿到 `undefined`。

**读一次就放弃 = 路由永远不注册 = 事件无人接收**。必须重试：

```js
const webServer = ctx.get?.('webServer')
if (webServer === undefined) {
  let attempts = 0
  const retry = () => {
    const found = ctx.get?.('webServer')
    if (found !== undefined) { registerRoutes(found); return }
    if (++attempts >= 200) return          // 最多等 20 秒
    const t = setTimeout(retry, 100); t.unref?.()
  }
  const t = setTimeout(retry, 100); t.unref?.()
} else {
  registerRoutes(webServer)
}
```

### 3.5 `EventSource` 不会因 HTTP 错误自动重连

插件重载的瞬间路由被注销，浏览器重连撞上 **404**。按 HTML 规范，`EventSource` 收到非 200 响应会 **fail the connection（永久失败，不再重连）**。

原代码那句 `// browser will retry` 是错的。必须自己管：

```js
let stopped = false
let retryTimer = 0

function schedule() {
  if (stopped || retryTimer) return
  retryTimer = window.setTimeout(() => { retryTimer = 0; open() }, 1500)
}

function open() {
  if (stopped) return
  try { source?.close() } catch {}
  try {
    source = new EventSource('/dsh-hotkey/events')
  } catch { schedule(); return }
  source.onerror = () => {
    // 关键：先 close，否则失败的 EventSource 会永久闲置
    try { source?.close() } catch {}
    schedule()
  }
  source.onmessage = (m) => onEvent(m)
}
```

这样重载插件后**页面不用刷新**（改 `client.js` 仍需刷新）。

---

## 4. 分段参数为什么不能中途变

`readAloud.plan()` 和每次 `synthesize()` 会用**同一套规则重新切分文本**并校验区间。

- 规则太碎（如 `segmentSeconds: 5`）→ 区间容易失配
- 失配后如果重新 plan → **已读过的内容会再读一遍**

**所以**：分段参数必须整场朗读保持不变。若中途变化导致 `readAloud/stale-plan`，应**停止并提示**，**不要重新 plan**。

推荐值：

```yaml
segmentSeconds: 20
dispatchBelowSeconds: 10
```

**不要低于 `10 / 4`。**

---

## 5. 性能调优（实测）

在 32 核 Ryzen 9 9955HX 上，本地 MeloTTS：

| 配置 | 吞吐（音频秒/实际秒） |
|---|---|
| 2 线程 + 整段返回 | **1.05x**（几乎跟不上，必然卡顿） |
| 4 线程 + `onProgress` 流式 | **2.2x** |

按收益排序：

1. **`onProgress` 流式**（最重要）：1.05x → 2.2x，且首字节不用等整段
2. **`numThreads: 2 → 4`**：模型很小，多线程收益明显
3. **分段参数 `20 / 10`**：比默认 `30 / 15` 更早请求下一段
4. **客户端预取 `LEAD_SECONDS = 6`**：维持约 6 秒已合成缓冲

   设太大（12）会和 Host 的 dispatch 余量打架；设太小（2）会断供

---

## 6. 外部 TTS 服务契约

插件要接的 HTTP 服务只需实现两个端点：

### `GET /health`

```json
{
  "ok": true,
  "voices": ["shen-qwen", "shen-gpt"],
  "defaultVoice": "shen-qwen",
  "sampleRate": 32000,
  "loadedVoice": "shen-qwen",
  "engines": { "shen-qwen": "qwen", "shen-gpt": "gpt" }
}
```

`sampleRate` 很关键：**provider 只声明一个采样率**，所以服务端必须把所有引擎的输出统一重采样到同一个值（推荐 32000）。

### `POST /synthesize`

请求：

```json
{ "text": "要合成的文字", "speed": 1.0, "voice": "shen-qwen" }
```

响应：**WAV 字节**（带 44 字节 RIFF 头），`Content-Type: audio/wav`。

插件端会：
1. 剥掉 WAV 头，取原始 s16le PCM
2. 按 `sampleRate` 交给 WebAudio 播放

### 为什么统一采样率

DSH 的 provider 接口只接受一个 `audio.sampleRate`。不同引擎原生采样率不同（Qwen 24k、GPT-SoVITS 32k、MeloTTS 44.1k），**必须在服务端归一**，否则音调会错。

用 `soxr` 重采样质量最好：

```python
import soxr
wav = soxr.resample(wav, int(sr), 32000)
```

---

## 7. 自动拉起服务

配置了 `gptSovitsPython` + `gptSovitsServerScript` 后：

```js
ctx.effect(() => {
  let disposed = false
  let spawned = false
  let polls = 0

  const probe = async () => {
    try {
      const res = await fetch(`${url}/health`, { signal: AbortSignal.timeout(2000) })
      return res.ok
    } catch { return false }
  }

  const tick = async () => {
    if (disposed) return
    if (await probe()) return          // 已在跑：什么都不做
    if (!spawned) {
      spawned = true
      const child = spawn(python, [script], {
        cwd: dirname(script),
        env: {
          ...process.env,
          PYTHONPATH: `${dirname(script)};${join(dirname(script), 'GPT_SoVITS')}`,
          PYTHONIOENCODING: 'utf-8',
          PYTHONUTF8: '1',
        },
        stdio: ['ignore', 'ignore', 'ignore'],
        windowsHide: true,
        detached: true,
      })
      child.unref?.()
    }
    // 模型加载约 20 秒，持续轮询
    if (++polls < 40) timer = setTimeout(() => { void tick() }, 2000)
  }

  timer = setTimeout(() => { void tick() }, 1500)
  return () => { disposed = true; clearTimeout(timer) }
})
```

**要点**：

- 先探 `/health`，已跑就不 spawn（避免重复进程）
- 只 spawn 一次（`spawned` 标志）
- `detached: true` + `unref()`：DSH 退出后服务继续存在
- **不杀服务**：可能被别的程序共用

### ⚠️ 不要用 PowerShell `Start-Process` 启动

最初的做法是 spawn 一个 `.ps1`，脚本里 `Start-Process -FilePath python ...`。

**在隐藏/非交互会话下会立即退出，Python 根本没起来，而且退出码是 0**——完全看不出错误。

**结论**：插件**直接 spawn Python**，不要再套一层 PowerShell。环境变量在 Node 的 `env` 里传。

---

## 8. 调试方法

### 看服务是否在跑

```powershell
Invoke-WebRequest -Uri 'http://127.0.0.1:9880/health' -UseBasicParsing | Select-Object -Expand Content
```

### 手动测一次合成

```powershell
$body = '{"text":"测试","voice":"shen-qwen"}'
Invoke-WebRequest -Uri 'http://127.0.0.1:9880/synthesize' -Method POST `
  -Body ([System.Text.Encoding]::UTF8.GetBytes($body)) `
  -ContentType 'application/json' -OutFile "$env:TEMP\test.wav"
```

### 页面端

F12 → Console，正常应看到：

```
[auto-read] SSE connected
[auto-read] plan ok: 3 segments
```

### 服务没起来时

插件的 `availability.snapshot()` **永远返回 `ready`**。

这是故意的：`read-aloud` 的 planner 对「unavailable」的 provider 会**直接跳过合成、不给任何错误**，表现为彻底静默。宁可让它尝试并抛出明确的错误，也不要静默失败。

---

## 9. 文件职责

| 文件 | 职责 |
|---|---|
| `index.js` | Host 入口：注册 MeloTTS provider、挂载外部 TTS、自动拉起服务 |
| `client.js` | 页面端：Watcher / Trigger / playReply / 音色面板 / 开关 |
| `gpt-sovits-provider.js` | 外部 HTTP TTS 的 provider（探活、转发、剥 WAV 头） |

---

## 10. 已知坑速查

| 坑 | 表现 | 原因 |
|---|---|---|
| 点了没声音 | 按钮动画有了，没声 | 程序化点击无 user activation，AudioContext 卡 suspended |
| 完全无反应 | 点了什么都不发生 | `ctx.remote.xxx` 抛错被 Promise 吞掉 |
| 一次读两遍 | 同一句重复 | 分段参数中途变导致 re-plan |
| 首句特别慢 | 等很久才出声 | 要等整段合成完；调小 `segmentSeconds` 或开流式 |
| 面板只有一项 | 音色列表只有 1 个 | provider 的 `info.voices` 只有 1 个 |
| 方块显示两遍 | `⏹ ⏹ 朗读中` | 图标区和文案区都写了 `⏹` |
| 重载插件后失效 | 必须刷新页面 | EventSource 404 后永久失败 |
