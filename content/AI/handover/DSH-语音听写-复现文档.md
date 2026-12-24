# DSH 语音听写（语音转文字）复现文档

> **本文档完全自包含**：按步骤执行即可从零复现。它把「实时听写 → 全局热键 → 踩过的坑」完整串在一起。
> 目标环境：DeepSeek Harness `0.3.0-rc.1`（Windows Desktop 打包版）。
> 读者：能够读写 DSH 插件与 JavaScript/PowerShell 的 AI 或开发者。
> 热键与浮窗的通用部分已抽成独立文档《DSH 全局热键系统（可复用组件）》，本文只讲听写本身。

---

## 0. 成品是什么

同一套听写核心（SenseVoice 离线识别 + 输入框写入），提供两个入口：

| 入口 | 怎么用 | 文字去向 |
|---|---|---|
| **麦克风按钮** | 点一下开始录音，再点一下停止 | 只进输入框草稿，**不自动发送** |
| **全局热键** | 按住热键说话，松开自动发送；**DSH 在后台、最小化、被其他窗口遮住时同样有效** | 定稿后**自动发送** |

两者共同的行为：

- 说话中约每 **1.2 秒**刷新一次该句的临时文字（用「这句到目前为止的完整识别结果」**替换**，不是追加碎片）；
- 停顿约 **0.9 秒**判定该句结束，用整句音频做一次**最终识别**并定稿，光标移到末尾；
- 未说完的单句最长 **20 秒**，超时强制定稿并开始下一句；

全局热键额外的行为：

- **按住热键** → 开始录音，屏幕角落出现置顶浮窗，实时显示识别文字；
- **浮窗显示多行滚动历史**：定稿的句子留在上面，当前句在底部刷新，满了自动上滚；
- **松开** → 停止录音，等最终识别完成，追加到输入框草稿并**自动发送**；
- **按住不足 0.4 秒** → 视为误触，不录音也不发送；
- **按住时按 Esc** → 取消：浮窗提示"已取消"，**输入框恢复成按下热键前的内容**，松手不发送；
- **识别失败 / 输入框锁定** → 浮窗显示原因，**不发送**；
- **热键可在界面里更换**：输入框下方有一个「⌨ 热键：right-ctrl」按钮，点一下再按任意键（或组合键）即改绑，**立即生效、无需重启、重启 DSH 后仍然保留**。

全部离线，不联网、不产生费用。识别复用 DSH 内置的 SenseVoice。

---

## 1. 环境与依赖

### 1.1 必需组件

| 组件 | 作用 | 是否需要自己写 |
|---|---|---|
| DSH Desktop `0.3.0-rc.1` | 运行环境 | 否 |
| `@deepseek-ai/dsh-experimental-voice-input-bundle` | 提供识别服务 `remote.speech` 与本地 SenseVoice provider | 否，DSH 自带，**必须保持启用** |
| 随 DSH 分发的 `sherpa-onnx` 原生模块 | SenseVoice 推理后端 | 否，DSH 自带 |
| Windows PowerShell 5.1 | 全局热键的按键监听与浮窗进程（系统自带） | 否 |
| 你自己写的 plugin bundle | 采集麦克风 / 监听按键 / 浮窗 / 调识别 / 写输入框 | **是，本文档教你写** |

> 关键认知：我们**不实现识别算法**，只实现「触发 → 采集 → 分段 → 调 DSH 已有的识别服务 → 把文字写进输入框」。识别由内置 bundle 提供。

### 1.2 确认内置 bundle 已启用

用 `plugin_manager` 工具查（`action: list_plugins`），确认列表中存在并启用了 `dsh-experimental-voice-input-bundle`。

若未启用，它提供的 `remote.speech` 就不存在，本功能会提示「语音识别服务未就绪」。

### 1.3 模型：无需手动下载

SenseVoice 模型由内置 bundle **自动下载并校验**，位置：

```
<DSH_HOME>/speech-to-text/sensevoice/models/sensevoice-onnx/model.int8.onnx   (~228 MB)
<DSH_HOME>/speech-to-text/sensevoice/models/sensevoice-onnx/tokens.txt
<DSH_HOME>/speech-to-text/sensevoice/models/silero/silero_vad.onnx
```

`<DSH_HOME>` 默认是 `~/.dsh`（Windows: `C:\Users\<用户名>\.dsh`）。

首次使用会触发下载，也可由内置语音输入界面手动触发。模型文件必须与内置 `runtime/assets.json` 记录的 SHA-256 完全一致；不一致时 provider 会拒绝服务。

### 1.4 profile 配置

在 `<DSH_HOME>/profiles/desktop/cordis.patch.yml` 中追加（若无则创建）：

```yaml
- id: speech-to-text
  name: "@deepseek-ai/dsh-experimental-speech-to-text"
  config:
    autoOrder: [deepseek-asr, sensevoice-local]
    defaultProvider: sensevoice-local
```

这确保默认走本地识别，不依赖 DeepSeek 账号。

### 1.5 为什么必须用 PowerShell 做按键监听

这是本方案的核心难点，先讲清楚：

| 方案 | 能否满足 |
|---|---|
| 页面 `keydown` 事件 | ❌ DSH 失焦后页面收不到任何按键 |
| Electron `globalShortcut` | ❌ Host 进程 `require('electron')` 不可用 |
| Win32 `RegisterHotKey` | ❌ 只回调"按下"，拿不到"松开" |
| **`GetAsyncKeyState` 轮询** | ✅ 系统级查询，能读到"当前是否按住" |

所以：**起一个常驻 PowerShell 进程，每 20ms 查一次 `GetAsyncKeyState`，检测按下/松开的边沿**，把事件用 JSON 行写到 stdout，由 Host 转发给页面。

VK 键码（务必区分左右）：

| 键 | 值 | 说明 |
|---|---|---|
| `VK_RCONTROL` | `0xA3` | 右 Ctrl（默认热键） |
| `VK_LCONTROL` | `0xA2` | 左 Ctrl（**不可用**，会干扰正常快捷键） |
| `VK_RMENU` | `0xA5` | 右 Alt（备选；注意是 AltGr，部分输入法下冲突） |
| `VK_ESCAPE` | `0x1B` | Esc（取消） |
| `VK_F9` / `VK_F10` | `0x78` / `0x79` | 备选 |

### 1.6 整体架构

```
┌─ PowerShell 监听进程 ────────────┐
│ GetAsyncKeyState 每 20ms 轮询     │
│ 检测 右Ctrl 按下/松开、Esc        │──stdout JSON行──┐
└─────────────────────────────────┘                  │
                                                     ▼
                                          ┌─ Host 插件 ─────────┐
┌─ PowerShell 浮窗进程 ────────────┐        │ spawn 两个子进程     │
│ WinForms 无边框置顶窗口          │◀─文件──│ 解析事件             │
│ 监视状态文件，渲染多行文字        │  写入  │ webServer 路由:      │
└─────────────────────────────────┘        │  /dsh-hotkey/events │
                                           │  /dsh-hotkey/overlay│
                                           └──────────┬──────────┘
                                                      │ SSE
                                                      ▼
                                          ┌─ 页面 client 插件 ──┐
                                          │ EventSource 订阅     │
                                          │ 驱动听写/发送/取消    │
                                          │ POST 浮窗内容         │
                                          └─────────────────────┘
```

两个子进程**随插件启停**，DSH 退出时不残留。

## 2. 必需的 DSH 机制知识

复现失败几乎都在以下几点，务必先读。

### 2.1 访问 Remote 命名空间：用 `ctx.get()`，不要用 `ctx.remote.xxx`

Cordis 的客户端上下文有访问控制：`ctx.remote.<ns>` **要求当前插件 fiber 显式 `inject` 该命名空间**。`remote.speech` 是内置 bundle 挂载的，我们不是它的拥有者，直接写 `ctx.remote.speech` 会在运行时抛错。

正确写法：

```js
const getSpeech = () => ctx.get('remote.speech')   // 不需要 inject
```

> **实际踩过的坑**：一开始写成 `ctx.remote.speech.transcribe(...)`，点按钮直接抛错，而 `void beginDictation(...)` 把 Promise 拒绝吞掉了，表现是「按钮按了完全没反应、也没有任何提示」，排查了很久。改用 `ctx.get()` 后正常。**务必给点击处理加 try/catch 并把错误显示到界面上**，否则同类问题会再次隐身。

### 2.2 单占位 slot 的覆盖：靠 `priority`

输入框左侧麦克风按钮位于 slot `conversation.input.activity`，类型是 **single（单占位）**，官方注册优先级是 `0`。

- **同 id 同优先级会直接抛错**；
- 用**更低的优先级**抢占渲染位置：`priority: -1`（数字越小越优先）。

```js
ctx.slots.inject('conversation.input.activity', () => ctx.slots.register({
  name: 'conversation.input.activity',
  priority: -1,        // 关键：低于官方 0
  locale: NS,
  inject: () => ({ transcribe, hasSpeech }),
}, MicButton))
```

验证：用 `cordis_inspect` 查 `platform: client`、`provider: Slots`、`method: listSubTree`、`input: { root: "conversation.input.activity" }`，在 `occupants` 里应看到你的条目 `priority: -1` 且 `active: true`，官方那条变成 `active: false`。

> **取舍**：该 slot 是单占位，替换后官方的语音输入设置弹窗、服务商选择界面不再出现，识别固定走 `sensevoice-local`。

### 2.3 输入框写入：`inputActions`

session 作用域的 slot 组件能直接拿到 `inputActions`，只用两个方法：

```js
// 取光标位置 + 草稿版本号
const span = inputActions.captureInsertion()      // { start, end, draftRev }

// 在 span 处插入文本（一次撤销）
const ok = inputActions.insertText(text, span)    // false = 版本变了或编辑器已锁
```

**「替换临时文字」而不是「越加越长」的技巧**：插入时把 `span.start` 设为 `光标位置 - 已插入长度`，`span.end` 设为光标位置，这样这段临时文字会被整体替换掉：

```js
const span = { start: caret.start - liveLen, end: caret.end, draftRev: caret.draftRev }
```

- `liveLen === 0` 时即纯插入（新一句从当前位置追加）；
- 插入成功后**必须重新 `captureInsertion()`**，因为 `draftRev` 已变，旧 span 失效。

| 方法 | 用途 |
|---|---|
| `inputActions.captureInsertion()` | 取光标 `{start,end,draftRev}` |
| `inputActions.insertText(text, span)` | 插入；`draftRev` 不匹配或编辑器锁定时返回 `false` |
| `inputActions.setDraft(text)` | **整体替换草稿**（撤销靠它） |
| `inputActions.submit()` | 提交当前草稿 |
| `useInput(s => s.draft)` | 读当前草稿文本 |

**替换 vs 追加**：`span.start === span.end` 是插入；要让临时文字被替换，把 `span.start` 设为 `光标 - 已插入长度`。

**撤销的正确做法**：不要用"光标减字符数"的算术删除——多句累积时只有最后一句会被删掉。正确做法是**在按下热键的瞬间记录草稿快照**，取消时用 `setDraft(snapshot)` 整体恢复。

### 2.4 `webServer` 服务可能还没就绪（最容易踩）

`webServer` 由**独立 fiber** 提供。插件激活时读 `ctx.get('webServer')` 很可能拿到 `undefined`。**读一次就放弃 = 路由永远不注册 = 热键事件无人接收**。这个 bug 表现为"重启 DSH 后热键完全失灵，但进程明明在跑"。

必须重试：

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

### 2.5 子进程不能让控制台窗口挡住浮窗

**这是浮窗不显示的头号原因**：

```js
spawn(powershell, [
  '-NoLogo', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass',
  '-WindowStyle', 'Hidden',        // ← 只隐藏控制台
  '-File', OVERLAY_SCRIPT,
], {
  windowsHide: false,              // ← 必须 false！true 会把 WinForms 窗口一起隐藏
  stdio: ['ignore', 'ignore', 'pipe'],
})
```

- `-WindowStyle Hidden`：抑制那个黑色控制台
- `windowsHide: false`：让脚本创建的 WinForms 窗口能出现

两者**都要**，缺一不可。

### 2.6 浮窗靠"文件 + 轮询"接收内容，不用 stdin

PowerShell 读 stdin 是**同步阻塞**的（`[Console]::In.Peek()` 会卡死），一旦阻塞，窗口消息循环就停了。

所以：Host 把状态**原子写入 JSON 文件**（写 `.tmp` 再 `rename`），浮窗进程每 60ms 检查文件 `LastWriteTime` 变化后重绘。

### 2.7 中文编码：必须 BOM + 显式 UTF-8

Windows PowerShell 5.1 会把**无 BOM 的 UTF-8 文件按 ANSI 解码**，中文全变问号。

- Host 写文件时加 BOM：`writeFileSync(temp, '\uFEFF' + JSON.stringify(payload), 'utf8')`
- 浮窗脚本读文件时显式指定编码并去 BOM：
  ```powershell
  $utf8 = New-Object System.Text.UTF8Encoding($false)
  $raw = [System.IO.File]::ReadAllText($statePath, $utf8)
  $s = ($raw -replace '^\uFEFF', '') | ConvertFrom-Json
  ```
- **`.ps1` 脚本本身也要带 UTF-8 BOM**，否则脚本里的中文字符串会乱码。

### 2.8 互斥锁与旧进程清理

崩溃或热重载可能留下旧进程。旧进程占着锁会让新进程立即退出，看起来"什么都没发生"。

```powershell
$mutex = New-Object System.Threading.Mutex($false, 'Global\DSH_HotkeyDictation_Listener')
if (-not $mutex.WaitOne(0)) { exit 0 }
```

Host 端在 spawn 前也主动清理残留。**不能按窗口标题匹配**——这两个 PowerShell 进程是隐藏启动的，
窗口标题不是脚本名，`taskkill /FI "WINDOWTITLE eq ..."` 永远匹配不到，旧实例会不断累积、互相抢窗口：

```js
for (const scriptName of ['hotkey-listener.ps1', 'hotkey-overlay.ps1']) {
  try {
    execFileSync('powershell', [
      '-NoProfile', '-NonInteractive', '-Command',
      `Get-CimInstance Win32_Process -Filter "Name='powershell.exe'" | ` +
      `Where-Object { $_.CommandLine -like '*${scriptName}*' } | ` +
      `ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }`,
    ], { encoding: 'utf8', windowsHide: true, stdio: ['ignore', 'pipe', 'ignore'] })
  } catch { /* 没匹配到是正常情况 */ }
}
```

> 清理时匹配字符串必须带 `.ps1`（`hotkey-overlay\.ps1`），否则 `CommandLine -match 'hotkey-overlay'`
> 会把清理命令自身也匹配进去、导致自杀。

### 2.9 浮窗显隐不要用 Show()/Hide()

对无边框 `TopMost` 窗体，`Hide()` 会销毁原生句柄，再 `Show()` 不保证重绘。**改用 Opacity + 移出屏幕**：

```powershell
# 显示：移到目标位置 + 不透明
$form.Left = $SHOWN_LEFT; $form.Top = $SHOWN_TOP
$form.Opacity = 0.95
# 隐藏：透明 + 移到屏幕外（避免透明窗口吞掉点击）
$form.Opacity = 0.0
$form.Left = -4000; $form.Top = -4000
```

## 3. 听写核心（页面内：麦克风按钮）

下面是单个 `client.js` 的完整骨架（客户端插件）。按顺序理解即可。

### 3.1 插件外壳

DSH 客户端插件是 lazy module loader 格式，必须包在 `window.__ModuleLoader__.load` 里：

```js
window.__ModuleLoader__.load({
  id: '@your/local-voice-input',        // 必须与 package.json 的 name 一致
  factory(require) {
    const React = require('react')
    const h = React.createElement
    const { useEffect, useRef, useState } = React

    // ... 本文档后续所有实现都写在这里 ...

    return {
      inject: ['slots', 'locale'],      // 注意：不 inject remote.speech
      apply(ctx) { /* 注册见 3.8 */ },
    }
  },
})
```

### 3.2 音频采集

用 `ScriptProcessor` 直接拿 PCM（不要用 `MediaRecorder`，它产出压缩格式还要解码）：

```js
const stream = await navigator.mediaDevices.getUserMedia({
  audio: { echoCancellation: true, noiseSuppression: true }, video: false,
})

let context
try { context = new window.AudioContext({ sampleRate: 16000 }) }  // 首选 16k
catch { context = new window.AudioContext() }                     // 退化到默认采样率
if (context.state === 'suspended') { try { await context.resume() } catch {} }

const source = context.createMediaStreamSource(stream)
const processor = context.createScriptProcessor(4096, 1, 1)
const gain = context.createGain()
gain.gain.value = 0                 // 必须连到 destination 才会跑，但静音
source.connect(processor)
processor.connect(gain)
gain.connect(context.destination)

const rate = context.sampleRate     // 记下真实采样率，用于重采样
processor.onaudioprocess = (event) => {
  const block = new Float32Array(event.inputBuffer.getChannelData(0))
  onBlock(block)                    // 4096 samples ≈ 85ms @ 48kHz
}
```

### 3.3 VAD 断句（自适应阈值）

固定阈值会被环境噪声误触发，用自适应噪声底：

```js
// 每个 block 计算 RMS
let sum = 0
for (let i = 0; i < block.length; i++) sum += block[i] * block[i]
const rms = Math.sqrt(sum / block.length)

if (rms < 0.02) noiseFloor = noiseFloor * 0.95 + rms * 0.05    // 缓慢跟踪底噪
const threshold = Math.max(0.008, Math.min(0.02, noiseFloor * 2.5))
const loud = rms > threshold
```

三个时间常量（经实测调优，直接照用）：

```js
preRollSamples    = Math.round(rate * 0.35)   // 静音期保留最近 350ms，避免吞掉句首
endSilenceSamples = Math.round(rate * 0.9)    // 连续静音 0.9s → 该句结束
maxPhraseSamples  = Math.round(rate * 20)     // 单句最长 20s，强制定稿
```

状态机：

1. 每个 block 都推入 `chunks` 数组并累加 `buffered`。
2. `loud` → `speechActive = true`、`silenceSamples = 0`、`lastLoudEnd = buffered`。
3. 非 `loud` 且 `speechActive` → `silenceSamples += block.length`。
4. `speechActive` 且 `silenceSamples >= endSilenceSamples` → 定稿，切割点取 `min(buffered, lastLoudEnd + rate * 0.15)`（**多留 150ms 尾音，否则尾字被切**）。
5. `speechActive` 且 `buffered >= maxPhraseSamples` → 强制在 `buffered` 处定稿。
6. 未进入说话状态 → 只保留最近 350ms，多余的最早 chunk `shift()` 掉。

### 3.4 实时刷新（核心机制）

**不要**用「每 N 秒切一段、每段独立识别后依次追加」的做法——那会切碎句子、缺少上下文，识别质量差。

正确做法是**整句累积重识别**：用一个定时器，对「当前这句话从开头到现在的完整音频」重新识别，用最新结果**替换**上一版临时文字。

```js
timer = window.setInterval(() => {
  if (!active || busy || tasks.length > 0) return        // 上一轮没完成就跳过，避免积压
  if (!speechActive || buffered < rate * 0.3) return     // 不足 0.3s 不识别（浪费且不准）
  tasks.push({ kind: 'partial', samples: snapshotTo(buffered), rate })
  pump()
}, 1200)   // 1.2 秒
```

`snapshotTo(endIndex)`：把 `chunks` 前 `endIndex` 个样本拼成一个**新的** `Float32Array`（必须复制，因为录音还在继续写）。

任务队列 `tasks` 为 FIFO；`pump()` 用 `busy` 标志保证**同时只有一个识别请求在跑**。这点很重要：并发会让结果乱序返回，输入框文字会乱跳。

### 3.5 重采样到 16 kHz

SenseVoice 要求 16 kHz 单声道。优先用 `OfflineAudioContext`（音质好），失败则退化线性插值：

```js
async function resampleTo16k(samples, inputRate) {
  if (inputRate === 16000) return samples
  try {
    const targetLength = Math.max(1, Math.round(samples.length * 16000 / inputRate))
    const offline = new OfflineAudioContext(1, targetLength, 16000)
    const buffer = offline.createBuffer(1, samples.length, inputRate)
    buffer.copyToChannel(samples, 0)
    const src = offline.createBufferSource()
    src.buffer = buffer
    src.connect(offline.destination)
    src.start()
    return (await offline.startRendering()).getChannelData(0)
  } catch {
    return linearResample(samples, inputRate)
  }
}

function linearResample(input, inputRate) {
  const ratio = inputRate / 16000
  const out = new Float32Array(Math.max(1, Math.floor(input.length / ratio)))
  for (let i = 0; i < out.length; i++) {
    const pos = i * ratio, i0 = Math.floor(pos), frac = pos - i0
    const a = input[i0] || 0
    const b = i0 + 1 < input.length ? input[i0 + 1] : a
    out[i] = a * (1 - frac) + b * frac
  }
  return out
}
```

### 3.6 编码 WAV 与 base64

识别接口接受 **标准 WAV 的 base64**。必须写完整 44 字节头：

```js
function encodeWave(samples) {          // samples: Float32Array, 值域 -1..1
  const bytes = new Uint8Array(44 + samples.length * 2)
  const view = new DataView(bytes.buffer)
  const text = (at, v) => { for (let i = 0; i < v.length; i++) bytes[at + i] = v.charCodeAt(i) }
  text(0, 'RIFF'); view.setUint32(4, bytes.length - 8, true); text(8, 'WAVE'); text(12, 'fmt ')
  view.setUint32(16, 16, true); view.setUint16(20, 1, true); view.setUint16(22, 1, true)   // PCM / 单声道
  view.setUint32(24, 16000, true); view.setUint32(28, 32000, true)                          // 16000 Hz / 32000 B/s
  view.setUint16(32, 2, true); view.setUint16(34, 16, true); text(36, 'data')
  view.setUint32(40, samples.length * 2, true)
  for (let i = 0; i < samples.length; i++) {
    const v = Math.max(-1, Math.min(1, samples[i]))
    view.setInt16(44 + i * 2, Math.round(v * (v < 0 ? 32768 : 32767)), true)
  }
  return bytes
}

function bytesToBase64(bytes) {
  let text = ''
  // 必须分批，一次性展开几百万参数会爆栈
  for (let i = 0; i < bytes.length; i += 8192) text += String.fromCharCode(...bytes.subarray(i, i + 8192))
  return btoa(text)
}
```

### 3.7 调用识别并写入输入框

```js
const result = await transcribe(
  { audioBase64, providerId: 'sensevoice-local' },
  new AbortController().signal,
)

if (result && result.ok && result.value && result.value.text) {
  applyText(result.value.text)
  setNotice('')
} else if (result && !result.ok) {
  setNotice('识别失败：' + (result.error?.message ?? 'unknown error'))   // 只提示，不中断录音
}
```

返回值形状（照此判断，不要猜）：

```js
{ ok: true,  value: { text, audioSeconds, inferenceSeconds } }
{ ok: false, error: { code, message, details } }
```

写入逻辑（含失败兜底）：

```js
function applyText(text) {
  const clean = text.trim()
  if (!clean) return
  if (!caretSpan) caretSpan = inputActions.captureInsertion()

  let ok
  if (liveLen > 0) {
    // 替换上一版临时文字
    ok = inputActions.insertText(clean, {
      start: Math.max(0, caretSpan.start - liveLen),
      end: caretSpan.end,
      draftRev: caretSpan.draftRev,
    })
  } else {
    ok = inputActions.insertText(clean, caretSpan)   // 新一句：追加
  }

  if (!ok) {
    // 草稿被改过或版本失效：重取光标
    caretSpan = inputActions.captureInsertion()
    if (liveText && clean.startsWith(liveText)) {
      const delta = clean.slice(liveText.length)     // 只补增量
      ok = delta ? inputActions.insertText(delta, caretSpan) : true
    } else {
      ok = inputActions.insertText(clean, caretSpan)
    }
  }

  if (ok) {
    liveText = clean
    liveLen = clean.length
    caretSpan = inputActions.captureInsertion()      // 关键：更新 span
  } else {
    console.warn('[dictation] draft locked or changed; update dropped')
  }
}
```

`kind === 'final'` 的任务识别完成后，清空该句状态，让下一句从当前位置重新追加：

```js
liveText = ''
liveLen = 0
caretSpan = inputActions.captureInsertion()
```

### 3.8 麦克风按钮组件与注册

按钮至少要做到：拦截 `mousedown` 保住编辑器焦点、`locked` 时禁用、状态可见、错误可见。

```js
return h('button', {
  type: 'button',
  onClick,
  onMouseDown: (event) => event.preventDefault(),   // 关键：否则光标丢失
  disabled: locked || dataState === 'stopping',
  'aria-pressed': dictating,
  'aria-label': label,
  title: label,
  'data-live-dictation': dataState,                 // 便于自动化验证
  style: {/* 28x28，图标用 SVG；录音中换成停止方块并染品牌色 */},
}, icon)
```

点击处理必须兜住所有异常并**显示到界面**：

```js
const onClick = (event) => {
  event.preventDefault()
  if (locked) return
  if (dictation) { void endDictation(); return }
  try { void beginDictation(...) } catch (error) {
    console.warn('[dictation] click failed', error)
    setDictation('error', '听写失败，请重试')     // 不要静默！
  }
}
```

注册：

```js
apply(ctx) {
  const getSpeech = () => ctx.get('remote.speech')
  const transcribe = (req, signal) => {
    const speech = getSpeech()
    if (!speech) throw new Error('speech service unavailable')
    return speech.transcribe(req, signal)
  }
  const hasSpeech = () => Boolean(getSpeech())

  ctx.slots.inject('conversation.input.activity', () => ctx.slots.register({
    name: 'conversation.input.activity', priority: -1, locale: NS,
    inject: () => ({ transcribe, hasSpeech }),
  }, MicButton))
}
```

### 3.9 停止与清理

```js
async function stop() {
  if (stopping) return stopPromise       // 幂等，连点两次不会崩
  stopping = true
  stopPromise = (async () => {
    active = false
    clearInterval(timer)
    // 还有没定稿的语音 → 先定稿（含尾音）
    if (buffered > 0 && speechActive) finalizePhrase(Math.min(buffered, lastLoudEnd + rate * 0.15))

    chunks = []; buffered = 0; speechActive = false
    processor.onaudioprocess = null       // 必须置空，否则回调仍触发
    processor.disconnect(); source.disconnect(); gain.disconnect()
    stream.getTracks().forEach(t => t.stop())
    if (ctx.state !== 'closed') await ctx.close()

    // 等队列里最后一个识别完成再回 idle，避免最后一字丢失
    if (busy || tasks.length > 0) await new Promise(r => { idleResolve = r })
  })()
  return stopPromise
}
```

切换会话时自动停止：

```js
useEffect(() => () => { void endDictation() }, [sessionId])
```

## 4. 全局热键

热键路径与第 3 章共用同一套听写核心，只是触发方式换成系统层按键、多了一个置顶浮窗。

### 4.1 文件布局

```
your-hotkey-bundle/
├── package.json
├── cordis.patch.yml
├── index.js              # Host 入口
├── hotkey.js             # 本机热键桥接（spawn + 路由）
├── client.js             # 页面插件
├── hotkey-listener.ps1   # 按键监听
└── hotkey-overlay.ps1    # 置顶浮窗
```

### 4.2 `hotkey-listener.ps1`

```powershell
$ErrorActionPreference = 'Stop'

# 单实例：否则一次按键会上报两次
$mutexName = 'Global\DSH_HotkeyDictation_Listener'
try {
  $mutex = New-Object System.Threading.Mutex($false, $mutexName)
  if (-not $mutex.WaitOne(0)) { exit 0 }
} catch { }

Add-Type -Namespace DshHotkey -Name Native -MemberDefinition @'
[DllImport("user32.dll")] public static extern short GetAsyncKeyState(int vKey);
'@

$VK = 0xA3            # VK_RCONTROL
$VK_ESCAPE = 0x1B
try {
  $raw = [Environment]::GetEnvironmentVariable('DSH_HOTKEY_VK')
  if ($raw) { $VK = [int]$raw }
} catch { }

function Write-Event([string]$kind, [long]$heldMs) {
  $payload = @{ kind = $kind; time = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds() }
  if ($heldMs -gt 0) { $payload.heldMs = $heldMs }
  [Console]::Out.WriteLine(($payload | ConvertTo-Json -Compress))
  [Console]::Out.Flush()
}

Write-Event 'ready' 0

$wasDown = $false
$downAt = 0L
$wasEsc = $false

while ($true) {
  $state = [DshHotkey.Native]::GetAsyncKeyState($VK)
  $isDown = (($state -band 0x8000) -ne 0)      # 0x8000 = 当前按住

  if ($isDown -and -not $wasDown) {
    $wasDown = $true
    $downAt = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds()
    Write-Event 'down' 0
  } elseif (-not $isDown -and $wasDown) {
    $wasDown = $false
    $held = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds() - $downAt
    Write-Event 'up' $held
  }

  # Esc 只在热键按住期间检测，且只报一次边沿
  if ($wasDown) {
    $escState = [DshHotkey.Native]::GetAsyncKeyState($VK_ESCAPE)
    $escDown = (($escState -band 0x8000) -ne 0)
    if ($escDown -and -not $wasEsc) { Write-Event 'cancel' 0 }
    $wasEsc = $escDown
  } else {
    $wasEsc = $false
  }

  Start-Sleep -Milliseconds 20
}
```

> **为什么 Esc 在系统层检测**：页面在后台收不到按键，若只靠页面监听，后台按 Esc 完全无效。

### 4.3 `hotkey-overlay.ps1`

```powershell
$ErrorActionPreference = 'Stop'

Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing

Add-Type -Namespace DshOverlay -Name Native -MemberDefinition @'
[DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr hWnd, IntPtr hWndInsertAfter, int X, int Y, int cx, int cy, uint uFlags);
[DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr hWnd, int nCmdShow);
'@

$HWND_TOPMOST = [IntPtr](-1)
$SWP_NOMOVE = 0x0002; $SWP_NOSIZE = 0x0001; $SWP_NOACTIVATE = 0x0010
$SW_SHOWNOACTIVATE = 4

$utf8 = New-Object System.Text.UTF8Encoding($false)   # 显示 UTF-8，不额外加 BOM

$statePath = $env:DSH_OVERLAY_STATE
if (-not $statePath) { exit 1 }
$position = if ($env:DSH_OVERLAY_POSITION) { $env:DSH_OVERLAY_POSITION } else { 'bottom-right' }
$margin = if ($env:DSH_OVERLAY_MARGIN) { [int]$env:DSH_OVERLAY_MARGIN } else { 24 }

$face = [System.Drawing.Color]::FromArgb(24, 24, 27)
$ink  = [System.Drawing.Color]::FromArgb(238, 240, 244)

$form = New-Object System.Windows.Forms.Form
$form.FormBorderStyle = 'None'
$form.StartPosition = 'Manual'
$form.TopMost = $true
$form.ShowInTaskbar = $false
$form.BackColor = $face
$form.Opacity = 0.95
$form.Width = 560
$form.Height = 200

$title = New-Object System.Windows.Forms.Label
$title.Text = 'DSH 语音输入'
$title.ForeColor = [System.Drawing.Color]::FromArgb(138, 146, 163)
$title.Font = New-Object System.Drawing.Font('Microsoft YaHei', 9)
$title.Left = 16; $title.Top = 8; $title.Width = 528; $title.Height = 18
$form.Controls.Add($title)

# ScrollBars = None：原生滚动条在黑底上是一条亮白轨道，非常突兀。
# 去掉它仍然能用 ScrollToCaret() 程序化滚动。
$box = New-Object System.Windows.Forms.TextBox
$box.Multiline = $true
$box.ReadOnly = $true
$box.BorderStyle = 'None'
$box.ScrollBars = 'None'
$box.WordWrap = $true
$box.BackColor = $face
$box.ForeColor = $ink
$box.Font = New-Object System.Drawing.Font('Microsoft YaHei', 11)
$box.Left = 14; $box.Top = 30; $box.Width = 532; $box.Height = 160
$box.TabStop = $false
$form.Controls.Add($box)

$area = [System.Windows.Forms.Screen]::PrimaryScreen.WorkingArea
switch ($position) {
  'bottom-left' { $form.Left = $area.Left + $margin;  $form.Top = $area.Bottom - $form.Height - $margin }
  'top-right'   { $form.Left = $area.Right - $form.Width - $margin; $form.Top = $area.Top + $margin }
  'top-left'    { $form.Left = $area.Left + $margin;  $form.Top = $area.Top + $margin }
  default       { $form.Left = $area.Right - $form.Width - $margin; $form.Top = $area.Bottom - $form.Height - $margin }
}

# 窗口常驻：显隐用 Opacity + 移出屏幕，不用 Show()/Hide()
$VISIBLE_OPACITY = 0.95
$HIDDEN_COORD = -4000
$SHOWN_LEFT = $form.Left
$SHOWN_TOP = $form.Top

[void]$form.Handle
$form.Opacity = 0.0
$form.Left = $HIDDEN_COORD
$form.Top = $HIDDEN_COORD
$form.Show()
[System.Windows.Forms.Application]::DoEvents()

$lastSig = ''
$lastMtime = -1

while ($true) {
  try {
    if (Test-Path -LiteralPath $statePath) {
      $info = Get-Item -LiteralPath $statePath
      $mtime = $info.LastWriteTimeUtc.Ticks
      if ($mtime -ne $lastMtime) {
        $lastMtime = $mtime
        $raw = [System.IO.File]::ReadAllText($statePath, $utf8)
        if ($raw) {
          $s = ($raw -replace '^\uFEFF', '') | ConvertFrom-Json

          # 组装正文：已定稿的行 + 当前实时行
          $lines = @()
          if ($s.lines) { foreach ($line in $s.lines) { if ($line -is [string] -and $line.Trim() -ne '') { $lines += $line } } }
          if ($lines.Count -eq 0 -and $s.text) { $lines += [string]$s.text }
          $transcript = if ($lines.Count -gt 0) { $lines -join "`r`n" } else { '' }

          $sig = '{0}|{1}|{2}|{3}' -f $s.visible, $s.state, $transcript, $s.tone
          if ($sig -ne $lastSig) {
            $lastSig = $sig
            if ($s.visible) {
              # 状态色用标题文字表达（不再有左侧竖条）
              switch ([string]$s.tone) {
                'error' { $title.ForeColor = [System.Drawing.Color]::FromArgb(240, 110, 115) }
                'ok'    { $title.ForeColor = [System.Drawing.Color]::FromArgb(90, 200, 120) }
                default { $title.ForeColor = [System.Drawing.Color]::FromArgb(138, 146, 163) }
              }
              $title.Text = if ($s.state) { [string]$s.state } else { 'DSH 语音输入' }
              if ($box.Text -ne $transcript) {
                $box.Text = $transcript
                # 最新一行始终可见：历史向上滚
                $box.SelectionStart = $box.TextLength
                $box.SelectionLength = 0
                $box.ScrollToCaret()
              }
              $form.Left = $SHOWN_LEFT
              $form.Top = $SHOWN_TOP
              $form.Opacity = $VISIBLE_OPACITY
              [void][DshOverlay.Native]::ShowWindow($form.Handle, $SW_SHOWNOACTIVATE)
              [void][DshOverlay.Native]::SetWindowPos($form.Handle, $HWND_TOPMOST, 0, 0, 0, 0,
                ($SWP_NOMOVE -bor $SWP_NOSIZE -bor $SWP_NOACTIVATE))
              $form.Refresh()
            } else {
              $form.Opacity = 0.0
              $form.Left = $HIDDEN_COORD
              $form.Top = $HIDDEN_COORD
            }
          }
        }
      }
    }
  } catch {
    # 半写入的状态文件不能杀掉浮窗
  }
  [System.Windows.Forms.Application]::DoEvents()
  Start-Sleep -Milliseconds 60
}
```

### 4.4 `hotkey.js`（核心桥接）

```js
import { spawn, execFileSync } from 'node:child_process'
import { mkdirSync, renameSync, rmSync, writeFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

export const EVENTS_PATH = '/dsh-hotkey/events'
export const OVERLAY_PATH = '/dsh-hotkey/overlay'

const HERE = dirname(fileURLToPath(import.meta.url))
const LISTENER_SCRIPT = join(HERE, 'hotkey-listener.ps1')
const OVERLAY_SCRIPT = join(HERE, 'hotkey-overlay.ps1')
const DEFAULT_VK = 0xA3

function powershellPath() {
  const root = process.env.SystemRoot || 'C:\\Windows'
  return join(root, 'System32', 'WindowsPowerShell', 'v1.0', 'powershell.exe')
}

export function mountHotkeyBridge(ctx, options = {}) {
  const vk = Number.isInteger(options.vk) ? options.vk : DEFAULT_VK
  const position = typeof options.position === 'string' ? options.position : 'bottom-right'
  const margin = Number.isInteger(options.margin) ? options.margin : 24

  const stateDir = join(ctx.get?.('profileContext')?.profileDir ?? process.cwd(), '.hotkey-overlay')
  try { mkdirSync(stateDir, { recursive: true }) } catch {}
  const statePath = join(stateDir, 'overlay-state.json')

  const clients = new Set()
  let lastHeld = null

  function broadcast(event) {
    const payload = `data: ${JSON.stringify(event)}\n\n`
    for (const res of clients) {
      try { res.write(payload) } catch { clients.delete(res) }
    }
  }

  // 清理可能残留的旧进程（它们的互斥锁会让新进程立即退出）
  for (const scriptName of ['hotkey-listener.ps1', 'hotkey-overlay.ps1']) {
    try {
      execFileSync('taskkill', ['/F', '/FI', `WINDOWTITLE eq *${scriptName}*`],
        { encoding: 'utf8', windowsHide: true, stdio: ['ignore', 'pipe', 'ignore'] })
    } catch { /* 没匹配到是正常情况 */ }
  }

  // ---- 按键监听 ----
  const listener = spawn(powershellPath(), [
    '-NoLogo', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass',
    '-File', LISTENER_SCRIPT,
  ], {
    cwd: HERE,
    env: { ...process.env, DSH_HOTKEY_VK: String(vk) },
    stdio: ['ignore', 'pipe', 'pipe'],
    windowsHide: true,          // 监听进程无需窗口
  })

  let pending = ''
  listener.stdout.setEncoding('utf8')
  listener.stdout.on('data', (chunk) => {
    pending += chunk
    let cut
    while ((cut = pending.indexOf('\n')) >= 0) {
      const line = pending.slice(0, cut).trim()
      pending = pending.slice(cut + 1)
      if (!line) continue
      let event
      try { event = JSON.parse(line) } catch { continue }
      if (event.kind === 'ready') { ctx.logger?.info?.('hotkey: listener ready'); continue }
      if (event.kind === 'down') lastHeld = event
      if (event.kind === 'up') lastHeld = null
      broadcast(event)
    }
  })

  // ---- 浮窗进程 ----
  const overlay = spawn(powershellPath(), [
    '-NoLogo', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass',
    '-WindowStyle', 'Hidden',   // 只隐藏控制台
    '-File', OVERLAY_SCRIPT,
  ], {
    cwd: HERE,
    env: {
      ...process.env,
      DSH_OVERLAY_STATE: statePath,
      DSH_OVERLAY_POSITION: position,
      DSH_OVERLAY_MARGIN: String(margin),
    },
    stdio: ['ignore', 'ignore', 'pipe'],
    windowsHide: false,         // 必须 false，否则 WinForms 窗口也被隐藏
  })

  // 原子写状态：先写 .tmp 再 rename，浮窗不会读到半个文件
  function writeOverlay(payload) {
    try {
      const temp = `${statePath}.tmp`
      writeFileSync(temp, '\uFEFF' + JSON.stringify(payload), 'utf8')   // BOM：避免中文变问号
      renameSync(temp, statePath)
    } catch (error) {
      ctx.logger?.warn?.(`hotkey: overlay write failed: ${error}`)
    }
  }

  // ---- 路由（webServer 可能尚未就绪，需重试）----
  const disposers = []
  let heartbeat
  const webServer = ctx.get?.('webServer')
  if (webServer === undefined) {
    ctx.logger?.info?.('hotkey: webServer not ready at activation; will retry')
    let attempts = 0
    const retry = () => {
      const found = ctx.get?.('webServer')
      if (found !== undefined) { registerRoutes(found); return }
      if (++attempts >= 200) {
        ctx.logger?.warn?.('hotkey: webServer never appeared')
        return
      }
      const t = setTimeout(retry, 100); t.unref?.()
    }
    const t = setTimeout(retry, 100); t.unref?.()
  } else {
    registerRoutes(webServer)
  }

  function registerRoutes(server) {
    disposers.push(server.register({
      kind: 'exact', path: EVENTS_PATH, auth: 'anonymous',
      handler: (req, res) => {
        res.writeHead(200, {
          'Content-Type': 'text/event-stream; charset=utf-8',
          'Cache-Control': 'no-store',
          Connection: 'keep-alive',
          'X-Accel-Buffering': 'no',
        })
        res.write(': connected\n\n')
        clients.add(res)
        // 回放进行中的按下，页面刷新后不会丢失状态
        if (lastHeld !== null) res.write(`data: ${JSON.stringify(lastHeld)}\n\n`)
        const stop = () => clients.delete(res)
        req.on('close', stop); req.on('error', stop)
        // 后台页面可能被节流，心跳证明连接存活
        heartbeat ??= setInterval(() => {
          for (const client of clients) {
            try { client.write(': ping\n\n') } catch { clients.delete(client) }
          }
        }, 15000)
        heartbeat.unref?.()
      },
    }))

    disposers.push(server.register({
      kind: 'exact', path: OVERLAY_PATH, auth: 'anonymous',
      handler: (req, res) => {
        let body = ''
        req.setEncoding('utf8')
        req.on('data', (chunk) => { body += chunk })
        req.on('end', () => {
          try {
            const parsed = JSON.parse(body || '{}')
            const lines = Array.isArray(parsed.lines)
              ? parsed.lines.filter((l) => typeof l === 'string' && l.trim() !== '')
              : []
            writeOverlay({
              visible: parsed.visible !== false,
              state: typeof parsed.state === 'string' ? parsed.state : '',
              text: typeof parsed.text === 'string' ? parsed.text : '',
              tone: typeof parsed.tone === 'string' ? parsed.tone : 'info',
              lines,
            })
            res.writeHead(204, { 'Cache-Control': 'no-store' })
            res.end()
          } catch (error) {
            res.writeHead(400, { 'Content-Type': 'text/plain; charset=utf-8' })
            res.end(String(error))
          }
        })
      },
    }))
  }

  writeOverlay({ visible: false, state: '', text: '', tone: 'info', lines: [] })

  return async () => {
    for (const dispose of disposers.splice(0)) { try { dispose() } catch {} }
    if (heartbeat !== undefined) { clearInterval(heartbeat); heartbeat = undefined }
    for (const res of clients) { try { res.end() } catch {} }
    clients.clear()
    for (const child of [listener, overlay]) { try { child?.kill() } catch {} }
    try { rmSync(statePath, { force: true }) } catch {}
  }
}
```

### 4.5 `index.js` 挂载

```js
import { mountHotkeyBridge } from './hotkey.js'

const HOTKEYS = { 'right-ctrl': 0xA3, 'right-alt': 0xA5, f9: 0x78, f10: 0x79 }
const DEFAULT_CONFIG = { hotkey: 'right-ctrl', overlayPosition: 'bottom-right', overlayMargin: 24 }

export function apply(ctx, config = {}) {
  const options = { ...DEFAULT_CONFIG, ...config }

  // ……你的其他 Host 功能……

  ctx.effect(() => {
    let dispose
    try {
      dispose = mountHotkeyBridge(ctx, {
        vk: HOTKEYS[String(options.hotkey)] ?? HOTKEYS['right-ctrl'],
        position: options.overlayPosition,
        margin: options.overlayMargin,
      })
    } catch (error) {
      ctx.logger?.warn?.(`hotkey bridge failed to mount: ${error}`)
      return
    }
    return () => { if (dispose) void dispose() }
  })
}

export const inject = ['textToSpeech']   // 按你的实际依赖调整
```

> 注意：不要在 `index.js` 里 `import z from '@deepseek-ai/schemastery'` —— 从 bundle 目录解析不到会**导致整个插件加载失败**（`ERR_MODULE_NOT_FOUND`）。上面用普通对象做默认值即可。

### 4.6 浮窗内容管理

```js
function overlay(payload) {
  try {
    void fetch('/dsh-hotkey/overlay', {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify(payload),
    }).catch(() => {})
  } catch {}
}

// 令牌：过期的延迟隐藏不能关掉更新的窗口
let overlaySeq = 0

let overlayFinalized = []   // 已定稿的句子
let overlayPartial = ''     // 正在识别的句子
const OVERLAY_MAX_LINES = 40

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
  overlayPartial = String(partial || '')
  overlayShow('识别中…（按 Esc 取消）', 'info')
}

function overlaySent() {
  overlayShow('已发送', 'ok')
  const token = overlaySeq
  window.setTimeout(() => {
    if (overlaySeq !== token) return        // 已有新录音，别关
    overlay({ visible: false })
  }, 5000)
}

function overlayError(text) {
  if (text) overlayPartial = String(text)
  overlayShow('出错了，未发送', 'error')
  const token = overlaySeq
  window.setTimeout(() => {
    if (overlaySeq !== token) return
    overlay({ visible: false })
  }, 10000)
}

function overlayReset() { overlayFinalized = []; overlayPartial = '' }

function overlayCommit(text) {
  const line = String(text || '').trim()
  if (line) {
    overlayFinalized.push(line)
    if (overlayFinalized.length > OVERLAY_MAX_LINES) overlayFinalized.shift()
  }
  overlayPartial = ''
}
```

### 4.7 热键状态机

```js
let hotkeySource = null
let hotkeyState = 'idle'          // idle | recording | finishing
let hotkeySawText = false
let hotkeyBaseDraft = null        // 按下瞬间的草稿快照
let hotkeyCancelled = false
let hotkeyTarget = null           // 当前会话的 composer

const HOTKEY_MIN_HOLD_MS = 400    // 误触门槛

/** 取消：恢复按下热键前的草稿 */
function clearDraft(session) {
  const inputActions = session?.inputActions
  if (!inputActions) return
  try {
    if (typeof inputActions.setDraft === 'function') {
      inputActions.setDraft(hotkeyBaseDraft ?? '')
    } else {
      const span = inputActions.captureInsertion?.()
      if (!span || span.end <= 0) return
      inputActions.insertText('', { start: 0, end: span.end, draftRev: span.draftRev })
    }
  } catch (error) {
    console.warn('[hotkey] clearing failed', error)
  } finally {
    hotkeyBaseDraft = null
  }
}

function connectHotkey(getTarget) {
  try { hotkeySource?.close() } catch {}
  let source
  let retryTimer = 0
  let stopped = false

  // 不要依赖 EventSource 的自动重连：插件重载的瞬间路由被注销，
  // 浏览器重连撞上 404 会永久失败（HTML 规范：非 200 响应 fail the connection）。
  // 自己每 1.5 秒重试直到成功，跨过重载空窗期。
  function schedule() {
    if (stopped || retryTimer) return
    retryTimer = window.setTimeout(() => { retryTimer = 0; open() }, 1500)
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
      // 先 close：失败后的 EventSource 会一直闲置、不会再自己重连
      try { source?.close() } catch {}
      schedule()
    }
    source.onmessage = (message) => onHotkeyEvent(message)
  }

  function onHotkeyEvent(message) {
    let event
    try { event = JSON.parse(message.data) } catch { return }
    // 设定热键期间（及之后 800ms 宽限期）丢弃事件，避免设定那一下被当成一次录音
    const capturingNow = hotkeyCapturing
      && Date.now() - hotkeyCaptureEndedAt <= HOTKEY_CAPTURE_GRACE_MS
    const inGrace = Date.now() - hotkeyCaptureEndedAt < HOTKEY_CAPTURE_GRACE_MS
    if (capturingNow || inGrace) return

    const target = getTarget()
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
      if (hotkeyState === 'recording') {
        hotkeyCancelled = true
        clearDraft(target)
        hotkeyBaseDraft = null
        overlayShow('已取消 · 识别内容已清空，松开不会发送', 'error')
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

async function hotkeyBegin(session) {
  const { inputActions, t } = session
  if (hotkeyState !== 'idle' || dictation) return
  hotkeyState = 'recording'
  hotkeySawText = false
  hotkeyBaseDraft = null
  overlayReset()

  const bridge = hotkeyBridge()      // { transcribe, hasSpeech }
  if (typeof bridge.transcribe !== 'function') {
    overlayError('语音识别服务未就绪')
    hotkeyState = 'idle'
    return
  }
  try { stopAutoReading() } catch {}          // 若在朗读，先停（否则会录进去）

  // 记录按下瞬间的草稿：取消时用它整体恢复
  hotkeyBaseDraft = typeof session.draft === 'string' ? session.draft : null

  overlayRecording()
  try {
    await beginDictation(
      inputActions, bridge.transcribe, bridge.hasSpeech, t,
      (text) => { hotkeySawText = hotkeySawText || Boolean(text); overlayRecognizing(text) },
      (finalText) => { overlayCommit(finalText) },   // 定稿：留在历史里
    )
  } catch (error) {
    overlayError(error && error.message ? error.message : '无法开始录音')
    hotkeyState = 'idle'
  }
}

async function hotkeyEnd(session, heldMs, cancelled) {
  if (hotkeyState !== 'recording') return
  hotkeyState = 'finishing'
  const { inputActions } = session
  const tooShort = heldMs < HOTKEY_MIN_HOLD_MS && !hotkeySawText

  // 停止录音并等最后一句识别。加超时，否则识别卡住会永远停在 finishing。
  try {
    await Promise.race([
      endDictation(),
      new Promise((resolve) => setTimeout(resolve, 8000)),
    ])
  } catch {}

  if (cancelled || tooShort) {
    hotkeyState = 'idle'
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

  if (session.locked) {                       // 锁定时 submit 不会报错，先查
    hotkeyState = 'idle'
    overlayError('输入框已锁定（正在提交或生成中），未发送')
    return
  }

  try {
    inputActions?.submit?.()
  } catch (error) {
    hotkeyState = 'idle'
    overlayError(error && error.message ? error.message : '发送失败')
    return
  }
  hotkeyState = 'idle'
  overlaySent()
}
```

### 4.8 让会话提供 `draft` 与 `locked`

页面需要知道"当前是哪个会话的输入框"以及"草稿内容"。在 `conversation.input.activity` 的组件里发布：

```js
function MicButton({ sessionId, inputActions, locked, useInput, /* … */ }) {
  // useInput 读草稿文本
  const draftText = useInput ? useInput((state) => state.draft) : ''
  const draftRef = useRef('')
  draftRef.current = typeof draftText === 'string' ? draftText : ''

  const lockedRef = useRef(locked)
  lockedRef.current = locked

  useEffect(() => {
    hotkeyTarget = {
      sessionId,
      inputActions,
      get locked() { return Boolean(lockedRef.current) },
      get draft() { return draftRef.current },
    }
    return () => { if (hotkeyTarget?.sessionId === sessionId) hotkeyTarget = null }
  }, [sessionId, inputActions])

  // ……按钮渲染……
}
```

### 4.9 注册

```js
apply(ctx) {
  const getSpeech = () => ctx.get('remote.speech')
  const transcribe = (req, signal) => {
    const speech = getSpeech()
    if (!speech) throw new Error('speech service unavailable')
    return speech.transcribe(req, signal)
  }
  const hasSpeech = () => Boolean(getSpeech())
  speechBridge = { transcribe, hasSpeech }

  const targetFor = () => (hotkeyTarget ? { ...hotkeyTarget } : null)
  ctx.effect(() => connectHotkey(targetFor))

  // 麦克风按钮所在 slot（同时用于发布 hotkeyTarget）
  ctx.slots.inject('conversation.input.activity', () => ctx.slots.register({
    name: 'conversation.input.activity', priority: -1, locale: NS,
    inject: () => ({ transcribe, hasSpeech }),
  }, MicButton))
}
```

### 4.10 界面上换热键（运行时生效）

支持**任意按键**，且改完**不用重启任何进程**。原理：页面把新的 VK 码通过路由写进一个文件，监听脚本每个轮询周期检查该文件。

#### 4.10.1 Host 侧改动

在 `hotkey.js` 里增加一条路由，并在挂载时把文件路径传给监听进程。

```js
export const HOTKEY_PATH = '/dsh-hotkey/hotkey'

// mountHotkeyBridge 内部：
const hotkeyPath = join(stateDir, 'hotkey.json')
let currentVk = vk
let currentName = hotkeyName

function writeHotkey(vkCode, name) {
  currentVk = vkCode
  currentName = name
  try {
    const temp = `${hotkeyPath}.tmp`
    writeFileSync(temp, '\uFEFF' + JSON.stringify({ vk: vkCode, name }), 'utf8')
    renameSync(temp, hotkeyPath)      // 原子替换，监听端不会读到半个文件
  } catch (error) {
    ctx.logger?.warn?.(`hotkey: writing the key failed: ${error}`)
  }
}
writeHotkey(vk, hotkeyName)           // 启动时先写一次

// spawn 监听进程时多传一个环境变量：
env: { ...process.env, DSH_HOTKEY_VK: String(vk), DSH_HOTKEY_FILE: hotkeyPath }
```

路由（`registerRoutes` 里追加）：

```js
disposers.push(server.register({
  kind: 'exact', path: HOTKEY_PATH, auth: 'anonymous',
  handler: (req, res) => {
    if (req.method === 'GET') {
      res.writeHead(200, { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' })
      res.end(JSON.stringify({ vk: currentVk, name: currentName }))
      return
    }
    if (req.method !== 'POST') { res.writeHead(405, { Allow: 'GET, POST' }); res.end(); return }
    let body = ''
    req.setEncoding('utf8')
    req.on('data', (chunk) => { body += chunk })
    req.on('end', () => {
      try {
        const parsed = JSON.parse(body || '{}')
        const next = Number(parsed.vk)
        if (!Number.isInteger(next) || next < 1 || next > 255) {   // Windows VK 取值范围
          res.writeHead(400, { 'Content-Type': 'text/plain; charset=utf-8' })
          res.end('vk must be an integer between 1 and 255')
          return
        }
        const label = typeof parsed.name === 'string' && parsed.name.trim() !== ''
          ? parsed.name.trim() : `VK 0x${next.toString(16)}`
        writeHotkey(next, label)
        res.writeHead(204, { 'Cache-Control': 'no-store' })
        res.end()
      } catch (error) {
        res.writeHead(400, { 'Content-Type': 'text/plain; charset=utf-8' })
        res.end(String(error))
      }
    })
  },
}))
```

#### 4.10.2 监听脚本改动

在 `hotkey-listener.ps1` 里增加文件轮询。**关键点**：检测到换键后要**清空 `wasDown` 状态**，否则旧键的按住状态会污染新键。

```powershell
$hotkeyFile = $env:DSH_HOTKEY_FILE
$hotkeyMtime = -1

function Read-HotkeyOverride {
  if (-not $hotkeyFile) { return }
  try {
    if (-not (Test-Path -LiteralPath $hotkeyFile)) { return }
    $info = Get-Item -LiteralPath $hotkeyFile
    $mtime = $info.LastWriteTimeUtc.Ticks
    if ($mtime -eq $script:hotkeyMtime) { return }        # 没变化就不重读
    $script:hotkeyMtime = $mtime
    $text = [System.IO.File]::ReadAllText($hotkeyFile, (New-Object System.Text.UTF8Encoding($false)))
    $parsed = ($text -replace '^\uFEFF', '') | ConvertFrom-Json
    if ($parsed.vk -is [int] -or $parsed.vk -is [long]) {
      $next = [int]$parsed.vk
      if ($next -gt 0 -and $next -ne $script:VK) {
        $script:VK = $next
        $script:wasDown = $false      # 换键必须清状态
        $script:wasEsc = $false
      }
    }
  } catch {
    # 半写入的文件不能杀掉监听进程
  }
}

# 主循环开头调用
while ($true) {
  Read-HotkeyOverride
  $state = [DshHotkey.Native]::GetAsyncKeyState($VK)
  # ……原有逻辑……
}
```

> 用 `$script:` 前缀是必须的：函数体内的 `$hotkeyMtime` 默认是局部变量，赋值后不会保留到下一次调用，会导致每个 tick 都重读文件。

#### 4.10.3 页面侧：任意按键选择器

把 DOM 键盘事件翻译成 Windows VK 码：

```js
let hotkeyBinding = { vk: 0xA3, name: 'right-ctrl' }
const hotkeyListeners = new Set()
function notifyHotkey() { for (const l of hotkeyListeners) { try { l() } catch {} } }

async function refreshHotkey() {
  try {
    const response = await fetch('/dsh-hotkey/hotkey', { cache: 'no-store' })
    if (!response.ok) return
    const data = await response.json()
    if (data && Number.isInteger(data.vk)) {
      hotkeyBinding = { vk: data.vk, name: String(data.name || `VK 0x${data.vk.toString(16)}`) }
      notifyHotkey()
    }
  } catch {}
}

async function applyHotkey(vk, name) {
  try {
    const response = await fetch('/dsh-hotkey/hotkey', {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ vk, name }),
    })
    if (response.ok) { hotkeyBinding = { vk, name }; notifyHotkey() }
  } catch {}
}

/** DOM 事件 → Windows VK 码；返回 undefined 表示该键不能当热键。 */
function vkFromEvent(event) {
  const code = event.code || ''
  const key = event.key || ''
  // 左右修饰键靠 code 区分，这是关键：key 值两者相同
  if (code === 'ControlLeft') return { vk: 0xA2, name: 'left-ctrl' }
  if (code === 'ControlRight') return { vk: 0xA3, name: 'right-ctrl' }
  if (code === 'AltLeft') return { vk: 0xA4, name: 'left-alt' }
  if (code === 'AltRight') return { vk: 0xA5, name: 'right-alt' }
  if (code === 'ShiftLeft') return { vk: 0xA0, name: 'left-shift' }
  if (code === 'ShiftRight') return { vk: 0xA1, name: 'right-shift' }
  // F1..F24 在 0x70..0x87 连续分布
  const fn = /^F(\d{1,2})$/.exec(key)
  if (fn) {
    const index = Number(fn[1])
    if (index >= 1 && index <= 24) return { vk: 0x6F + index, name: key }
  }
  if (code === 'ScrollLock') return { vk: 0x91, name: 'scroll-lock' }
  if (code === 'Pause') return { vk: 0x13, name: 'pause' }
  if (code === 'Insert') return { vk: 0x2D, name: 'insert' }
  if (code === 'Home') return { vk: 0x24, name: 'home' }
  if (code === 'End') return { vk: 0x23, name: 'end' }
  if (code === 'PageUp') return { vk: 0x21, name: 'page-up' }
  if (code === 'PageDown') return { vk: 0x22, name: 'page-down' }
  // 单个可打印字符走 ASCII 大写码
  if (key.length === 1) {
    const ascii = key.toUpperCase().charCodeAt(0)
    if (ascii >= 0x30 && ascii <= 0x5A) return { vk: ascii, name: key.toUpperCase() }
  }
  return undefined
}

function HotkeyPicker({ t }) {
  const [, bump] = useState(0)
  const [capturing, setCapturing] = useState(false)
  useEffect(() => {
    const listener = () => bump((n) => n + 1)
    hotkeyListeners.add(listener)
    void refreshHotkey()
    return () => { hotkeyListeners.delete(listener) }
  }, [])
  useEffect(() => {
    if (!capturing) return
    const onKeyDown = (event) => {
      event.preventDefault()
      event.stopPropagation()          // 别让按键触发页面其他快捷键
      if (event.key === 'Escape') { setCapturing(false); return }
      const binding = vkFromEvent(event)
      if (!binding) return             // 不支持的键，继续等
      void applyHotkey(binding.vk, binding.name)
      setCapturing(false)
    }
    window.addEventListener('keydown', onKeyDown, true)   // capture 阶段，先于页面处理
    return () => window.removeEventListener('keydown', onKeyDown, true)
  }, [capturing])
  const label = capturing ? t('hotkeyPress') : `${t('hotkeyLabel')}${hotkeyBinding.name}`
  return h('button', {
    type: 'button',
    onClick: () => setCapturing(!capturing),
    title: capturing ? t('hotkeyPressHint') : t('hotkeyHint'),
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

// 注册到输入框下方
ctx.slots.inject('conversation.composer.dock', () => ctx.slots.register({
  name: 'conversation.composer.dock', id: 'hotkey-picker', order: 41, locale: NS,
}, HotkeyPicker))
```

文案：

```js
hotkeyLabel: '热键：', hotkeyPress: '请按键…',
hotkeyHint: '点击后按下任意键，设为语音输入热键', hotkeyPressHint: '按下想用的键（Esc 取消）',
```

#### 4.10.4 常用 VK 码速查

| 键 | VK |
|---|---|
| 左 Ctrl / 右 Ctrl | `0xA2` / `0xA3` |
| 左 Alt / 右 Alt | `0xA4` / `0xA5` |
| 左 Shift / 右 Shift | `0xA0` / `0xA1` |
| F1–F24 | `0x70`–`0x87` |
| ScrollLock / Pause / Insert | `0x91` / `0x13` / `0x2D` |
| Home / End / PageUp / PageDown | `0x24` / `0x23` / `0x21` / `0x22` |
| 字母 A–Z | ASCII 大写，如 A=`0x41` |
| 数字 0–9 | ASCII，如 0=`0x30` |

> **左右修饰键用 `event.key` + `event.location` 区分**（`location` 1=左 2=右）；
> `event.code` 在部分键盘上可能为空，不可单独依赖（最终拾取器实现见 §5.8）。
>
> **不建议绑定左 Ctrl / 左 Alt / 左 Shift**：会干扰所有常用快捷键。右 Ctrl、右 Alt、F 键、ScrollLock 是安全选择。

#### 4.10.5 必须屏蔽"设定热键的那一次按键"（关键）

这是最容易漏掉、且症状最迷惑人的一环。

**现象**：点选择器 → 按右 Ctrl 设定 → 设定成功了，但浮窗弹出一条红色错误「没有识别到语音，未发送」，之后就再也没正常出过浮窗。

**原因**：你按下右 Ctrl 的那一次，**同时被两方看到了**：

1. 页面的 `keydown` 监听 → 正常完成绑定 ✅
2. **监听进程的 `GetAsyncKeyState` 轮询** → 也检测到一次按下/松开 → 页面收到 `down`/`up` → 触发了一次真实录音

但那次录音期间你并没有说话（你只是在设定按键），所以最终识别为空，报"没有识别到语音"。这个错误占据了浮窗，看起来就像"功能坏了"。

**修复**：在设定期间和之后的短暂宽限期内，**丢弃所有热键事件**。

```js
/** 选择器正在等待按键。 */
let hotkeyCapturing = false
/** 设定完成的时间戳：松手事件可能还在路上。 */
let hotkeyCaptureEndedAt = 0
/** 宽限期，覆盖一次按键的按下+松开。 */
const HOTKEY_CAPTURE_GRACE_MS = 800
```

在 SSE 消息处理的最前面加拦截（**必须在取 target 之前**）：

```js
source.onmessage = (message) => {
  let event
  try { event = JSON.parse(message.data) } catch { return }

  // 设定热键期间，那一次按键同时是旧热键的真实按下。
  // 若照常处理会启动一次无人说话的录音，留下一条错误。
  //
  // 判断必须有界：标志一旦卡住就再也不会放行，热键会永久静默失效。
  const capturingNow = hotkeyCapturing
    && Date.now() - hotkeyCaptureEndedAt <= HOTKEY_CAPTURE_GRACE_MS
  const inGrace = Date.now() - hotkeyCaptureEndedAt < HOTKEY_CAPTURE_GRACE_MS
  if (capturingNow || inGrace) {
    console.log('[hotkey] ignoring', event.kind, 'while capturing a new key')
    return
  }

  const target = getTarget()
  // ……原有处理……
}
```

选择器里两个出口都要打时间戳：

```js
const onKeyDown = (event) => {
  event.preventDefault()
  event.stopPropagation()
  if (event.key === 'Escape') {
    setCapturing(false)
    hotkeyCapturing = false
    hotkeyCaptureEndedAt = Date.now()     // Esc 取消也要计入
    return
  }
  const binding = vkFromEvent(event)
  // 不支持的键：面板继续等，但必须推进时间戳。
  // 只 return 而不处理会让 hotkeyCapturing 一直为 true，热键从此全部被吞。
  if (!binding) {
    hotkeyCaptureEndedAt = Date.now()
    return
  }
  void applyHotkey(binding.vk, binding.name)
  setCapturing(false)
  hotkeyCapturing = false
  hotkeyCaptureEndedAt = Date.now()     // 吞掉这次按下的回声
}

// 组件在捕获中途卸载时，也必须复位，否则标志永远停在被设置的那一刻。
useEffect(() => {
  if (!capturing) return
  const onKeyDown = /* 如上 */
  window.addEventListener('keydown', onKeyDown, true)
  return () => {
    window.removeEventListener('keydown', onKeyDown, true)
    hotkeyCapturing = false          // ← 关键
  }
}, [capturing])
```

> **为什么宽限期要 800ms**：监听进程 20ms 一轮询，`keydown` 到 `keyup` 通常 100–200ms。800ms 足以覆盖一次完整的按下松开，又不会误吞用户紧接着的正式使用。
>
> **为什么用模块级变量而不是 state**：SSE 的 `onmessage` 闭包在 `connectHotkey` 建立时就固定了，读不到后续渲染的 state；模块级变量才能让回调看到最新值。

**验证方法**：设定完热键后，浮窗应保持隐藏（不是红色报错）；紧接着按住同一个键说话，浮窗应正常出现并显示识别文字。

#### 4.10.5.1 最容易复发的陷阱：捕获标志卡死导致热键永久静默失效

这是实测中真实发生过、而且**极难从现象定位**的 bug。单独列出。

**现象**：设过一次热键之后，再按热键时右下角浮窗**完全不出现**，也没有任何报错。看起来像"热键功能整体坏了"，但：

- 监听进程在跑 ✅
- SSE 正常推送 `down`/`up` ✅
- `/dsh-hotkey/overlay` 路由返回 204 ✅
- 浮窗进程正常（手动 POST 能显示）✅

**只有页面不响应。**

**根因**：`hotkeyCapturing` 这个模块级标志卡在 `true`，于是 SSE 回调里第一道拦截把所有事件都 `return` 掉了，而且**没有任何可见反馈**。

三条会卡住的路径：

| 路径 | 代码 | 后果 |
|---|---|---|
| 按到不支持的键 | `if (!binding) return` | 直接返回，标志不复位 |
| 捕获中途组件卸载 | 清理函数只移除监听 | 标志停在 `true` |
| 标志与时间戳不同步 | `hotkeyCapturing \|\| 时间差 < 800` | 只要标志是 true，时间戳再旧也拦 |

**修复三件套**（缺一就会复发）：

```js
// 1) 不支持的键：不复位标志（面板继续等），但推进时间戳
const binding = vkFromEvent(event)
if (!binding) {
  hotkeyCaptureEndedAt = Date.now()
  return
}

// 2) 卸载清理时复位
return () => {
  window.removeEventListener('keydown', onKeyDown, true)
  hotkeyCapturing = false        // ← 必须有
}

// 3) 拦截改为「有界」：标志卡住时，超过宽限期自动放行
const capturingNow = hotkeyCapturing
  && Date.now() - hotkeyCaptureEndedAt <= HOTKEY_CAPTURE_GRACE_MS
const inGrace = Date.now() - hotkeyCaptureEndedAt < HOTKEY_CAPTURE_GRACE_MS
if (capturingNow || inGrace) return
```

> **设计原则**：任何"静默丢弃事件"的分支，判断条件里都必须带时间上界。只靠一个布尔标志，一旦某条路径忘了复位，功能就永久失效且无法自查。

**排查顺序**（由外向内，每步都能独立验证）：

```js
// 步骤 1：链路是否通（不依赖页面）
// 订阅 SSE 并模拟按键，应收到 down/up
const req = http.get({ host:'127.0.0.1', port: PORT, path:'/dsh-hotkey/events' }, res => {
  res.setEncoding('utf8')
  res.on('data', c => { if (c.includes('data:')) console.log(c.trim()) })
})
// 用 keybd_event 模拟右 Ctrl 按下/松开

// 步骤 2：浮窗进程是否正常（绕过页面，直接 POST）
//   POST /dsh-hotkey/overlay {visible:true,state:'测试',lines:['测试']}
//   屏幕右下角应立即出现深色小窗

// 步骤 3：页面是否收到事件（唯一需要看控制台的一步）
//   F12 → Console，按热键应看到：
//     [hotkey] SSE connected
//     [hotkey] event down target? true
//   若看到 [hotkey] ignoring ... while capturing a new key
//   → 就是这个标志卡住了
```

**三步结论判定**：

| 步骤 1 | 步骤 2 | 步骤 3 | 结论 |
|---|---|---|---|
| ✅ 收到 | ✅ 显示 | ❌ 无日志 | EventSource 没连上，查路由/鉴权 |
| ✅ 收到 | ✅ 显示 | 有 `ignoring` | **捕获标志卡死**（本文这一节） |
| ✅ 收到 | ✅ 显示 | `target? false` | 没有活跃输入框，`hotkeyTarget` 未设置 |
| ❌ 收不到 | ✅ 显示 | — | 监听进程或 Host 广播问题 |

#### 4.10.6 验证换键是否真的生效

```powershell
# 1. 读当前键
Invoke-WebRequest -Uri 'http://127.0.0.1:<端口>/dsh-hotkey/hotkey' -UseBasicParsing | Select-Object -Expand Content

# 2. 切换成 F9（VK 0x78 = 120）
Invoke-WebRequest -Uri 'http://127.0.0.1:<端口>/dsh-hotkey/hotkey' -Method POST `
  -Body '{"vk":120,"name":"F9"}' -ContentType 'application/json' -UseBasicParsing

# 3. 再读一次，应返回 {"vk":120,"name":"F9"}
```

然后用验证脚本（见 §8.3）模拟按 **F9**，应收到 `down`/`up`。实测结果：

```
SSE: 200
pressing F9 (VK 0x78) for 800ms...
data: {"kind":"down","time":...}
data: {"heldMs":812,"time":...,"kind":"up"}
HOTKEY_SWITCH_OK: F9 now triggers dictation
```

**全程没有重启任何进程**，这就是文件轮询方案的价值。

## 5. 组合键与热键持久化

> 本章是对第 4 章"单一按键 + 固定默认值"的升级：支持 **修饰键 + 主键** 组合
> （示例：Shift+Space），并让用户选择的热键**跨 DSH 重启记忆**。

### 5.1 需求与问题

**需求**：把热键从"右 Ctrl 单键"改成"Shift + 空格"组合键，且重启 DSH 后仍然生效。

**两个原始缺陷**：

| 缺陷 | 代码位置 | 后果 |
|---|---|---|
| 启动时无条件用配置默认值覆盖 | `hotkey.js` `writeHotkey(vk, hotkeyName)` | 保存过的热键没被读取，永远回到默认 |
| 卸载时删除持久化文件 | `hotkey.js` disposer 里 `rmSync(hotkeyPath)` | 用户选择被抹掉 |
| 只支持单键 | 监听脚本只轮询一个 VK | 无法表达组合键 |

### 5.2 持久化文件格式（唯一真相源）

`<profileDir>\.hotkey-overlay\hotkey.json`：

```json
{"vk":32,"name":"shift+space","mods":[160,161]}
```

- `vk`：主键虚拟键码（32 = 空格）
- `mods`：必须**同时按住其中之一**的修饰键 VK 列表（160 = 左 Shift，161 = 右 Shift）。
  空数组或缺省 = 单键。
- `name`：仅用于界面展示。

> 之所以用数组而不是单个值：让左右 Shift 都能触发，不强迫用户按哪一侧。

常用 VK：空格 `0x20`、Tab `0x09`、Enter `0x0D`、F9 `0x78`、
左/右 Shift `0xA0/0xA1`、左/右 Ctrl `0xA2/0xA3`、左/右 Alt `0xA4/0xA5`。

### 5.3 监听脚本改造（`hotkey-listener.ps1`）

三处关键改动：

1）读取修饰键（环境变量 + 文件热更新）：

```powershell
$script:MODS = @()
try {
  $rawMods = [Environment]::GetEnvironmentVariable('DSH_HOTKEY_MODS')
  if ($rawMods) {
    $script:MODS = @($rawMods.Split(',') | Where-Object { $_ -ne '' } | ForEach-Object { [int]$_ })
  }
} catch { }
```

2）文件热更新时把 `mods` 一起比对（任一变化都要重置按键状态）：

```powershell
$nextMods = @()
if ($parsed.mods) { foreach ($m in $parsed.mods) { if (($m -is [int]) -or ($m -is [long])) { $nextMods += [int]$m } } }
$modsChanged = (($nextMods -join ',') -ne ($script:MODS -join ','))
if ($next -gt 0 -and (($next -ne $script:VK) -or $modsChanged)) {
  $script:VK = $next
  $script:MODS = $nextMods
  $script:wasDown = $false
  $script:wasEsc = $false
}
```

3）主循环判定"主键按下 **且** 至少一个修饰键按下"：

```powershell
$mainDown = (([DshHotkey.Native]::GetAsyncKeyState($VK) -band 0x8000) -ne 0)
$modDown = $true
if ($script:MODS.Count -gt 0) {
  $modDown = $false
  foreach ($m in $script:MODS) {
    if (([DshHotkey.Native]::GetAsyncKeyState($m) -band 0x8000) -ne 0) { $modDown = $true; break }
  }
}
$isDown = ($mainDown -and $modDown)
```

> 为什么不能用 `RegisterHotKey`：它只报"按下"事件，热键听写需要"按住时长"，
> 所以必须用 `GetAsyncKeyState` 轮询（与第 3 章一致）。

### 5.4 Host 桥接改造（`hotkey.js`）

1）启动时优先读持久化文件：

```js
let initialVk = vk
let initialName = hotkeyName
let initialMods = Array.isArray(options.mods) ? options.mods : []
try {
  const saved = JSON.parse(readFileSync(hotkeyPath, 'utf8').replace(/^\uFEFF/, ''))
  if (Number.isInteger(saved.vk) && saved.vk >= 1 && saved.vk <= 255) {
    initialVk = saved.vk
    if (typeof saved.name === 'string' && saved.name) initialName = saved.name
    if (Array.isArray(saved.mods)) initialMods = saved.mods.filter((m) => Number.isInteger(m) && m >= 1 && m <= 255)
  }
} catch { /* 首次运行，用配置默认值 */ }
```

2）写入时带上 `mods`：

```js
function writeHotkey(vkCode, name, mods = currentMods) {
  currentVk = vkCode; currentName = name
  currentMods = Array.isArray(mods) ? mods : []
  const temp = `${hotkeyPath}.tmp`
  writeFileSync(temp, '\uFEFF' + JSON.stringify({ vk: vkCode, name, mods: currentMods }), 'utf8')
  renameSync(temp, hotkeyPath)
}
```

3）spawn listener 时传修饰键：

```js
env: {
  ...process.env,
  DSH_HOTKEY_VK: String(initialVk),
  DSH_HOTKEY_MODS: (initialMods || []).join(','),
  DSH_HOTKEY_FILE: hotkeyPath,
}
```

4）HTTP 接口：`GET` 返回 `{vk,name,mods}`；`POST` 接受 `mods` 数组并校验 1..255。

5）**disposer 不删除 `hotkey.json`**（只删瞬态的 `overlay-state.json`）：

```js
try { rmSync(statePath, { force: true }) } catch {}
// hotkey.json 故意保留：它是跨重启记忆的用户选择
```

### 5.5 页面端改造（`client.js`）

1）按键映射补充"第二键"常用键（空格 / Tab / Enter / 方向键等）：

```js
if (code === 'Space') return { vk: 0x20, name: 'space' }
if (code === 'Tab') return { vk: 0x09, name: 'tab' }
if (code === 'Enter') return { vk: 0x0D, name: 'enter' }
```

2）拾取器支持组合键：**完整实现见 §5.8**（修饰键用 `key`+`location` 判定、
`heldMods` 记录按住集合、单修饰键先挂起等）。

3）`refreshHotkey` / `applyHotkey` 带上 `mods` 字段。

### 5.6 配置层（`index.js`）

`HOTKEYS` 从"名字→VK"改为"名字→{vk, mods}"，并新增组合键预设：

```js
const HOTKEYS = {
  'right-ctrl': { vk: 0xA3, mods: [] },
  'right-alt':  { vk: 0xA5, mods: [] },
  f9:           { vk: 0x78, mods: [] },
  f10:          { vk: 0x79, mods: [] },
  'shift+space': { vk: 0x20, mods: [0xA0, 0xA1] },
}
...
const binding = HOTKEYS[String(options.hotkey)] ?? DEFAULT_BINDING
dispose = mountHotkeyBridge(ctx, { vk: binding.vk, mods: binding.mods, hotkeyName: String(options.hotkey), ... })
```

`cordis.patch.yml`：

```yaml
- id: local-tts
  config:
    hotkey: shift+space
```

### 5.7 验证方法（不用真人按键）

用 `keybd_event` 注入合成按键，同时订阅 SSE 观察事件：

```powershell
Add-Type -Namespace I -Name K -MemberDefinition @"
[DllImport("user32.dll")] public static extern void keybd_event(byte bVk, byte bScan, uint dwFlags, UIntPtr dwExtraInfo);
"@
[I.K]::keybd_event(0xA0,0,0,[UIntPtr]::Zero)   # 左 Shift 按下
Start-Sleep -Milliseconds 150
[I.K]::keybd_event(0x20,0,0,[UIntPtr]::Zero)   # 空格按下
Start-Sleep -Milliseconds 1200
[I.K]::keybd_event(0x20,0,2,[UIntPtr]::Zero)   # 空格松开
[I.K]::keybd_event(0xA0,0,2,[UIntPtr]::Zero)   # Shift 松开
```

同时另一进程订阅 `GET /dsh-hotkey/events`，应看到：

```
: connected
data: {"kind":"down","time":...}
data: {"heldMs":1188,"time":...,"kind":"up"}
```

**反向用例**：只注入空格（不按 Shift），必须**没有任何事件**——验证组合键不会误触发。

### 5.8 拾取器识别按键的最终实现

拾取逻辑集中在 `client.js` 的 `HotkeyPicker` 组件。要点：

**1. 修饰键用 `key` + `location` 判定，不看 `code`**

部分键盘在按 Shift 时 `event.code` 为空字符串，用 `code` 判断会落进通用兜底，
再叠加 `event.shiftKey` 得到 `shift+shift`。改为：

```js
const modifierInfo = (event) => {
  const right = (event.location || 0) === 2
  switch (event.key) {
    case 'Shift':   return { vk: right ? 0xA1 : 0xA0, name: right ? 'right-shift' : 'left-shift' }
    case 'Control': return { vk: right ? 0xA3 : 0xA2, name: right ? 'right-ctrl' : 'left-ctrl' }
    case 'Alt':     return { vk: right ? 0xA5 : 0xA4, name: right ? 'right-alt' : 'left-alt' }
    case 'Meta':    return { vk: right ? 0x5C : 0x5B, name: right ? 'right-win' : 'left-win' }
    default: return null
  }
}
```

**2. 组合键前缀来自自维护的按住集合 `heldMods`**

不用 `event.shiftKey`（按 Shift 本身时它也恒为 true）：

```js
const mods = [...heldMods.keys()].filter((vk) => vk !== binding.vk)
const parts = [...new Set(mods.map((vk) => heldMods.get(vk).replace(/^(left|right)-/, '')))]
let name = parts.length ? `${parts.join('+')}+${binding.name}` : binding.name
```

**3. 单个修饰键先挂起**

按下修饰键只记入 `heldMods`，等第二键（组合）或它自己的 keyup（单独绑定）：

```js
const mod = modifierInfo(event)
if (mod) { heldMods.set(mod.vk, mod.name); pendingModifier = mod; return }
...
const onKeyUp = (event) => {
  const mod = modifierInfo(event)
  if (!mod) return
  heldMods.delete(mod.vk)
  if (!pendingModifier || pendingModifier.vk !== mod.vk) return
  pendingModifier = null
  finish(mod.vk, mod.name, [])
}
```

**4. 兜底与提示**

`vkFromEvent` 末尾用 `event.keyCode` 兜底（不认识 `code` 的键也能绑），
真识别不了的键在浮窗提示「这个键无法识别，请换一个键」，不再静默忽略。

**5. Copilot 键（Win+Shift+F23）显示成 `copilot`**

现代笔记本的 Copilot 键由 Windows 定义为同时发送 Win+Shift+F23，
是一个物理键但系统层面是组合键：

```js
if (binding.vk === 0x86 && mods.includes(0x5B) && mods.includes(0xA0)) {
  name = 'copilot'
}
```

绑定数据仍为 `{"vk":134,"name":"copilot","mods":[91,160]}`，
监听脚本按"F23 且 Win 且 Shift 同时按住"判定，工作正常。

**6. 调试方法**

拾取时客户端把 `CAP code=... key=... loc=... shift=... kc=...`
写入 `.hotkey-overlay\overlay-state.json`，直接读该文件即可看到浏览器真实上报。

**验证要点**

- 右 Shift 单独按 → `right-shift`；左 Shift → `left-shift`，两者互不触发
- 菜单键 → 具体键名或提示不支持
- 组合键 Shift+空格 → `shift+space`，单独空格不触发
- Copilot 键 → `copilot`

### 5.9 排查要点

| 现象 | 原因 | 处理 |
|---|---|---|
| 合成按键完全没事件 | PowerShell `-Command` 里 `Add-Type` 引号转义失败 | 改成写 `.ps1` 文件再 `-File` 执行 |
| 单键正常、组合键不触发 | listener 没读到 `mods`（旧进程） | 重载插件，确认 `hotkey.json` 有 `mods` |
| 重启后热键变回默认 | 启动时被配置覆盖 / 文件被删 | 见 5.4 的读取与保留 |
| 多个 listener 抢按键 | mutex 被僵尸进程占用 | 按命令行清理 `hotkey-listener\.ps1` 的进程 |
| 修改 client.js 后无效 | 页面未加载新前端 | Ctrl+R 刷新（Host 侧改动不用刷新） |

### 5.10 已知代价

- **Shift+空格 会向当前焦点应用输入一个空格**（`keybd_event` 与真实按键一样会产生字符）。
  若不希望，改用 F9 / 右 Alt 这类不产生字符的键，或接受这个副作用。
- 组合键判定基于轮询（20 ms），极快的"先松修饰键再松主键"会被判为一次抬手，
  属于可接受的边界情况。

## 6. bundle 文件与安装

### 6.1 目录

```
your-voice-input-bundle/
├── package.json
├── cordis.patch.yml
├── index.js          # Host 端（本功能为空实现）
└── client.js         # 上面写的全部客户端代码
```

### 6.2 package.json

```json
{
  "name": "@your/local-voice-input",
  "version": "1.0.0",
  "private": true,
  "type": "module",
  "engines": { "dsh": "^0.3.0-rc.1" },
  "exports": {
    ".": "./index.js",
    "./client": "./client.js"
  },
  "files": [
    "index.js", "client.js", "hotkey.js",
    "hotkey-listener.ps1", "hotkey-overlay.ps1",
    "cordis.patch.yml"
  ],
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

要点：
- `exports` 必须同时暴露 `.` 和 `./client`；
- `dsh.client` 声明这是 Web 客户端插件；

### 6.3 index.js

```js
export function apply(ctx) {}
```

### 6.4 cordis.patch.yml

本功能不改动 Host 插件树，只需插入自己的客户端插件：

```yaml
- insert:
    - id: local-voice-input
      name: '@your/local-voice-input'
```

### 6.5 安装

把目录放到任意位置，然后在 profile 的 `package.json` 里用 `file:` 链接进 `bundles` 或对应依赖字段，或直接用 `plugin_manager` 的 `install_bundle`（`action: install_bundle`，`target` 传安装规格）。

装好后用 `plugin_manager`（`action: set_plugin`，`enabled: true`）启用。返回值里 `application: applied` 表示已生效。

> **刷新页面才会加载客户端代码**。改完 `client.js` 后需要刷新（`Ctrl+R`）或重启 DSH。

### 6.6 首次安装的注意事项

1. **`.ps1` 文件必须保存为 UTF-8 with BOM**。用 `Set-Content -Encoding UTF8`（PS5.1 会加 BOM）或在编辑器里选 "UTF-8 with BOM"。否则脚本里的中文全变问号。
2. 安装后用 `plugin_manager`（`action: set_plugin`，`enabled: true`）启用，返回 `application: applied` 即生效。
3. **改了 `client.js` 必须刷新页面**（`Ctrl+R`）才生效。
4. **改了 `index.js` / `hotkey.js` / `.ps1` 必须重载插件**：先 `enabled: false`（`changed: true`），再 `enabled: true`。直接 `enabled: true` 若返回 `changed: false`，说明**没有真正重载**，旧进程仍在跑。

## 7. 故障排查

### 7.1 问题全貌

浮窗消失实际是**两个独立缺陷**叠加，所以修了还会复现：

| # | 缺陷 | 表现 | 修复方式 |
|---|---|---|---|
| 1 | 旧进程清不掉，overlay 重复 | 多进程抢一个窗口，状态停在 visible:false | hotkey.js 改按命令行清理 |
| 2 | **插件双副本**（最终根因） | 改工作区代码无效，DSH 加载的还是旧副本 | 重建 junction 指向工作区 |

### 7.2 缺陷 1：旧进程清理逻辑失效

#### 7.2.1 根因

原代码（`bundles/local-tts-bundle/hotkey.js`）用窗口标题匹配：

```js
execFileSync('taskkill', ['/F', '/FI', `WINDOWTITLE eq *${scriptName}*`])
```

`WINDOWTITLE` 匹配窗口标题。两个 PowerShell 进程是隐藏启动的
（`windowsHide: true`），窗口标题不是脚本名，**永远匹配不到**，旧实例杀不掉。

复现时进程累计情况：

```
PID 19132 [overlay]  10:14:11 启动
PID 18956 [overlay]  14:07:46 启动   ← 重复
PID 1224  [listener] 14:08:21 启动
PID 18220 [overlay]  14:08:21 启动
PID 17588 [overlay]  14:08:26 启动   ← 又重复
```

多个 overlay 抢同一个窗口，`ShowWindow` 互相覆盖，状态停在
`{"visible": false}`，窗口不可见。

#### 7.2.2 修复

改成按命令行匹配：

```js
for (const scriptName of ['hotkey-listener.ps1', 'hotkey-overlay.ps1']) {
  try {
    const out = execFileSync('powershell', [
      '-NoProfile', '-NonInteractive', '-Command',
      `Get-CimInstance Win32_Process -Filter "Name='powershell.exe'" | ` +
      `Where-Object { $_.CommandLine -like '*${scriptName}*' } | ` +
      `ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }`,
    ], { encoding: 'utf8', windowsHide: true, stdio: ['ignore', 'pipe', 'ignore'] })
    if (out && out.trim()) ctx.logger?.info?.(`hotkey: cleared previous ${scriptName}`)
  } catch {
    // Nothing matched, which is the normal case.
  }
}
```

### 7.3 缺陷 2：插件双副本（最终根因）

#### 7.3.1 根因

Profile 里的插件通过 **junction（目录链接）** 加载：

```
C:\Users\Admin\.dsh\profiles\desktop\node_modules\@local\dsh-local-tts-bundle
   --> C:\Users\Admin\Documents\deepseek-harness\default-workspace\local-tts-bundle
```

**而代码修改都在工作区另一份：**

```
C:\Users\Admin\Downloads\dsh\bundles\local-tts-bundle
```

两份文件逐渐分叉：

| 文件 | 工作区 | 默认工作区（实际加载） | 状态 |
|---|---|---|---|
| `index.js` | 12021 字节 | 11877 字节 | 旧 |
| `hotkey.js` | 13781 | 13435 | 旧（没有修复 1） |
| `gpt-sovits-provider.js` | 4503 | 3987 | 旧（没有多音色） |

后果：

1. 之前 hotkey 的修复改了工作区 → **插件实际加载的旧副本里没有修复**，
   所以浮窗问题反复出现
2. 多音色改造同样只改了工作区 → DSH 里看不到新音色

#### 7.3.2 修复

把 junction 改为指向工作区，**单一真相源**：

```powershell
# 删除旧 junction（只删链接，不删目标）
cmd /c rmdir "C:\Users\Admin\.dsh\profiles\desktop\node_modules\@local\dsh-local-tts-bundle"

# 指向工作区
cmd /c mklink /J "C:\Users\Admin\.dsh\profiles\desktop\node_modules\@local\dsh-local-tts-bundle" `
  "C:\Users\Admin\Downloads\dsh\bundles\local-tts-bundle"
```

旧的默认工作区目录已备份为：
`C:\Users\Admin\Documents\deepseek-harness\default-workspace\local-tts-bundle.bak-20261216-1625`

修复后插件进程的脚本路径确认指向工作区：

```
PID 16588 [listener] 脚本: ...\Downloads\dsh\bundles\local-tts-bundle\hotkey-listener.ps1
PID 9800  [overlay]  脚本: ...\Downloads\dsh\bundles\local-tts-bundle\hotkey-overlay.ps1
```

### 7.4 插件重载后浮窗失效（SSE 不会自动重连）

#### 7.4.1 插件重载后浮窗失效（已彻底修复）

**现象**：`plugin_manager` 禁用再启用插件（或改动 client.js）后，
按右 Ctrl 没反应，`overlay-state.json` 一直停在 `visible:false`。
必须刷新页面才恢复——这个问题反复出现了很多次。

**根因（第三层）**：`EventSource` 的自动重连**不覆盖 HTTP 错误**。

插件重载的瞬间 Host 会把路由注销（`server.unregister`），并主动
`res.end()` 断开已有的 SSE 连接。此时浏览器按延迟重连，恰好撞上路由
注销的空窗期，服务端返回 **404**。

按 HTML 规范，`EventSource` 收到非 200 响应会 **fail the connection**——
这是**永久性失败，不会重连**。原代码只写了：

```js
source.onerror = () => { console.warn('[hotkey] SSE error; browser will retry') }
```

那句"browser will retry"是错的，所以连接死掉后再没有任何机制把它救回来。

**修复**：`client.js` 改为自己管理重连，不依赖浏览器的默认行为：

```js
function schedule() {
  if (stopped || retryTimer) return
  retryTimer = window.setTimeout(() => { retryTimer = 0; open() }, 1500)
}

function open() {
  if (stopped) return
  try { source?.close() } catch {}
  try { source = new EventSource('/dsh-hotkey/events') }
  catch (error) { schedule(); return }
  hotkeySource = source
  source.onopen = () => console.log('[hotkey] SSE connected')
  source.onerror = () => {
    // 关键：先 close，否则失败后的 EventSource 会一直闲置
    try { source?.close() } catch {}
    schedule()
  }
  source.onmessage = (message) => onHotkeyEvent(message)
}

open()
```

这样重连会**每 1.5 秒重试直到成功**，跨过插件重载的空窗期。
副作用：以后改 client.js 仍需要刷新一次（新代码要加载进页面），
但**改 Host 侧代码、重载插件不再需要刷新**。

#### 7.4.2 页面是否真的收到了 SSE 的判定方法

写一个脚本订阅 `/dsh-hotkey/events` 并同时模拟按键，看能否收到
`{"kind":"down"}` / `{"kind":"up"}`：

- 能收到 → Host 侧链路正常，问题在**页面没消费**（多半是没刷新）
- 收不到 → listener 或路由有问题

### 7.5 排查要点（下次直接用）

#### 7.5.1 确认插件实际加载的是哪份

```powershell
# 看 junction
$link = Get-Item 'C:\Users\Admin\.dsh\profiles\desktop\node_modules\@local\dsh-local-tts-bundle' -Force
$link.Target

# 看运行中进程的脚本路径
Get-CimInstance Win32_Process -Filter "Name='powershell.exe'" |
  Where-Object { $_.CommandLine -match 'hotkey-overlay\.ps1|hotkey-listener\.ps1' } |
  ForEach-Object { $_.CommandLine }
```

**这一步必须先做**：如果进程脚本路径不是工作区，改哪个文件都是白费。

#### 7.5.2 判断浮窗是否真的在运行

```powershell
Get-Content 'C:\Users\Admin\.dsh\profiles\desktop\.hotkey-overlay\overlay-state.json'
```

- `visible: true` → 窗口已显示
- `visible: false` → 被隐藏或没启动
- `lines` → 最近识别到的文本

#### 7.5.3 模拟按键排查

在保留 overlay、停掉 listener 的前提下，可以单独跑：

```powershell
$env:DSH_HOTKEY_VK='163'
powershell -File '...\hotkey-listener.ps1'
```

正常输出三行：

```json
{"kind":"ready","time":...}
{"kind":"down","time":...}
{"kind":"up","time":..., "heldMs":498}
```

#### 7.5.4 清理进程的坑

用 `CommandLine -match 'hotkey-overlay'` 会把自己的清理命令也匹配进去，
导致自杀。**必须用 `hotkey-overlay\.ps1`**（带 `.ps1` 后缀+转义点）。

#### 7.5.5 两个进程的职责

| 进程 | 脚本 | 作用 |
|---|---|---|
| listener | `hotkey-listener.ps1` | 轮询右 Ctrl 状态，输出事件 JSON |
| overlay | `hotkey-overlay.ps1` | 持有 WinForms 无边框置顶窗口 |

必须各 1 个，多了互相干扰。

### 7.6 排查清单

按现象查，这是实际踩过的顺序。

| 现象 | 可能原因 | 处理 |
|---|---|---|
| 按热键毫无反应 | 监听进程没起来 | 查进程 `powershell.exe` 命令行是否含 `hotkey-listener`；查插件日志 |
| 监听在跑但页面没反应 | **`webServer` 未就绪导致路由没注册** | 访问 `/dsh-hotkey/overlay` 应返回 204；404/405 说明没注册 |
| 重启 DSH 后彻底失灵 | 同上（旧路由绑在已失效的端口） | 先禁用再启用插件；确认代码有 webServer 重试逻辑 |
| 浮窗不出现 | **`windowsHide: true` 把 WinForms 窗口也隐藏了** | 改为 `windowsHide: false` + `-WindowStyle Hidden` |
| 浮窗有进程无窗口 | 用 `Show()`/`Hide()` 销毁了句柄 | 改用 `Opacity` + 移出屏幕 |
| 浮窗文字是问号 | 状态文件无 BOM 或脚本用 ANSI 读取 | Host 写文件加 `\uFEFF`；脚本用显式 UTF8 读 |
| 一次按键触发两次 | 有重复监听进程 | 互斥锁 + spawn 前 `taskkill` 清理 |
| 松开不发送、状态卡住 | `endDictation()` 等不到返回 | 加 `Promise.race` 超时（8 秒） |
| Esc 后台无效 | Esc 只在页面监听 | 改为监听脚本用 `GetAsyncKeyState(VK_ESCAPE)` |
| Esc 只清掉最后一句 | 用光标算术删除 | 改为记录草稿快照 + `setDraft` 整体恢复 |
| 气泡只显示一句、旧的被覆盖 | 浮窗只接受 `text` 字段 | 增加 `lines` 数组，Host 路由要**透传**它 |
| 右侧白色滚动条很突兀 | 原生滚动条 | `ScrollBars = 'None'`，用 `ScrollToCaret()` 滚动 |
| 换热键后没反应 | 监听脚本没读文件；或换了键但 `wasDown` 状态未清 | 确认主循环调用了 `Read-HotkeyOverride`；换键时必须 `$script:wasDown = $false` |
| 换热键后变成"按任意键都触发" | 读文件时没判断值是否变化 | 用 `$script:hotkeyMtime` 对比，只在变化时更新 |
| 左右 Ctrl 无法区分 | 用了 `event.key` | 必须用 `event.code`（`ControlLeft` / `ControlRight`） |
| **设定热键后浮窗变红报"没有识别到语音"** | 设定时那一次按键同时触发了录音 | 设定期间与之后 800ms 内丢弃热键事件（§4.10.5） |
| 设定完热键后长时间无反应 | 上一次的空录音错误占着浮窗 | 同上；确认 `hotkeyCapturing` 与宽限期逻辑都在 |
| 插件加载失败 `ERR_MODULE_NOT_FOUND` | import 了从 bundle 解析不到的包 | 移除该 import，用普通对象 |

## 8. 验收清单

逐条做，全部通过才算复现成功。

### 8.1 听写（麦克风按钮）

逐条做，全部通过才算复现成功：

1. `cordis_inspect`（client / Slots / listSubTree / `root: "conversation.input.activity"`）里，你的条目 `priority: -1`、`active: true`。
2. 输入框左侧只有一个麦克风按钮，点击后图标变成停止方块。
3. 说一句话 → 停顿约 1 秒 → 文字定稿出现在输入框，光标在末尾。
4. 连续说 3 句 → 三句依次追加，**互不覆盖**。
5. 说话中途手动输入文字 → 后续识别从新光标处继续，不破坏已有内容。
6. 再点按钮 → 最后一句也被识别，状态回 idle。
7. **断网测试** → 仍能识别（证明离线）。
8. 说一句长句（约 15 秒） → 文字随说话逐步变长、变准，而不是等说完才一次性出现（证明「整句累积重识别」生效）。

### 8.2 热键

逐条做，全过才算复现成功。

1. **进程**：插件启用后有且仅有 1 个 `hotkey-listener` + 1 个 `hotkey-overlay`。
2. **路由**：`POST /dsh-hotkey/overlay` 返回 **204**。
3. **按键链路**：订阅 `GET /dsh-hotkey/events`，模拟按下/松开右 Ctrl，能收到 `down` 和 `up`（含正确的 `heldMs`）。
4. **浮窗显示**：推送可见状态后，屏幕角落出现深色浮窗，中文正常。
5. **后台可用**：切到别的窗口（DSH 失焦），按住右 Ctrl 说话，浮窗照常出现、松开照常发送。
6. **多行滚动**：连续说 4 句话，前 3 句保留在上面，第 4 句在底部刷新；超过窗口高度后自动上滚。
7. **Esc 取消**：按住说话中途按 Esc → 浮窗显示"已取消" → 输入框恢复成按下前的样子（**多句全部清空**）→ 松开不发送。
8. **误触保护**：快速点按右 Ctrl（<0.4 秒）→ 不发送。
9. **朗读联动**：自动朗读进行中按热键 → 朗读停止，开始录音（不会把朗读声录进去）。
10. **无残留**：禁用插件后两个进程都消失，无窗口残留。
11. **热键选择器**：输入框下方出现「⌨ 热键：right-ctrl」按钮；点击后显示"请按键…"，按下 F9 即改为 F9。
12. **热键即时生效**：改绑后立刻按新键应能录音，**全程不重启任何进程**；`GET /dsh-hotkey/hotkey` 返回新值。
13. **旧热键失效**：改绑后按原来的键不应再触发。
14. **设定热键不触发录音**：点选择器 → 按右 Ctrl 设定 → 浮窗**不应**弹出"没有识别到语音"的红色错误。
15. **设定后立即可用**：设定完成马上按住同一个键说话，浮窗正常出现（证明宽限期没有误吞正常使用）。

### 8.3 自动化验证脚本（可选）

另存为 `verify.mjs`，用 Electron 以 Node 模式运行：

```js
// 用当前 DSH 端口替换 PORT
const PORT = 3080
const { spawn } = require('node:child_process')
const http = require('node:http')

const PS = 'C:/Windows/System32/WindowsPowerShell/v1.0/powershell.exe'
const frames = []

const req = http.get({ host: '127.0.0.1', port: PORT, path: '/dsh-hotkey/events' }, (res) => {
  console.log('SSE:', res.statusCode)
  res.setEncoding('utf8')
  let buf = ''
  res.on('data', (c) => {
    buf += c
    let i
    while ((i = buf.indexOf('\n\n')) >= 0) {
      const f = buf.slice(0, i); buf = buf.slice(i + 2)
      if (f.startsWith('data:')) frames.push(f)
    }
  })
})

setTimeout(() => {
  spawn(PS, ['-NoLogo', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-Command', `
Add-Type -Namespace P -Name K -MemberDefinition '[DllImport("user32.dll")] public static extern void keybd_event(byte bVk, byte bScan, uint dwFlags, System.UIntPtr dwExtraInfo);'
[P.K]::keybd_event(0xA3, 0, 0x0001, [System.UIntPtr]::Zero)
Start-Sleep -Milliseconds 800
[P.K]::keybd_event(0xA3, 0, 0x0003, [System.UIntPtr]::Zero)
`], { windowsHide: true, stdio: 'ignore' })
}, 1200)

setTimeout(() => {
  console.log(frames.join('\n') || '(none)')
  const d = frames.some((f) => f.includes('"down"'))
  const u = frames.some((f) => f.includes('"up"'))
  console.log(d && u ? 'CHAIN_OK' : 'CHAIN_BROKEN')
  req.destroy(); process.exit(0)
}, 5000)
```

运行：

```powershell
$electron = 'C:\Users\<你>\AppData\Local\Programs\DeepSeek Harness\DeepSeek Harness.exe'
$psi = [System.Diagnostics.ProcessStartInfo]::new($electron)
$psi.Arguments = '"C:\path\to\verify.mjs"'
$psi.Environment['ELECTRON_RUN_AS_NODE'] = '1'
$psi.UseShellExecute = $false
$psi.RedirectStandardOutput = $true
$psi.RedirectStandardError = $true
$psi.StandardOutputEncoding = [System.Text.Encoding]::UTF8
$psi.StandardErrorEncoding = [System.Text.Encoding]::UTF8
$p = [System.Diagnostics.Process]::Start($psi)
$err = $p.StandardError.ReadToEndAsync()
$out = $p.StandardOutput.ReadToEnd()
$p.WaitForExit()
[Console]::Out.Write($out); [Console]::Error.Write($err.Result)
```

> 必须用 Electron 的 Node 模式跑，普通 `node` 无法解析 ASAR 内的路径。

## 9. 已知限制（如实说明）

### 9.1 听写

- 这是**整句累积重识别**，不是逐字流式：文字约每 1.2 秒刷新一次，略有滞后。真正的逐字流式需要 sherpa-onnx 的流式识别模型（`OnlineRecognizer` + streaming zipformer），要另建 Host 服务，SenseVoice 的离线识别器做不到。
- 单句上限 20 秒，更长会被强制切段，可能切在句子中间。
- 替换官方按钮后，官方语音输入的设置与服务商选择界面不可用，固定使用 `sensevoice-local`。
- 识别质量取决于模型与麦克风，安静环境、正常语速效果最好。
- 需要麦克风权限；DSH 桌面端（Electron）默认允许本地页面请求。

### 9.2 热键

- **每次按热键会重置浮窗历史**：新一次听写从空记录开始，不会累积上一次的句子。
- **多会话并发**：热键写入的是"最后激活的那个会话"。若在 DSH 后台切换过会话，请确认目标。
- **DSH 完全退出后热键无效**：监听进程随插件启停。若需常驻，得做成独立程序。
- **Esc 只清语音内容**：按下热键前手动输入的文字会保留。如需全清，把 `clearDraft` 改成 `setDraft('')` 即可。
- **仅 Windows**：`GetAsyncKeyState` 与 WinForms 都是 Windows API。macOS/Linux 需另找方案。
- **识别延迟**：受 SenseVoice 与分段策略影响，通常是"说完停顿约 0.9 秒 + 识别时间"后定稿，不是逐字流式。
- **浮窗不可拖动、不可调大小**：位置靠配置项改。

### 9.3 组合键

- **Shift+空格 会向当前焦点应用输入一个空格**（`keybd_event` 与真实按键一样会产生字符）。
  若不希望，改用 F9 / 右 Alt 这类不产生字符的键，或接受这个副作用。
- 组合键判定基于轮询（20 ms），极快的"先松修饰键再松主键"会被判为一次抬手，
  属于可接受的边界情况。

## 10. 相关文件与约定

| 文件 | 作用 |
|---|---|
| `bundles\local-tts-bundle\index.js` | Host 入口（注册 provider / 挂载热键桥） |
| `bundles\local-tts-bundle\hotkey.js` | 进程管理与 HTTP 桥接 |
| `bundles\local-tts-bundle\hotkey-listener.ps1` | 按键监听 |
| `bundles\local-tts-bundle\hotkey-overlay.ps1` | 浮窗渲染 |
| `bundles\local-tts-bundle\client.js` | 页面端：麦克风按钮 / 自动朗读 / 热键联动 |
| `.dsh\profiles\desktop\.hotkey-overlay\hotkey.json` | 当前热键（持久化，唯一真相源） |
| `.dsh\profiles\desktop\.hotkey-overlay\overlay-state.json` | 浮窗实时状态 |

> ⚠️ **重要约定**：所有插件修改只改工作区
> `C:\Users\Admin\Downloads\dsh\bundles\local-tts-bundle\`。
> profile 里的插件目录是 junction，指向这里；改完重启插件即生效，不再有第二份副本。
> 如果改了 `client.js`，需要刷新页面（Ctrl+R）让新前端生效。

