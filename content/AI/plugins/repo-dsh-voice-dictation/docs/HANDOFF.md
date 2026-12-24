# 交接文档 — 全局热键语音听写插件

> 给接手的人（或未来的自己）。README 讲「怎么装」，DETAIL 讲「怎么实现」，本文讲
> **「当初为什么这么做、踩过什么、怎么验证装好了」**。

---

## 1. 一句话背景

页面内的麦克风按钮只在 DSH 有焦点时可用。实际场景是"在别的窗口干活，突然想跟助手说句话"——
这时得切窗口、找输入框、点按钮。

这个插件把触发搬到**系统层**：按住热键就录，松开就发，全程不用切窗口。

---

## 2. 关键决策记录

### 2.1 为什么必须用 PowerShell

| 方案 | 结论 |
|---|---|
| 页面 `keydown` | ❌ DSH 失焦后页面收不到任何按键 |
| Electron `globalShortcut` | ❌ Host 进程 `require('electron')` 不可用 |
| Win32 `RegisterHotKey` | ❌ 只回调"按下"，拿不到"松开"（我们需要按住时长） |
| **`GetAsyncKeyState` 轮询** | ✅ 唯一能满足"读当前是否按住"的方案 |

代价：必须起一个常驻 PowerShell 进程（20ms 一轮询），并处理它的生命周期。

### 2.2 为什么浮窗用独立进程

浮窗是 WinForms 窗口，如果和监听进程放一起，`Start-Sleep` 轮询会阻塞窗口消息循环（窗口假死）。

**拆成两个进程**：
- listener：只轮询按键，往 stdout 写 JSON 行
- overlay：只持有窗口，60ms 轮询一个状态文件

两者通过 Host 桥接通信。

### 2.3 为什么用文件传内容而不是 stdin

PowerShell 读 stdin 是**同步阻塞**的（`[Console]::In.Peek()` 会卡死）。一旦阻塞，窗口消息循环就停了。

**改成**：Host 原子写 JSON 文件（写 `.tmp` 再 `rename`），浮窗轮询文件 `LastWriteTime`。

### 2.4 为什么卸载时不删 `hotkey.json`

`hotkey.json` 存的是**用户在上次运行时选的热键**。卸载时删掉它 = 用户的选择被抹掉，下次启动又回到默认。

**只删瞬态的 `overlay-state.json`**。

### 2.5 为什么 `availability` 和 `show` 不用统一

浮窗是"锦上添花"——失败不影响听写主流程。所以页面里所有 `overlay()` 调用都 `.catch(() => {})` 吞掉错误。

---

## 3. 踩过的坑（按发现顺序）

这些都是**实际复现过多次**的问题，不是理论风险。

### 3.1 浮窗消失（三个独立根因）

#### 根因 1：旧进程清理逻辑失效

原代码：

```js
execFileSync('taskkill', ['/F', '/FI', `WINDOWTITLE eq *${scriptName}*`])
```

这两个 PowerShell 是**隐藏启动**的（`windowsHide: true`），窗口标题不是脚本名，`WINDOWTITLE` 永远匹配不到 → 旧实例杀不掉。

实际复现时进程累积：

```
PID 19132 [overlay]  10:14:11
PID 18956 [overlay]  14:07:46   ← 重复
PID 1224  [listener] 14:08:21
PID 18220 [overlay]  14:08:21
PID 17588 [overlay]  14:08:26   ← 又重复
```

多个 overlay 抢同一个窗口，`ShowWindow` 互相覆盖，状态停在 `visible: false`。

**修复**：按命令行匹配。

#### 根因 2：插件双副本

Profile 里的插件目录是 **junction（目录链接）**，指向了**旧副本**：

```
~/.dsh/profiles/desktop/node_modules/@local/dsh-local-tts-bundle
   → C:\Users\<user>\Documents\deepseek-harness\default-workspace\local-tts-bundle   ← 旧
```

而所有修改都在另一个目录：

```
C:\Users\<user>\Downloads\dsh\bundles\local-tts-bundle   ← 新
```

两份文件逐渐分叉。**改了工作区 → 插件加载的还是旧副本 → bug 反复出现**。

**修复**：重建 junction 指向唯一真相源：

```powershell
cmd /c rmdir "~\.dsh\profiles\desktop\node_modules\@local\dsh-local-tts-bundle"
cmd /c mklink /J "~\.dsh\profiles\desktop\node_modules\@local\dsh-local-tts-bundle" `
  "C:\Users\<user>\Downloads\dsh\bundles\local-tts-bundle"
```

**验证方法**（必须第一步就做）：

```powershell
# 看 junction 指向
$link = Get-Item '~\.dsh\profiles\desktop\node_modules\@local\dsh-local-tts-bundle' -Force
$link.Target

# 看运行中进程的脚本路径
Get-CimInstance Win32_Process -Filter "Name='powershell.exe'" |
  Where-Object { $_.CommandLine -match 'hotkey-overlay\.ps1|hotkey-listener\.ps1' } |
  ForEach-Object { $_.CommandLine }
```

如果进程脚本路径不是你以为的那个目录，**改哪个文件都是白费**。

#### 根因 3：EventSource 不会因 404 重连

插件重载的瞬间路由被注销，浏览器重连撞上 **404**。

按 HTML 规范，`EventSource` 收到非 200 响应会 **fail the connection（永久失败）**。

原代码那句 `// browser will retry` 是错的。**必须自己管重连**：

```js
source.onerror = () => {
  try { source?.close() } catch {}   // 先 close，否则永久闲置
  schedule()                          // 1.5 秒后重试
}
```

### 3.2 热键不记忆（重启后变回默认）

**两个缺陷**：

1. `hotkey.js` 启动时无条件用配置默认值覆盖：
   ```js
   writeHotkey(vk, hotkeyName)   // vk 来自 config，始终是右 Ctrl
   ```
   保存过的 `hotkey.json` 根本没被读取。
2. 卸载时把 `hotkey.json` 一起删了：
   ```js
   try { rmSync(hotkeyPath, { force: true }) } catch {}
   ```

**修复**：启动先读文件（有合法值就用），卸载不删。

### 3.3 按键识别错（`shift+shift` / `shift+F23`）

**现象**：
- 按右 Shift → 显示 `shift+shift` 或 `shift+F23`
- 按菜单键 → 显示 `shift+F23`
- 结果实际绑成了 `left-shift`，导致**左 Shift 也能触发**

**根因（三层）**：

1. **修饰键判定依赖 `event.code`**。部分键盘按 Shift 时 `code` 为空字符串，于是落进通用 `keyCode` 兜底：`Shift` 的 keyCode = 16 → `vk=0x10`、`name='shift'`；同时 `event.shiftKey` 为 true，又给它加了 shift 修饰 → **`shift+shift`**
2. **兜底用 `event.keyCode`**，某些键（菜单键、厂商自定义键）上报 134（F23）；再叠加 `event.shiftKey` → **`shift+F23`**
3. 早期版本没兜底时，这类键直接返回 `undefined` 被**静默忽略**，拾取器保持打开，用户随后按到左 Shift 就绑成了 `left-shift`

**修复**：

1. 修饰键一律用 **`key` + `location`** 判定，不看 `code`
2. 组合键前缀取自**自己维护的按住集合**，不用 `event.shiftKey`
3. `blur` 时清空按住集合，避免丢 keyup 后卡住
4. 保留 `keyCode` 兜底，但**先拦掉修饰键**
5. 真识别不了的键，浮窗提示「这个键无法识别，请换一个键」

### 3.4 Copilot 键显示成 `win+shift+f23`

现代笔记本的 Copilot 键由 Windows 定义为 **Win + Shift + F23**——一个物理键，系统层面是组合键。

**这不是 bug**。识别这个固定组合显示成 `copilot` 即可。

### 3.5 Alt+Tab 里能看到浮窗

`ShowInTaskbar = $false` **只移除任务栏**，不影响 Alt+Tab。

**修复**：加 `WS_EX_TOOLWINDOW` 扩展样式（详见 DETAIL §4.7）。

### 3.6 捕获标志卡死导致热键永久静默失效

**现象**：设过一次热键之后，再按热键浮窗完全不出现，也没报错。监听进程在跑、SSE 正常推送、overlay 路由返回 204——**只有页面不响应**。

**根因**：`hotkeyCapturing` 卡在 `true`，SSE 回调第一道拦截把所有事件都吞了，而且没有任何可见反馈。

三条会卡住的路径：

| 路径 | 后果 |
|---|---|
| 按到不支持的键 | `if (!binding) return`，标志不复位 |
| 捕获中途组件卸载 | 清理函数只移除监听，不复位标志 |
| 标志与时间戳不同步 | 只要标志是 true，时间戳再旧也拦 |

**修复三件套**（缺一就会复发）：

1. 不支持的键：推进时间戳
2. 卸载清理时复位 `hotkeyCapturing = false`
3. 拦截改为**有界**：`hotkeyCapturing && Date.now() - endedAt <= GRACE_MS`

> **设计原则**：任何"静默丢弃事件"的分支，判断条件里都必须带时间上界。

---

## 4. 装好了怎么验证

### 4.1 进程与路由

```powershell
# 进程：应各 1 个
Get-CimInstance Win32_Process -Filter "Name='powershell.exe'" |
  Where-Object { $_.CommandLine -match 'hotkey-listener|hotkey-overlay' } |
  Select-Object ProcessId, CommandLine

# 路由：应返回 204
Invoke-WebRequest -Uri 'http://127.0.0.1:<端口>/dsh-hotkey/overlay' -Method POST `
  -Body '{"visible":true,"state":"测试","lines":["测试"]}' `
  -ContentType 'application/json' -UseBasicParsing
```

### 4.2 按键链路（不用真人按键）

用 `keybd_event` 注入，同时订阅 SSE：

```powershell
Add-Type -Namespace I -Name K -MemberDefinition @"
[DllImport("user32.dll")] public static extern void keybd_event(byte bVk, byte bScan, uint dwFlags, UIntPtr dwExtraInfo);
"@
[I.K]::keybd_event(0xA0,0,0,[UIntPtr]::Zero)   # Shift 按下
Start-Sleep -Milliseconds 150
[I.K]::keybd_event(0x20,0,0,[UIntPtr]::Zero)   # 空格按下
Start-Sleep -Milliseconds 1200
[I.K]::keybd_event(0x20,0,2,[UIntPtr]::Zero)   # 空格松开
[I.K]::keybd_event(0xA0,0,2,[UIntPtr]::Zero)   # Shift 松开
```

应收到 `down` + `up`（含 `heldMs`）。

**反向用例**：只注入空格，必须**没有任何事件**。

### 4.3 完整验收

| # | 检查 | 预期 |
|---|---|---|
| 1 | 进程 | 1 listener + 1 overlay |
| 2 | `POST /dsh-hotkey/overlay` | 204 |
| 3 | 注入按键 | 收到 `down` / `up` |
| 4 | 浮窗显示 | 屏幕角落出现深色窗口，中文正常 |
| 5 | 后台可用 | 切到别的窗口，热键仍有效 |
| 6 | 多行滚动 | 连续说 4 句，前 3 句保留 |
| 7 | Esc 取消 | 浮窗提示「已取消」，输入框恢复原样 |
| 8 | 误触保护 | 快速点按（<0.4 秒）不发送 |
| 9 | 改绑生效 | 改成 F9 立即生效，GET 返回新值 |
| 10 | 旧键失效 | 改绑后原键不再触发 |
| 11 | 跨重启记忆 | 重启 DSH 后仍是上次选的键 |
| 12 | 无残留 | 禁用插件后两个进程消失 |
| 13 | 不在 Alt+Tab | 切换窗口时看不到浮窗 |

---

## 5. 改动后必做的检查

### 语法

```bash
node --check index.js
node --check client.js
node --check hotkey.js
```

PowerShell：

```powershell
[System.Management.Automation.Language.Parser]::ParseFile(
  'hotkey-listener.ps1', [ref]$null, [ref]$errors)
```

### 生效方式

| 改了 | 怎么生效 |
|---|---|
| `client.js` | **刷新页面**（Ctrl+R） |
| `index.js` / `hotkey.js` / `*.ps1` | 重载插件（禁用 → 启用） |

**注意**：`set_plugin(enabled: true)` 返回 `changed: false` 说明**没真正重载**，旧进程还在跑。

---

## 6. 已知限制

- **仅 Windows**：`GetAsyncKeyState` 与 WinForms 都是 Windows API
- **DSH 完全退出后热键无效**：监听进程随插件启停。要做常驻得独立打包
- **多会话时写"最后激活的那个"**
- **每次触发重置浮窗历史**
- **不是逐字流式**：约 1.2 秒刷新，受 SenseVoice 离线识别限制
- **浮窗不可拖动/调大小**：位置靠配置

---

## 7. 如果要继续改进

### 想支持真正的逐字流式

需要 sherpa-onnx 的流式模型（`OnlineRecognizer` + streaming zipformer），
要另建 Host 服务，SenseVoice 的离线识别器做不到。

### 想让浮窗支持点击

当前浮窗是 `WS_EX_NOACTIVATE` 风格（不抢焦点）。要支持点击需要去掉这个样式，
但会引入"点浮窗导致输入框失焦"的新问题。

### 想加录音波形反馈

listener 只报按键事件，不报音量。要在页面侧从 `LiveDictation` 的 `onaudioprocess`
里算 RMS，通过 `overlay()` 传上去。

---

## 8. 相关文档

- [README](../README.md) — 安装与使用
- [DETAIL](DETAIL.md) — 实现细节
