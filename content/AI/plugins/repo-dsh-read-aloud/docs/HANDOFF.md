# 交接文档 — 自动朗读插件

> 给接手的人（或未来的自己）。README 讲「怎么装」，DETAIL 讲「怎么实现」，本文讲
> **「当初为什么这么做、踩过什么、怎么验证装好了」**。

---

## 1. 一句话背景

DSH 自带的朗读按钮要手动点，而且程序化点击不出声。这个插件绕过 UI 直接调 `readAloud` Remote，
自己播 PCM，实现"回复完自动念"。

---

## 2. 关键决策记录

### 2.1 为什么不用 `element.click()`

| 方案 | 结果 |
|---|---|
| `button.click()` | ❌ 无 user activation → AudioContext 卡 suspended → 没声音 |
| `ctx.remote.readAloud.synthesize()` | ❌ 需要 inject 该命名空间，我们不是拥有者 |
| `ctx.get('remote.readAloud').synthesize()` | ✅ 可用 |

**结论**：必须自己建 AudioContext、自己解码 PCM、自己排队播放。代价是要处理停止/缓冲/清理。

### 2.2 为什么播放前要 `resume()`

自动播放策略下，即使不报错，`AudioContext.state` 也可能是 `suspended`。

```js
if (context.state === 'suspended') {
  try { await context.resume() } catch {}
}
```

**还要检测"是否真的开始播了"**——如果 context 一直不推进时钟，缓冲循环会空转到死：

```js
let advanced = context.state === 'running'
const startedAt = context.currentTime
// 播放中：如果 currentTime 推进过，说明真的在播
if (context.currentTime > startedAt) advanced = true
// 等待循环里：4 秒还没推进就报错，而不是无限等
if (!advanced && waited > 4000) throw new Error('audio output did not start')
```

### 2.3 为什么分段参数不能中途改

`readAloud.plan()` 和每次 `synthesize()` 会用**同一套规则重新切文本**并校验区间。

- 参数一变 → 区间失配 → `stale-plan` 错误
- 如果此时重新 plan → **已读过的内容会再读一遍**

**结论**：整场朗读参数固定。遇到 `stale-plan` 就**停止并提示**，绝不重新 plan。

推荐 `segmentSeconds: 20` / `dispatchBelowSeconds: 10`，**不要低于 `10 / 4`**。

### 2.4 为什么 `availability.snapshot()` 永远返回 `ready`

`read-aloud` 的 planner 对「unavailable」的 provider **直接跳过合成且不给任何错误**——表现为彻底静默，用户等半天没声音也看不到原因。

宁可让它尝试、失败时抛出明确错误。所以 `snapshot()` 固定返回 `{ phase: 'ready' }`，真正的可用性由 `synthesize()` 的异常体现。

这是一个**有意为之的反模式**：用明确的失败替代静默跳过。

---

## 3. 踩过的坑（按发现顺序）

### 3.1 `ctx.remote.xxx` 抛错被 Promise 吞掉

```js
// ❌ 点按钮完全没反应，控制台也没报错
const onClick = () => { void beginDictation(...) }
```

`void` 丢弃了 Promise，而 rejection 又没被 catch，于是在某些环境下完全静默。

**修复**：所有点击处理加 try/catch，并把错误显示到界面：

```js
const onClick = (event) => {
  event.preventDefault()
  if (locked) return
  try { void beginDictation(...) } catch (error) {
    console.warn('[dictation] click failed', error)
    setDictation('error', '听写失败，请重试')
  }
}
```

### 3.2 名字冲突：`micButton` vs `MicButton`

切分代码时把 `function MicButton` 写成了 `micButton`，运行时 `is not defined`。

**教训**：拆分/重构后必须做一次「被调用但未定义」的静态扫描（见 §5）。

### 3.3 图标和文案都写 `⏹`

```js
// ❌ 显示成 "⏹ ⏹ 朗读中 2/5"
h('span', null, '⏹'), '⏹ 朗读中 ', index, '/', total
```

**修复**：只保留图标那一处。

### 3.4 分段参数太小导致重复朗读

一开始设成 `segmentSeconds: 10` / `dispatchBelowSeconds: 5`，结果同一句被读了两遍。

**原因**：切得太碎，`plan` 与 `synthesize` 重新切分时区间对不上，触发了重新请求。

**修复**：改成 `20 / 10`，且不中途变。

### 3.5 服务没起来时完全静默

插件探活失败 → `availability` 返回 unavailable → planner 静默跳过 → 用户等半天没声音。

**修复**：`snapshot()` 永远 ready（见 §2.4）。

---

## 4. 装好了怎么验证

按顺序，每步都能独立确认：

| # | 检查 | 方法 | 预期 |
|---|---|---|---|
| 1 | 插件加载 | DSH 插件管理里能看到 | 状态「已启用」 |
| 2 | provider 注册 | `cordis_inspect` → host / Service / `textToSpeech` | `providers` 里有 `gpt-sovits-local` |
| 3 | 按钮出现 | 看输入框下方 | 有「自动朗读：开」 |
| 4 | 自动触发 | 发一条消息等回复 | **自动开始朗读，无需点击** |
| 5 | 音色面板 | 鼠标悬停按钮 | 上方浮出面板，列出音色 |
| 6 | 切换生效 | 点另一个音色，再触发一次 | 用新音色朗读 |
| 7 | 停止干净 | 朗读中点按钮 | 立刻静音 |
| 8 | 高亮 | 朗读时看回复 | 外圈蓝框，不压文字 |

### 外部服务模式额外验证

```powershell
# 服务健康
Invoke-WebRequest -Uri 'http://127.0.0.1:9880/health' -UseBasicParsing | Select-Object -Expand Content

# 直接合成一次
$body = '{"text":"测试","voice":"shen-qwen"}'
Invoke-WebRequest -Uri 'http://127.0.0.1:9880/synthesize' -Method POST `
  -Body ([System.Text.Encoding]::UTF8.GetBytes($body)) `
  -ContentType 'application/json' -OutFile "$env:TEMP\test.wav"
Get-Item "$env:TEMP\test.wav"
```

### 自动拉起服务

1. 杀掉服务进程
2. 重载插件（禁用 → 启用）
3. 等约 30 秒
4. `/health` 应返回 ok，且**只有 1 个** python 进程

---

## 5. 改动后必做的检查

### 语法

```bash
node --check index.js
node --check client.js
node --check gpt-sovits-provider.js
```

### 被调用但未定义（拆分/重构后必做）

```python
import re, io
src = io.open('client.js', encoding='utf-8').read()
clean = re.sub(r'//[^\n]*', '', src)
clean = re.sub(r'/\*.*?\*/', '', clean, flags=re.S)
clean = re.sub(r"'[^'\n]*'", "''", clean)
defined = set(re.findall(r'\b(?:function|class)\s+(\w+)', clean))
defined |= set(re.findall(r'\b(?:let|const|var)\s+(\w+)', clean))
called = set(re.findall(r'(?<![.\w$])([a-zA-Z_$][\w$]{2,})\s*\(', clean))
print(sorted(called - defined))
```

输出里剩下的应该只有 React hooks / setState / 内建对象。

### 改完生效方式

| 改了 | 怎么生效 |
|---|---|
| `client.js` | **刷新页面**（Ctrl+R） |
| `index.js` / `*.ps1` | 重载插件（禁用 → 启用） |
| `cordis.patch.yml` | 重载插件 |

**注意**：`plugin_manager` 的 `set_plugin(enabled: true)` 如果返回 `changed: false`，
说明**没有真正重载**，旧代码还在跑。必须 `false` → `true` 两步。

---

## 6. 已知限制（如实说明）

- **只有 MeloTTS 一个音色时，面板只有一项**：这是 provider 上报的 `info.voices` 决定的
- **首句有 1-3 秒等待**：要等该段合成完成
- **不是逐字流式**：受 SenseVoice 离线识别器限制
- **不要自己实现 Markdown 转语音**：切分交给 `dsh-read-aloud`，否则高亮和语音对不上
- **自行播放与官方喇叭按钮互相独立**：同时触发会叠音
- **改 client.js 需刷新页面**

---

## 7. 如果要继续改进

### 想做自动换音色（短句用 A、长文本用 B）

在 `playReply` 里按 `segment.end - segment.start` 的长度选 `voice` 传给
`readAloud.synthesize({ voice })`。注意 `plan` 时也要传一致的 voice，否则区间校验会失败。

### 想加快首句

服务端开流式（`onProgress`），客户端把 `LEAD_SECONDS` 调小。

### 想支持更多音色

改 `cordis.patch.yml` 的 `gptSovitsVoices` 列表，服务端 `/health` 的 `voices` 同步。

---

## 8. 相关文档

- [README](../README.md) — 安装与使用
- [DETAIL](DETAIL.md) — 实现细节
