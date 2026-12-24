# DSH 全局热键系统（可复用组件）

> **本文档讲的是可复用的通用能力**：在 DSH 里做"系统级全局热键 + 置顶浮窗 + 页面联动"。
> 它不绑定任何具体业务——听写只是它的一个使用者。
> 目标环境：DeepSeek Harness `0.3.0-rc.1`（Windows Desktop 打包版）。
> 业务侧实现（语音听写）见《DSH 语音听写（语音转文字）复现文档》。

---

## 0. 这个组件是什么

一套能在 **DSH 在后台、最小化、被其他窗口遮住** 时依然工作的全局热键基础设施：

| 能力 | 说明 |
|---|---|
| 系统级按键监听 | 不依赖页面焦点，读"当前是否按住"（可拿到按住时长） |
| 组合键 | 修饰键 + 主键，如 `Shift+Space`、`Ctrl+Alt+K` |
| 任意键拾取 | 界面里点一下、按任意键即改绑，**立即生效、无需重启** |
| 热键持久化 | 用户选择跨 DSH 重启保留 |
| 置顶浮窗 | 无边框、置顶、深色、多行滚动的 WinForms 窗口 |
| 页面联动 | SSE 推送按键事件 + POST 推送浮窗内容 |
| 自动重连 | 插件重载后 SSE 自动恢复，无需刷新页面 |

> 典型用途：听写（按住说话）、快捷命令、一键截图、录制宏……

---

## 1. 整体架构

```
┌─ PowerShell 监听进程 ────────────┐
│ GetAsyncKeyState 每 20ms 轮询     │
│ 检测 主键按下/松开、Esc           │──stdout JSON 行──┐
└─────────────────────────────────┘                  │
                                                     ▼
                                          ┌─ Host 插件 ─────────┐
┌─ PowerShell 浮窗进程 ────────────┐        │ spawn 两个子进程     │
│ WinForms 无边框置顶窗口          │◀─文件──│ 解析事件             │
│ 监视状态文件，渲染多行文字        │  写入  │ webServer 路由:      │
└─────────────────────────────────┘        │  /dsh-hotkey/events │
                                           │  /dsh-hotkey/overlay│
                                           │  /dsh-hotkey/hotkey │
                                           └──────────┬──────────┘
                                                      │ SSE
                                                      ▼
                                          ┌─ 页面 client 插件 ──┐
                                          │ EventSource 订阅     │
                                          │ 业务逻辑 + POST 浮窗  │
                                          └─────────────────────┘
```

**文件布局**（可复用部分）：

```
your-bundle/
├── hotkey-listener.ps1   # 按键监听（每 20ms 轮询）
├── hotkey-overlay.ps1    # 置顶浮窗（WinForms）
└── hotkey.js             # Host 桥接：spawn 进程 + 三个路由
```

三个路由：

| 路由 | 方法 | 用途 |
|---|---|---|
| `/dsh-hotkey/events` | GET | SSE，推送 `down` / `up` / `cancel` 事件 |
| `/dsh-hotkey/overlay` | POST | 页面写浮窗内容（`{visible,state,text,tone,lines}`） |
| `/dsh-hotkey/hotkey` | GET / POST | 读/写当前热键绑定（`{vk,name,mods}`） |

两个子进程**随插件启停**，DSH 退出时不残留。

---

## 2. 为什么必须用 PowerShell 做按键监听

| 方案 | 能否满足 |
|---|---|
| 页面 `keydown` 事件 | ❌ DSH 失焦后页面收不到任何按键 |
| Electron `globalShortcut` | ❌ Host 进程 `require('electron')` 不可用 |
| Win32 `RegisterHotKey` | ❌ 只回调"按下"，拿不到"松开" |
| **`GetAsyncKeyState` 轮询** | ✅ 系统级查询，能读到"当前是否按住" |

所以：**起一个常驻 PowerShell 进程，每 20ms 查一次 `GetAsyncKeyState`，检测按下/松开的边沿**，把事件用 JSON 行写到 stdout，由 Host 转发给页面。

---

## 3. 按键监听（`hotkey-listener.ps1`）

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

# 触发条件 = 主键按住 且 (无修饰键要求 或 所列修饰键之一按住)
$VK = 0xA3            # VK_RCONTROL
$script:MODS = @()
$VK_ESCAPE = 0x1B
try {
  $raw = [Environment]::GetEnvironmentVariable('DSH_HOTKEY_VK')
  if ($raw) { $VK = [int]$raw }
} catch { }
try {
  $rawMods = [Environment]::GetEnvironmentVariable('DSH_HOTKEY_MODS')
  if ($rawMods) {
    $script:MODS = @($rawMods.Split(',') | Where-Object { $_ -ne '' } | ForEach-Object { [int]$_ })
  }
} catch { }

# 页面换键不用重启进程：改写 hotkey.json，轮询循环下一拍就生效
$hotkeyFile = $env:DSH_HOTKEY_FILE
$hotkeyMtime = -1

function Read-HotkeyOverride {
  if (-not $hotkeyFile) { return }
  try {
    if (-not (Test-Path -LiteralPath $hotkeyFile)) { return }
    $info = Get-Item -LiteralPath $hotkeyFile
    $mtime = $info.LastWriteTimeUtc.Ticks
    if ($mtime -eq $script:hotkeyMtime) { return }
    $script:hotkeyMtime = $mtime
    $text = [System.IO.File]::ReadAllText($hotkeyFile, (New-Object System.Text.UTF8Encoding($false)))
    $parsed = ($text -replace '^\uFEFF', '') | ConvertFrom-Json
    if ($parsed.vk -is [int] -or $parsed.vk -is [long]) {
      $next = [int]$parsed.vk
      $nextMods = @()
      if ($parsed.mods) {
        foreach ($m in $parsed.mods) {
          if (($m -is [int]) -or ($m -is [long])) { $nextMods += [int]$m }
        }
      }
      $modsChanged = (($nextMods -join ',') -ne ($script:MODS -join ','))
      if ($next -gt 0 -and (($next -ne $script:VK) -or $modsChanged)) {
        $script:VK = $next
        $script:MODS = $nextMods
        # 换绑定必须清按住状态，否则旧键状态污染新键
        $script:wasDown = $false
        $script:wasEsc = $false
      }
    }
  } catch {
    # 半写入的文件不能杀掉监听进程
  }
}

function Write-Event([string]$kind, [long]$heldMs) {
  $payload = @{ kind = $kind; time = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds() }
  if ($heldMs -gt 0) { $payload.heldMs = $heldMs }
  $json = $payload | ConvertTo-Json -Compress
  [Console]::Out.WriteLine($json)
  [Console]::Out.Flush()
}

Write-Event 'ready' 0

$wasDown = $false
$downAt = 0L
$wasEsc = $false

while ($true) {
  Read-HotkeyOverride
  $state = [DshHotkey.Native]::GetAsyncKeyState($VK)
  # 0x8000 = 当前按住
  $mainDown = (($state -band 0x8000) -ne 0)
  # 组合键：主键按住 且 至少一个修饰键按住；空 MODS = 单键
  $modDown = $true
  if ($script:MODS.Count -gt 0) {
    $modDown = $false
    foreach ($m in $script:MODS) {
      if (([DshHotkey.Native]::GetAsyncKeyState($m) -band 0x8000) -ne 0) {
        $modDown = $true
        break
      }
    }
  }
  $isDown = ($mainDown -and $modDown)

  if ($isDown -and -not $wasDown) {
    $wasDown = $true
    $downAt = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds()
    Write-Event 'down' 0
  } elseif (-not $isDown -and $wasDown) {
    $wasDown = $false
    $held = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds() - $downAt
    Write-Event 'up' $held
  }

  # Esc 只在按住期间检测，且只报一次边沿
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

**stdout 协议**（每行一个 JSON）：

```json
{"kind":"ready"}
{"kind":"down","time":<ms>}
{"kind":"up","time":<ms>,"heldMs":<ms>}
{"kind":"cancel","time":<ms>}
```

---

## 4. 置顶浮窗（`hotkey-overlay.ps1`）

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

# Host 写的是带 BOM 的 UTF-8；PS5.1 会把无 BOM 文件当 ANSI，中文变问号
$utf8 = New-Object System.Text.UTF8Encoding($false)

$statePath = $env:DSH_OVERLAY_STATE
if (-not $statePath) { exit 1 }
$position = if ($env:DSH_OVERLAY_POSITION) { $env:DSH_OVERLAY_POSITION } else { 'bottom-right' }
$margin = if ($env:DSH_OVERLAY_MARGIN) { [int]$env:DSH_OVERLAY_MARGIN } else { 24 }

$face = [System.Drawing.Color]::FromArgb(24, 24, 27)
$ink = [System.Drawing.Color]::FromArgb(238, 240, 244)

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
$title.Text = 'DSH 浮窗'
$title.ForeColor = [System.Drawing.Color]::FromArgb(138, 146, 163)
$title.Font = New-Object System.Drawing.Font('Microsoft YaHei', 9)
$title.AutoSize = $false
$title.Left = 16
$title.Top = 8
$title.Width = 528
$title.Height = 18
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
$box.Left = 14
$box.Top = 30
$box.Width = 532
$box.Height = 160
$box.TabStop = $false
$form.Controls.Add($box)

# 按角落定位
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

          $lines = @()
          if ($s.lines) { foreach ($line in $s.lines) { if ($line -is [string] -and $line.Trim() -ne '') { $lines += $line } } }
          if ($lines.Count -eq 0 -and $s.text) { $lines += [string]$s.text }
          $transcript = if ($lines.Count -gt 0) { $lines -join "`r`n" } else { '' }

          $sig = '{0}|{1}|{2}|{3}' -f $s.visible, $s.state, $transcript, $s.tone
          if ($sig -ne $lastSig) {
            $lastSig = $sig
            if ($s.visible) {
              switch ([string]$s.tone) {
                'error' { $title.ForeColor = [System.Drawing.Color]::FromArgb(240, 110, 115) }
                'ok'    { $title.ForeColor = [System.Drawing.Color]::FromArgb(90, 200, 120) }
                default { $title.ForeColor = [System.Drawing.Color]::FromArgb(138, 146, 163) }
              }
              $title.Text = if ($s.state) { [string]$s.state } else { 'DSH 浮窗' }
              if ($box.Text -ne $transcript) {
                $box.Text = $transcript
                # 最新一行始终可见：文本向上滚动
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
    # 半写入的状态文件绝不能杀掉浮窗
  }
  [System.Windows.Forms.Application]::DoEvents()
  Start-Sleep -Milliseconds 60
}
```

**状态文件协议**（Host 原子写入，写 `.tmp` 再 rename）：

```json
{
  "visible": true,
  "state": "标题文字",
  "text": "当前句（兼容旧格式）",
  "tone": "info|ok|error",
  "lines": ["已定稿的句子", "正在识别的句子"]
}
```

**几个关键坑**：

- 浮窗靠**文件 + 轮询**接收内容，**不用 stdin**（PowerShell 读 stdin 是同步阻塞的，会冻结消息循环）。
- 显隐**不要用 `Show()`/`Hide()`**：对无边框 TopMost 窗体，`Hide()` 会销毁原生句柄，再 `Show()` 不保证重绘。改用 `Opacity` + 移出屏幕。
- 中文编码：Host 写文件加 `\uFEFF`（BOM），脚本显式用 UTF-8 读并去 BOM；**`.ps1` 脚本本身也要带 UTF-8 BOM**。
- `-WindowStyle Hidden` 只隐藏控制台；spawn 时 `windowsHide` 必须为 `false`，否则 WinForms 窗口也被隐藏。

### 4.1 Alt+Tab 里出现浮窗（`ShowInTaskbar=false` 不够）

**现象**：按 Alt+Tab 切换窗口时，列表里有一个"右下角窗口"。

**原因**：`Form.ShowInTaskbar = $false` **只从任务栏移除**，并不能把窗口从 Alt+Tab 切换器里去掉。Windows 按扩展样式决定一个顶层窗口是否出现在切换器里。

**修复**：在创建窗口句柄后，加上 `WS_EX_TOOLWINDOW`（工具窗口）样式，并去掉 `WS_EX_APPWINDOW`：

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

验证：枚举该窗口的扩展样式应包含 `0x80`（`WS_EX_TOOLWINDOW`），
例如 `0x90088`。此时 Alt+Tab 和任务栏都不会出现它。

> 改完 `hotkey-overlay.ps1` 后**必须重载插件**（禁→启）让浮窗进程用上新脚本。

---

## 5. Host 桥接（`hotkey.js`）

```js
import { spawn, execFileSync } from 'node:child_process'
import { mkdirSync, readFileSync, renameSync, rmSync, writeFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

export const EVENTS_PATH = '/dsh-hotkey/events'
export const OVERLAY_PATH = '/dsh-hotkey/overlay'
export const HOTKEY_PATH = '/dsh-hotkey/hotkey'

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
  const hotkeyName = typeof options.hotkeyName === 'string' ? options.hotkeyName : 'right-ctrl'
  const position = typeof options.position === 'string' ? options.position : 'bottom-right'
  const margin = Number.isInteger(options.margin) ? options.margin : 24

  const stateDir = join(ctx.get?.('profileContext')?.profileDir ?? process.cwd(), '.hotkey-overlay')
  try { mkdirSync(stateDir, { recursive: true }) } catch {}
  const statePath = join(stateDir, 'overlay-state.json')
  const hotkeyPath = join(stateDir, 'hotkey.json')

  // 用户上次选的热键优先于配置默认值——重启不会静默回到默认
  let initialVk = vk
  let initialName = hotkeyName
  let initialMods = Array.isArray(options.mods)
    ? options.mods.filter((m) => Number.isInteger(m) && m >= 1 && m <= 255)
    : []
  try {
    const saved = JSON.parse(readFileSync(hotkeyPath, 'utf8').replace(/^\uFEFF/, ''))
    if (Number.isInteger(saved.vk) && saved.vk >= 1 && saved.vk <= 255) {
      initialVk = saved.vk
      if (typeof saved.name === 'string' && saved.name) initialName = saved.name
      if (Array.isArray(saved.mods)) {
        initialMods = saved.mods.filter((m) => Number.isInteger(m) && m >= 1 && m <= 255)
      }
    }
  } catch { /* 首次运行，用配置默认值 */ }

  let currentVk = initialVk
  let currentName = initialName
  let currentMods = initialMods

  function writeHotkey(vkCode, name, mods = currentMods) {
    currentVk = vkCode
    currentName = name
    currentMods = Array.isArray(mods) ? mods : []
    try {
      const temp = `${hotkeyPath}.tmp`
      writeFileSync(temp, '\uFEFF' + JSON.stringify({ vk: vkCode, name, mods: currentMods }), 'utf8')
      renameSync(temp, hotkeyPath)
    } catch (error) {
      ctx.logger?.warn?.(`hotkey: writing the key failed: ${error}`)
    }
  }
  writeHotkey(initialVk, initialName, initialMods)

  const clients = new Set()
  let lastHeld = null

  function broadcast(event) {
    const payload = `data: ${JSON.stringify(event)}\n\n`
    for (const res of clients) {
      try { res.write(payload) } catch { clients.delete(res) }
    }
  }

  // 清理残留旧进程：按命令行匹配（按窗口标题永远匹配不到隐藏进程）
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

  // ---- 按键监听 ----
  const listener = spawn(powershellPath(), [
    '-NoLogo', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass',
    '-File', LISTENER_SCRIPT,
  ], {
    cwd: HERE,
    env: {
      ...process.env,
      DSH_HOTKEY_VK: String(initialVk),
      DSH_HOTKEY_MODS: (initialMods || []).join(','),
      DSH_HOTKEY_FILE: hotkeyPath,
    },
    stdio: ['ignore', 'pipe', 'pipe'],
    windowsHide: true,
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
    '-WindowStyle', 'Hidden',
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
    windowsHide: false,           // 必须 false，否则 WinForms 窗口也被隐藏
  })

  function writeOverlay(payload) {
    try {
      const temp = `${statePath}.tmp`
      writeFileSync(temp, '\uFEFF' + JSON.stringify(payload), 'utf8')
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
    let attempts = 0
    const retry = () => {
      const found = ctx.get?.('webServer')
      if (found !== undefined) { registerRoutes(found); return }
      if (++attempts >= 200) return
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
        if (lastHeld !== null) res.write(`data: ${JSON.stringify(lastHeld)}\n\n`)
        const stop = () => clients.delete(res)
        req.on('close', stop); req.on('error', stop)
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

    disposers.push(server.register({
      kind: 'exact', path: HOTKEY_PATH, auth: 'anonymous',
      handler: (req, res) => {
        if (req.method === 'GET') {
          res.writeHead(200, { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' })
          res.end(JSON.stringify({ vk: currentVk, name: currentName, mods: currentMods }))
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
            if (!Number.isInteger(next) || next < 1 || next > 255) {
              res.writeHead(400, { 'Content-Type': 'text/plain; charset=utf-8' })
              res.end('vk must be an integer between 1 and 255')
              return
            }
            const label = typeof parsed.name === 'string' && parsed.name.trim() !== ''
              ? parsed.name.trim()
              : `VK 0x${next.toString(16)}`
            const mods = Array.isArray(parsed.mods)
              ? parsed.mods.map(Number).filter((m) => Number.isInteger(m) && m >= 1 && m <= 255)
              : []
            writeHotkey(next, label, mods)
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
    // hotkey.json 故意不删：它是跨重启记忆的用户选择
  }
}

export { DEFAULT_VK }
```

**关键设计**：

| 点 | 做法 |
|---|---|
| `webServer` 可能还没就绪 | 重试最多 20 秒（100ms 一次），不能读一次就放弃 |
| 事件回放 | 页面刷新时如果键正按着，连上就补发一次 `down` |
| 心跳 | 15 秒一条 `: ping`，后台页面被节流时证明连接还活着 |
| 热键换绑不重启 | 写 `hotkey.json`，监听脚本每个 tick 检查 mtime |
| 持久化 | 启动读文件优先于配置默认；卸载时不删 `hotkey.json` |

---

## 6. 页面端：SSE 与热键拾取

### 6.1 SSE 订阅（必须自己管重连）

```js
let hotkeySource = null
let retryTimer = 0
let stopped = false

function schedule() {
  if (stopped || retryTimer) return
  retryTimer = window.setTimeout(() => { retryTimer = 0; open() }, 1500)
}

function open() {
  if (stopped) return
  try { source?.close() } catch {}
  let source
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
    // 关键：先 close，否则失败后的 EventSource 会一直闲置、永不重连
    try { source?.close() } catch {}
    schedule()
  }
  source.onmessage = (message) => onHotkeyEvent(message)
}

function onHotkeyEvent(message) {
  let event
  try { event = JSON.parse(message.data) } catch { return }
  if (event.kind === 'down') { /* 业务开始 */ }
  else if (event.kind === 'up') { /* 业务结束，event.heldMs 是按住时长 */ }
  else if (event.kind === 'cancel') { /* Esc 取消 */ }
}

open()
```

> **为什么不能依赖浏览器自动重连**：插件重载瞬间路由被注销，浏览器重连撞上 404。
> 按 HTML 规范 `EventSource` 收到非 200 响应会 **fail the connection（永久失败，不再重连）**。
> 所以必须自己每 1.5 秒重试。这样**重载插件后页面不用刷新**（改 `client.js` 仍需刷新）。

### 6.2 热键拾取：任意键 + 组合键

```js
/** DOM 事件 → Windows VK 码；返回 undefined 表示该键不能当热键。 */
function vkFromEvent(event) {
  const code = event.code || ''
  const key = event.key || ''
  if (code === 'ControlLeft') return { vk: 0xA2, name: 'left-ctrl' }
  if (code === 'ControlRight') return { vk: 0xA3, name: 'right-ctrl' }
  if (code === 'AltLeft') return { vk: 0xA4, name: 'left-alt' }
  if (code === 'AltRight') return { vk: 0xA5, name: 'right-alt' }
  if (code === 'ShiftLeft') return { vk: 0xA0, name: 'left-shift' }
  if (code === 'ShiftRight') return { vk: 0xA1, name: 'right-shift' }
  const fn = /^F(\d{1,2})$/.exec(key)
  if (fn) {
    const index = Number(fn[1])
    // F13..F24 正常键盘没有；出现说明是系统重映射（如 Copilot 键），不直接绑定
    if (index >= 1 && index <= 12) return { vk: 0x6F + index, name: key }
  }
  if (code === 'ScrollLock') return { vk: 0x91, name: 'scroll-lock' }
  if (code === 'Pause') return { vk: 0x13, name: 'pause' }
  if (code === 'Insert') return { vk: 0x2D, name: 'insert' }
  if (code === 'Home') return { vk: 0x24, name: 'home' }
  if (code === 'End') return { vk: 0x23, name: 'end' }
  if (code === 'PageUp') return { vk: 0x21, name: 'page-up' }
  if (code === 'PageDown') return { vk: 0x22, name: 'page-down' }
  if (code === 'Space') return { vk: 0x20, name: 'space' }
  if (code === 'Tab') return { vk: 0x09, name: 'tab' }
  if (code === 'Enter') return { vk: 0x0D, name: 'enter' }
  if (code === 'Backspace') return { vk: 0x08, name: 'backspace' }
  if (code === 'Delete') return { vk: 0x2E, name: 'delete' }
  if (code === 'ArrowUp') return { vk: 0x26, name: 'up' }
  if (code === 'ArrowDown') return { vk: 0x28, name: 'down' }
  if (code === 'ArrowLeft') return { vk: 0x25, name: 'left' }
  if (code === 'ArrowRight') return { vk: 0x27, name: 'right' }
  if (code === 'ContextMenu') return { vk: 0x5D, name: 'menu' }
  if (code === 'MetaLeft') return { vk: 0x5B, name: 'left-win' }
  if (code === 'MetaRight') return { vk: 0x5C, name: 'right-win' }
  if (key.length === 1) {
    const upper = key.toUpperCase()
    const ascii = upper.charCodeAt(0)
    if (ascii >= 0x30 && ascii <= 0x5A) return { vk: ascii, name: upper }
  }
  // 兜底：浏览器几乎总能给出 Windows 虚拟键码
  const legacy = Number(event.keyCode) || 0
  if (legacy >= 1 && legacy <= 255) {
    const label = key && key.length <= 12 && key !== 'Unidentified' ? key.toLowerCase() : `VK 0x${legacy.toString(16)}`
    return { vk: legacy, name: label }
  }
  return undefined
}
```

**拾取器（支持组合键）**：

```js
let pendingModifier = null
const heldMods = new Map()

// 修饰键用 key + location 判定，不用 event.code（部分键盘 Shift 的 code 为空）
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

const onKeyDown = (event) => {
  event.preventDefault()
  event.stopPropagation()
  if (event.key === 'Escape') { /* 取消拾取 */ return }
  const mod = modifierInfo(event)
  if (mod) {
    heldMods.set(mod.vk, mod.name)
    pendingModifier = mod          // 先挂起：可能是单键，也可能是组合键前缀
    return
  }
  const binding = vkFromEvent(event)
  if (!binding) { /* 提示无法识别 */ return }
  // 组合键前缀取自 heldMods，不用 event.shiftKey（按 Shift 本身时它也恒为 true）
  const mods = [...heldMods.keys()].filter((vk) => vk !== binding.vk)
  const parts = [...new Set(mods.map((vk) => heldMods.get(vk).replace(/^(left|right)-/, '')))]
  let name = parts.length ? `${parts.join('+')}+${binding.name}` : binding.name
  // 笔记本 Copilot 键 = Win+Shift+F23，是一个物理键，显示友好名
  if (binding.vk === 0x86 && mods.includes(0x5B) && mods.includes(0xA0)) name = 'copilot'
  pendingModifier = null
  finish(binding.vk, name, mods)
}

const onKeyUp = (event) => {
  const mod = modifierInfo(event)
  if (!mod) return
  heldMods.delete(mod.vk)
  if (!pendingModifier || pendingModifier.vk !== mod.vk) return
  pendingModifier = null
  finish(mod.vk, mod.name, [])     // 没等到第二键 → 绑定单独修饰键
}

const onBlur = () => { heldMods.clear(); pendingModifier = null }
window.addEventListener('keydown', onKeyDown, true)
window.addEventListener('keyup', onKeyUp, true)
window.addEventListener('blur', onBlur)
```

**必须屏蔽"设定热键的那一次按键"**：

按下热键绑定时，页面 `keydown` 和监听进程的轮询**同时**看到了这一次按键。
监听进程会照常发 `down`/`up`，触发一次业务（如听写会报"没有识别到语音"）。
用宽限期吞掉：

```js
let hotkeyCapturing = false
let hotkeyCaptureEndedAt = 0
const HOTKEY_CAPTURE_GRACE_MS = 800

// SSE 回调最前面（必须在取 target 之前）：
const capturingNow = hotkeyCapturing && Date.now() - hotkeyCaptureEndedAt <= HOTKEY_CAPTURE_GRACE_MS
const inGrace = Date.now() - hotkeyCaptureEndedAt < HOTKEY_CAPTURE_GRACE_MS
if (capturingNow || inGrace) return
```

选择器里**每个出口**都要打时间戳（Esc 取消、不支持的键、绑定成功），
组件卸载时也要 `hotkeyCapturing = false`，否则标志卡住会让热键永久静默失效。

**常用 VK 码**：

| 键 | VK |
|---|---|
| 左 Ctrl / 右 Ctrl | `0xA2` / `0xA3` |
| 左 Alt / 右 Alt | `0xA4` / `0xA5` |
| 左 Shift / 右 Shift | `0xA0` / `0xA1` |
| 空格 / Tab / Enter | `0x20` / `0x09` / `0x0D` |
| F1–F12 | `0x70`–`0x7B` |
| ScrollLock / Pause / Insert | `0x91` / `0x13` / `0x2D` |
| 菜单键 / 左 Win / 右 Win | `0x5D` / `0x5B` / `0x5C` |

---

## 7. 组合键与持久化

### 7.1 持久化格式（唯一真相源）

`<profileDir>\.hotkey-overlay\hotkey.json`：

```json
{"vk":32,"name":"shift+space","mods":[160,161]}
```

- `vk`：主键虚拟键码
- `mods`：必须**同时按住其中之一**的修饰键 VK 列表；空数组或缺省 = 单键
- `name`：界面展示用

> 用数组而不是单个值：让左右 Shift 都能触发，不强迫按哪一侧。

### 7.2 组合键判定（监听脚本）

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

### 7.3 配置层

```js
const HOTKEYS = {
  'right-ctrl': { vk: 0xA3, mods: [] },
  'right-alt': { vk: 0xA5, mods: [] },
  f9: { vk: 0x78, mods: [] },
  f10: { vk: 0x79, mods: [] },
  'shift+space': { vk: 0x20, mods: [0xA0, 0xA1] },
}
const binding = HOTKEYS[String(options.hotkey)] ?? HOTKEYS['right-ctrl']
mountHotkeyBridge(ctx, { vk: binding.vk, mods: binding.mods, hotkeyName: String(options.hotkey) })
```

### 7.4 已知代价

- **Shift+空格 会向当前焦点应用输入一个空格**（与真实按键一样产生字符）。
  若不希望，改用 F9 / 右 Alt 这类不产生字符的键。
- 组合键判定基于 20ms 轮询，极快的"先松修饰键再松主键"会被判为一次抬手。

---

## 8. 排查清单

| 现象 | 可能原因 | 处理 |
|---|---|---|
| 按热键毫无反应 | 监听进程没起来 | 查 `powershell.exe` 命令行是否含 `hotkey-listener` |
| 监听在跑但页面没反应 | `webServer` 未就绪导致路由没注册 | `POST /dsh-hotkey/overlay` 应返回 204；404 说明没注册 |
| 重启 DSH 后彻底失灵 | 同上（旧路由绑在失效端口） | 禁用再启用插件；确认有 webServer 重试逻辑 |
| 浮窗不出现 | `windowsHide: true` 把 WinForms 窗口也隐藏了 | 改为 `windowsHide: false` + `-WindowStyle Hidden` |
| 浮窗有进程无窗口 | 用 `Show()`/`Hide()` 销毁了句柄 | 改用 `Opacity` + 移出屏幕 |
| 浮窗文字是问号 | 状态文件无 BOM 或脚本用 ANSI 读取 | Host 写文件加 `\uFEFF`；脚本显式 UTF8 读 |
| 一次按键触发两次 | 有重复监听进程 | 互斥锁 + spawn 前按命令行清理 |
| 插件重载后浮窗失效 | SSE 撞上 404 后永久失败 | 自己管理 EventSource 重连（§6.1） |
| 重启后热键变回默认 | 启动时被配置覆盖 / 文件被删 | 启动读 `hotkey.json`；卸载时不删它 |
| 设定热键后浮窗报错 | 设定那一下同时触发了业务 | 宽限期丢弃事件（§6.2） |
| 捕获标志卡死、热键永久失效 | 某个出口没复位 `hotkeyCapturing` | 所有出口都复位 + 判断带时间上界 |
| 单键正常、组合键不触发 | listener 没读到 `mods`（旧进程） | 重载插件，确认 `hotkey.json` 有 `mods` |
| 按 Shift 显示 `shift+shift` | 用 `event.code` 判修饰键（部分键盘为空） | 改用 `key` + `location` |
| 按某个键显示 `win+shift+f23` | 笔记本 Copilot 键 = Win+Shift+F23 | 正常现象，显示成 `copilot` 即可 |
| 左右修饰键分不清 | 用了 `event.key` | 必须配合 `event.location` |
| 热键绑定后原键仍生效 | 换键没清 `wasDown` | 换键时 `$script:wasDown = $false` |
| 清理进程把自己杀了 | `CommandLine -match 'hotkey-overlay'` 匹配到自身 | 用 `hotkey-overlay\.ps1`（带 `.ps1`） |

---

## 9. 验证方法（不用真人按键）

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

另开一个进程订阅 `GET /dsh-hotkey/events`，应看到：

```
: connected
data: {"kind":"down","time":...}
data: {"heldMs":1188,"time":...,"kind":"up"}
```

**反向用例**：只注入空格（不按 Shift），必须没有任何事件。

> `Add-Type` 的 C# 代码必须用 here-string `@"..."@`；写在 `-Command` 里引号转义很容易失败，
> 稳妥做法是写成 `.ps1` 文件再用 `-File` 执行。

**读/写当前热键**：

```powershell
# 读
Invoke-WebRequest -Uri 'http://127.0.0.1:<端口>/dsh-hotkey/hotkey' -UseBasicParsing | Select-Object -Expand Content
# 写
Invoke-WebRequest -Uri 'http://127.0.0.1:<端口>/dsh-hotkey/hotkey' -Method POST `
  -Body '{"vk":165,"name":"right-alt","mods":[]}' -ContentType 'application/json' -UseBasicParsing
```

---

## 10. 验收清单

1. 插件启用后有且仅有 1 个 `hotkey-listener` + 1 个 `hotkey-overlay`。
2. `POST /dsh-hotkey/overlay` 返回 **204**；`GET /dsh-hotkey/events` 返回 200 且立即收到 `: connected`。
3. 模拟按下/松开热键，SSE 收到 `down` 和 `up`（含正确 `heldMs`）。
4. 推送可见状态后，屏幕角落出现深色浮窗，中文正常。
5. 切到别的窗口（DSH 失焦），热键照常触发。
6. 界面里点热键按钮 → 按任意键/组合键 → 立即改绑，`GET /dsh-hotkey/hotkey` 返回新值，**不重启进程**。
7. 改绑后旧热键不再触发。
8. 设定热键那一下**不触发**业务。
9. 重启 DSH 后热键仍是上次选的（`hotkey.json` 保留）。
10. 重载插件后 SSE 自动重连（页面不刷新也能继续收到事件）。
11. 禁用插件后两个进程都消失，无窗口残留。

---

## 11. 已知限制

- **仅 Windows**：`GetAsyncKeyState` 与 WinForms 都是 Windows API。
- **DSH 完全退出后热键无效**：监听进程随插件启停。
- **每次触发会重置浮窗历史**：由业务决定；浮窗本身只是渲染 `lines`。
- **浮窗不可拖动、不可调大小**：位置靠配置项改。
- **多会话并发**：热键写入的是"最后激活的会话"，由业务侧记录目标。
- **改 `client.js` 仍需刷新页面**（新前端要加载）；改 Host 侧/重载插件不用刷新。
