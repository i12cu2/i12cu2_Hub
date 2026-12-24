# 全局热键语音听写 — 实现细节

> 面向要改代码或排查问题的人。普通安装使用看 [README](../README.md)。

---

## 1. 整体架构

```
┌─ PowerShell 监听进程 ────────────┐
│ GetAsyncKeyState 每 20ms 轮询     │
│ 检测 主键按下/松开、Esc            │──stdout JSON 行──┐
└─────────────────────────────────┘                    │
                                                       ▼
                                            ┌─ Host 插件 ─────────┐
┌─ PowerShell 浮窗进程 ────────────┐         │ spawn 两个子进程     │
│ WinForms 无边框置顶窗口           │◀─文件───│ 解析事件             │
│ 监视状态文件，渲染多行文字         │  写入   │ webServer 路由:      │
└─────────────────────────────────┘         │  /dsh-hotkey/events │
                                            │  /dsh-hotkey/overlay│
                                            │  /dsh-hotkey/hotkey │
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

---

## 2. 为什么必须用 PowerShell 做按键监听

| 方案 | 能否满足 |
|---|---|
| 页面 `keydown` 事件 | ❌ DSH 失焦后页面收不到任何按键 |
| Electron `globalShortcut` | ❌ Host 进程 `require('electron')` 不可用 |
| Win32 `RegisterHotKey` | ❌ 只回调"按下"，拿不到"松开" |
| **`GetAsyncKeyState` 轮询** | ✅ 系统级查询，能读到"当前是否按住" |

所以：**起一个常驻 PowerShell，每 20ms 查一次，检测边沿，把事件用 JSON 行写到 stdout。**

---

## 3. 三个路由

| 路由 | 方法 | 用途 |
|---|---|---|
| `/dsh-hotkey/events` | GET (SSE) | 推送 `down` / `up` / `cancel` |
| `/dsh-hotkey/overlay` | POST | 页面写浮窗内容 |
| `/dsh-hotkey/hotkey` | GET / POST | 读/写当前热键绑定 |

**SSE 细节**：

- 连上立即写 `: connected\n\n`，让浏览器触发 `onopen`
- 如果当前键正按着，补发一次 `down`（页面刷新不丢状态）
- 每 15 秒发 `: ping\n\n` 心跳，防后台页面被节流

---

## 4. 必须理解的 8 个 DSH / Windows 机制

### 4.1 `webServer` 可能还没就绪

见 [自动朗读的 DETAIL](../../repo-dsh-read-aloud/docs/DETAIL.md#34-webserver-可能还没就绪)，同样适用。**读一次就放弃 = 路由永远不注册 = 热键事件无人接收。**

### 4.2 子进程不能让控制台窗口挡住浮窗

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

### 4.3 浮窗靠"文件 + 轮询"接收内容，不用 stdin

PowerShell 读 stdin 是**同步阻塞**的（`[Console]::In.Peek()` 会卡死），一旦阻塞，窗口消息循环就停了。

所以：Host 把状态**原子写入 JSON 文件**（写 `.tmp` 再 `rename`），浮窗每 60ms 检查文件 `LastWriteTime` 变化后重绘。

### 4.4 中文编码：必须 BOM + 显式 UTF-8

Windows PowerShell 5.1 会把**无 BOM 的 UTF-8 文件按 ANSI 解码**，中文全变问号。

- Host 写文件加 BOM：`writeFileSync(temp, '\uFEFF' + JSON.stringify(payload), 'utf8')`
- 浮窗脚本显式指定编码并去 BOM：
  ```powershell
  $utf8 = New-Object System.Text.UTF8Encoding($false)
  $raw = [System.IO.File]::ReadAllText($statePath, $utf8)
  $s = ($raw -replace '^\uFEFF', '') | ConvertFrom-Json
  ```
- **`.ps1` 脚本本身也要带 UTF-8 BOM**，否则脚本里的中文字符串乱码

### 4.5 互斥锁与旧进程清理

崩溃或热重载可能留下旧进程。旧进程占着锁会让新进程立即退出，看起来"什么都没发生"。

```powershell
$mutex = New-Object System.Threading.Mutex($false, 'Global\DSH_HotkeyDictation_Listener')
if (-not $mutex.WaitOne(0)) { exit 0 }
```

Host 端在 spawn 前也主动清理。**不能按窗口标题匹配**——这两个进程是隐藏启动的，窗口标题不是脚本名，`taskkill /FI "WINDOWTITLE eq ..."` 永远匹配不到，旧实例会不断累积、互相抢窗口：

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

> 清理时匹配字符串必须带 `.ps1`（`hotkey-overlay\.ps1`），否则会把清理命令自身也匹配进去、导致自杀。

### 4.6 浮窗显隐不要用 `Show()` / `Hide()`

对无边框 `TopMost` 窗体，`Hide()` 会销毁原生句柄，再 `Show()` 不保证重绘。**改用 Opacity + 移出屏幕**：

```powershell
# 显示：移到目标位置 + 不透明
$form.Left = $SHOWN_LEFT; $form.Top = $SHOWN_TOP
$form.Opacity = 0.95
# 隐藏：透明 + 移到屏幕外（避免透明窗口吞掉点击）
$form.Opacity = 0.0
$form.Left = -4000; $form.Top = -4000
```

### 4.7 Alt+Tab 里能看到浮窗（`ShowInTaskbar=false` 不够）

`Form.ShowInTaskbar = $false` **只从任务栏移除**，不影响 Alt+Tab 切换器。

**修复**：窗口句柄创建后，加上 `WS_EX_TOOLWINDOW`，去掉 `WS_EX_APPWINDOW`：

```powershell
Add-Type -Namespace DshOverlay -Name Native -MemberDefinition @'
[DllImport("user32.dll")] public static extern int GetWindowLong(IntPtr hWnd, int nIndex);
[DllImport("user32.dll")] public static extern int SetWindowLong(IntPtr hWnd, int nIndex, int dwNewLong);
'@

[void]$form.Handle
$GWL_EXSTYLE = -20
$WS_EX_TOOLWINDOW = 0x00000080
$WS_EX_APPWINDOW = 0x00040000
$exStyle = [DshOverlay.Native]::GetWindowLong($form.Handle, $GWL_EXSTYLE)
$exStyle = ($exStyle -bor $WS_EX_TOOLWINDOW) -band (-bnot $WS_EX_APPWINDOW)
[void][DshOverlay.Native]::SetWindowLong($form.Handle, $GWL_EXSTYLE, $exStyle)
```

验证：枚举该窗口扩展样式应包含 `0x80`，例如 `0x90088`。

### 4.8 输入框写入与撤销

| 方法 | 用途 |
|---|---|
| `inputActions.captureInsertion()` | 取光标 `{start,end,draftRev}` |
| `inputActions.insertText(text, span)` | 插入；`draftRev` 不匹配或编辑器锁定时返回 `false` |
| `inputActions.setDraft(text)` | **整体替换草稿**（撤销靠它） |
| `inputActions.submit()` | 提交当前草稿 |
| `useInput(s => s.draft)` | 读当前草稿文本 |

**替换 vs 追加**：`span.start === span.end` 是插入；要让临时文字被替换，把 `span.start` 设为 `光标 - 已插入长度`。

**撤销的正确做法**：不要用"光标减字符数"的算术删除——多句累积时只有最后一句会被删掉。正确做法是**在按下热键的瞬间记录草稿快照**，取消时用 `setDraft(snapshot)` 整体恢复。

---

## 5. 听写核心（LiveDictation）

### 5.1 音频采集

用 `ScriptProcessor` 直接拿 PCM（不要 `MediaRecorder`，它产出压缩格式还要解码）：

```js
const stream = await navigator.mediaDevices.getUserMedia({
  audio: { echoCancellation: true, noiseSuppression: true }, video: false,
})

let context
try { context = new window.AudioContext({ sampleRate: 16000 }) }   // 首选 16k
catch { context = new window.AudioContext() }                      // 退化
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

### 5.2 VAD 断句（自适应阈值）

固定阈值会被环境噪声误触发，用自适应噪声底：

```js
let sum = 0
for (let i = 0; i < block.length; i++) sum += block[i] * block[i]
const rms = Math.sqrt(sum / block.length)

if (rms < 0.02) noiseFloor = noiseFloor * 0.95 + rms * 0.05    // 缓慢跟踪底噪
const threshold = Math.max(0.008, Math.min(0.02, noiseFloor * 2.5))
const loud = rms > threshold
```

三个时间常量（经实测调优）：

```js
preRollSamples    = Math.round(rate * 0.35)   // 静音期保留最近 350ms，避免吞掉句首
endSilenceSamples = Math.round(rate * 0.9)    // 连续静音 0.9s → 该句结束
maxPhraseSamples  = Math.round(rate * 20)     // 单句最长 20s，强制定稿
```

状态机：

1. 每个 block 都推入 `chunks` 并累加 `buffered`
2. `loud` → `speechActive = true`、`silenceSamples = 0`、`lastLoudEnd = buffered`
3. 非 `loud` 且 `speechActive` → `silenceSamples += block.length`
4. `speechActive` 且 `silenceSamples >= endSilenceSamples` → 定稿，切割点取 `min(buffered, lastLoudEnd + rate * 0.15)`（**多留 150ms 尾音，否则尾字被切**）
5. `buffered >= maxPhraseSamples` → 强制在 `buffered` 处定稿
6. 未进入说话状态 → 只保留最近 350ms

### 5.3 实时刷新（核心机制）

**不要**用「每 N 秒切一段、每段独立识别后依次追加」——那会切碎句子、缺上下文，识别质量差。

正确做法是**整句累积重识别**：

```js
timer = window.setInterval(() => {
  if (!active || busy || tasks.length > 0) return        // 上一轮没完成就跳过
  if (!speechActive || buffered < rate * 0.3) return     // 不足 0.3s 不识别
  tasks.push({ kind: 'partial', samples: snapshotTo(buffered), rate })
  pump()
}, 1200)   // 1.2 秒
```

`snapshotTo(endIndex)`：把 `chunks` 前 `endIndex` 个样本拼成一个**新的** `Float32Array`（必须复制，因为录音还在继续写）。

任务队列 `tasks` 为 FIFO；`pump()` 用 `busy` 标志保证**同时只有一个识别请求在跑**。并发会让结果乱序返回，输入框文字会乱跳。

### 5.4 重采样到 16 kHz

SenseVoice 要求 16 kHz 单声道。优先 `OfflineAudioContext`，失败退化线性插值：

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
```

### 5.5 编码 WAV + base64

识别接口接受**标准 WAV 的 base64**，必须写完整 44 字节头：

```js
function encodeWave(samples) {          // Float32Array, -1..1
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
  for (let i = 0; i < bytes.length; i += 8192) {
    text += String.fromCharCode(...bytes.subarray(i, i + 8192))
  }
  return btoa(text)
}
```

---

## 6. 组合键与热键持久化

### 6.1 持久化文件

`<profileDir>\.hotkey-overlay\hotkey.json`：

```json
{"vk":32,"name":"shift+space","mods":[160,161]}
```

- `vk`：主键虚拟键码
- `mods`：必须**同时按住其中之一**的修饰键 VK 列表；空数组或缺省 = 单键
- `name`：界面展示用

> 用数组而不是单个值：让左右 Shift 都能触发。

### 6.2 监听脚本判定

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

### 6.3 热键持久化（跨重启）

**两个原始缺陷**：

| 缺陷 | 后果 |
|---|---|
| 启动时无条件用配置默认值覆盖 | 保存过的热键没被读取，永远回到默认 |
| 卸载时删除 `hotkey.json` | 用户选择被抹掉 |

**修复**：

```js
// 启动时优先读文件
let initialVk = vk, initialName = hotkeyName
let initialMods = Array.isArray(options.mods) ? options.mods : []
try {
  const saved = JSON.parse(readFileSync(hotkeyPath, 'utf8').replace(/^\uFEFF/, ''))
  if (Number.isInteger(saved.vk) && saved.vk >= 1 && saved.vk <= 255) {
    initialVk = saved.vk
    if (typeof saved.name === 'string' && saved.name) initialName = saved.name
    if (Array.isArray(saved.mods)) {
      initialMods = saved.mods.filter((m) => Number.isInteger(m) && m >= 1 && m <= 255)
    }
  }
} catch { /* 首次运行 */ }

// 卸载时只删瞬态状态，保留 hotkey.json
try { rmSync(statePath, { force: true }) } catch {}
// hotkey.json 故意不删
```

### 6.4 热键拾取：任意键 + 组合键

**修饰键用 `key` + `location` 判定，不看 `code`**——部分键盘按 Shift 时 `code` 为空：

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

**组合键前缀来自自维护的按住集合**，不用 `event.shiftKey`（按 Shift 本身时它也恒为 true，会导致 `shift+shift`）：

```js
const mods = [...heldMods.keys()].filter((vk) => vk !== binding.vk)
const parts = [...new Set(mods.map((vk) => heldMods.get(vk).replace(/^(left|right)-/, '')))]
let name = parts.length ? `${parts.join('+')}+${binding.name}` : binding.name
```

**单个修饰键先挂起**（可能是单键，也可能是组合前缀）：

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

### 6.5 Copilot 键

现代笔记本的 Copilot 键由 Windows 定义为 **Win + Shift + F23**（一个物理键，系统层面是组合键）。显示成友好名：

```js
if (binding.vk === 0x86 && mods.includes(0x5B) && mods.includes(0xA0)) {
  name = 'copilot'
}
```

### 6.6 必须屏蔽"设定热键的那一次按键"

按下热键绑定时，页面 `keydown` 和监听进程的轮询**同时**看到了这一次按键。监听进程会照常发 `down`/`up`，触发一次录音（用户没说话 → 报"没有识别到语音"）。

用宽限期吞掉：

```js
let hotkeyCapturing = false
let hotkeyCaptureEndedAt = 0
const HOTKEY_CAPTURE_GRACE_MS = 800

// SSE 回调最前面（必须在取 target 之前）
const capturingNow = hotkeyCapturing && Date.now() - hotkeyCaptureEndedAt <= HOTKEY_CAPTURE_GRACE_MS
const inGrace = Date.now() - hotkeyCaptureEndedAt < HOTKEY_CAPTURE_GRACE_MS
if (capturingNow || inGrace) return
```

**每个出口都要打时间戳**（Esc 取消、不支持的键、绑定成功），组件卸载时也要 `hotkeyCapturing = false`——否则标志卡住会让热键永久静默失效。

**判断必须有界**：

```js
const capturingNow = hotkeyCapturing
  && Date.now() - hotkeyCaptureEndedAt <= HOTKEY_CAPTURE_GRACE_MS
```

只靠一个布尔标志，一旦某条路径忘了复位，功能就永久失效且无法自查。

---

## 7. 常用 VK 码

| 键 | VK |
|---|---|
| 左 Ctrl / 右 Ctrl | `0xA2` / `0xA3` |
| 左 Alt / 右 Alt | `0xA4` / `0xA5` |
| 左 Shift / 右 Shift | `0xA0` / `0xA1` |
| 空格 / Tab / Enter | `0x20` / `0x09` / `0x0D` |
| F1–F12 | `0x70`–`0x7B` |
| ScrollLock / Pause / Insert | `0x91` / `0x13` / `0x2D` |
| Home / End / PageUp / PageDown | `0x24` / `0x23` / `0x21` / `0x22` |
| 菜单键 / 左 Win / 右 Win | `0x5D` / `0x5B` / `0x5C` |
| 字母 A–Z | ASCII 大写，如 A=`0x41` |
| 数字 0–9 | ASCII，如 0=`0x30` |

> **不建议绑定左 Ctrl / 左 Alt / 左 Shift**：会干扰所有常用快捷键。

---

## 8. 调试方法

### 检查进程

```powershell
Get-CimInstance Win32_Process -Filter "Name='powershell.exe'" |
  Where-Object { $_.CommandLine -match 'hotkey-listener|hotkey-overlay' } |
  Select-Object ProcessId, CommandLine
```

正常应有且仅有 **1 个 listener + 1 个 overlay**。

### 检查浮窗状态

```powershell
Get-Content "$env:USERPROFILE\.dsh\profiles\desktop\.hotkey-overlay\overlay-state.json"
```

- `visible: true` → 窗口已显示
- `visible: false` → 被隐藏或没启动
- `lines` → 最近识别到的文本
- `state` → 以 `CAP ` 开头是拾取器调试信息（记录浏览器真实上报的按键）

### 检查热键配置

```powershell
# 文件
Get-Content "$env:USERPROFILE\.dsh\profiles\desktop\.hotkey-overlay\hotkey.json"

# 接口（端口换成当前 DSH 的）
Invoke-WebRequest -Uri 'http://127.0.0.1:<端口>/dsh-hotkey/hotkey' -UseBasicParsing | Select-Object -Expand Content
```

### 不用真人按键测试

用 `keybd_event` 注入合成按键，同时订阅 SSE：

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

另开进程订阅 `GET /dsh-hotkey/events`，应看到：

```
: connected
data: {"kind":"down","time":...}
data: {"heldMs":1188,"time":...,"kind":"up"}
```

**反向用例**：只注入空格（不按 Shift），必须没有任何事件。

> `Add-Type` 的 C# 代码必须用 here-string `@"..."@`。写在 `-Command` 里引号转义很容易失败，
> 稳妥做法是写成 `.ps1` 文件再用 `-File` 执行。

### 完整排查顺序

| 步骤 | 检查 | 命令 |
|---|---|---|
| 1 | 进程在跑 | 上面的进程查询，应各 1 个 |
| 2 | 路由注册了 | `POST /dsh-hotkey/overlay` 应返回 **204** |
| 3 | 按键链路通 | 订阅 SSE + 注入按键，应收到 `down`/`up` |
| 4 | 浮窗能显示 | 直接 POST 可见状态，屏幕角落应出现深色窗口 |
| 5 | 页面收到事件 | F12 Console 应看到 `[hotkey] SSE connected` |

判定表：

| 1 | 2 | 3 | 4 | 结论 |
|---|---|---|---|---|
| ❌ | — | — | — | 插件没加载，查 profile 配置 |
| ✅ | ❌ | — | — | `webServer` 未就绪，重载插件 |
| ✅ | ✅ | ❌ | — | 监听脚本或 mutex 问题 |
| ✅ | ✅ | ✅ | ❌ | 浮窗脚本问题（`windowsHide` / 编码） |
| ✅ | ✅ | ✅ | ✅ | 页面没消费 → 刷新页面 |

---

## 9. 已知坑速查

| 现象 | 原因 | 处理 |
|---|---|---|
| 按热键毫无反应 | 监听进程没起来 | 查进程命令行 |
| 监听在跑但页面没反应 | `webServer` 未就绪 | 重载插件；确认有重试逻辑 |
| 重启 DSH 后彻底失灵 | 旧路由绑在失效端口 | 禁用再启用插件 |
| 浮窗不出现 | `windowsHide: true` | 改 `false` + `-WindowStyle Hidden` |
| 浮窗有进程无窗口 | 用了 `Show()`/`Hide()` | 改 `Opacity` + 移出屏幕 |
| Alt+Tab 有浮窗 | 只设了 `ShowInTaskbar=false` | 加 `WS_EX_TOOLWINDOW` |
| 浮窗文字是问号 | 状态文件无 BOM 或脚本用 ANSI 读 | 写文件加 `\uFEFF`；脚本显式 UTF8 |
| 一次按键触发两次 | 重复监听进程 | 互斥锁 + spawn 前清理 |
| 重启后热键变默认 | 启动被配置覆盖 / 文件被删 | 启动读文件；卸载不删 |
| 设定热键后报错 | 设定那一下触发了录音 | 宽限期丢弃事件 |
| 捕获标志卡死 | 某出口没复位 | 所有出口复位 + 判断带时间上界 |
| 按 Shift 显示 `shift+shift` | 用 `code` 判修饰键 | 改 `key` + `location` |
| 按某键显示 `win+shift+f23` | Copilot 键 | 正常，显示成 `copilot` |
| 改绑后没反应 | 页面没刷新 | Ctrl+R |
