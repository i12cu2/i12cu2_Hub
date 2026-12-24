# WezTerm 配置改造交接记录

- 生成方式：由会话内的实际操作整理，**所有"原值"均与原始 zip 重新 diff 验证过**，不是凭记忆填写
- **脱敏说明**：本文档已抹除全部绝对路径（盘符、用户目录、安装目录），只保留文件名和下面的占位符；注册表键路径保留（不含个人信息）。注册表值里的可执行文件路径同样以占位符表示，接手后需替换成自己的实际路径。
- 本次会话对数据盘（非系统盘）只写了本文档一个文件：先新建，之后按用户要求陆续补写 4.4（`.bat` 关联）与 4.7（右键粘贴）等节。目录里原有的两个 zip 与一个安装器未被修改或删除，盘上其它任何文件都没动。

## 占位符对照

| 占位符 | 含义 | 怎么确认自己的实际值 |
|--------|------|----------------------|
| `<CFG>` | WezTerm 配置目录（Lua 里的 `wezterm.config_dir`） | 在 `wezterm.lua` 顶部临时加 `wezterm.log_info(wezterm.config_dir)`，重启后按 `F12` 看调试浮层 |
| `<HOME>` | 用户主目录（`wezterm.home_dir`，即 `%USERPROFILE%`） | 同上 |
| `<WZT>` | WezTerm 安装目录（内含 `wezterm.exe` / `wezterm-gui.exe` / `wezterm-mux-server.exe`） | 看快捷方式目标，或任务管理器里 wezterm-gui 的打开文件位置 |
| `<BIN>` | 本次新建的两个包装脚本 `wezterm-run-py.ps1`、`wezterm-run-bat.ps1` 所在目录 | —— |
| `<IMGBAK>` | 默认壁纸被挪去存放的文件夹（名字是 `wezterm-backdrops-default`，放在图片目录下） | —— |
| `<源包>` | `KevinSilvester_wezterm-config@052853e.zip` | 交接方提供的原始包 |

---

## 一、结论速览

| # | 目标 | 状态 | 改动落点 |
|---|------|------|----------|
| 1 | 把 KevinSilvester 的 wezterm-config 载入本机 | 完成 | `<CFG>` 全量铺开 |
| 2 | 消除启动报错（字体缺失 / shell 不存在） | 完成 | `config/fonts.lua`、`config/launch.lua` |
| 3 | 双击 `.py` 时在 WezTerm 里运行，跑完窗口保留 | 完成 | HKCU 注册表 + 脚本 `wezterm-run-py.ps1` |
| 3b | 右键菜单加"在 WezTerm 中运行" | 完成 | HKCU `SystemFileAssociations\.py\shell\WezTermRun` |
| 4 | 背景改成一张固定照片 | 完成 | `backdrops\cherry-blossom-night.png` + `utils/backdrops.lua` 两处 |
| 5 | 启动不再强制最大化，改为记住上次关闭时的窗口大小 | 完成 | 删 `gui-startup.lua` 的 `maximize()` + 新增 `events/window-size.lua` |
| 6 | 双击 `.bat` / `.cmd` 也在 WezTerm 里跑，且工作目录仍是脚本所在目录 | 完成 | HKCU `batfile` / `cmdfile` + 脚本 `wezterm-run-bat.ps1` |
| 7 | 鼠标右键粘贴剪贴板（补回原始终端的手感） | 完成 | `config/bindings.lua` 的 `mouse_bindings` 新增一条 |

改完之后 `wezterm show-keys` / `wezterm ls-fonts` 均为 0 error。

---

## 二、环境事实

| 项 | 值 |
|----|----|
| WezTerm 版本 | `20240203-110809-5046fc22`（稳定版） |
| 安装位置 | `<WZT>` |
| 配置目录 | `<CFG>`（入口文件 `wezterm.lua`） |
| 配置来源 | `<源包>`（解压后顶层目录名 `wezterm-config-master`） |
| 兼容性 | 该配置要求 WezTerm ≥ 20240101，本机版本满足 |
| 系统 | Windows 11、x64 |
| 可用 shell | PowerShell 5.1、cmd、Git Bash（`bash.exe`）。**注意**本机 Git 安装目录名是单数 `Program File` 而非 `Program Files`，填路径时别照抄常规写法 |
| 不存在的 shell | pwsh / nushell / fish / elvish / msys2；WSL 里只有 `docker-desktop` 这一个发行版 |
| Python 入口 | `py.exe`（系统 PATH 里的 Python 启动器） |

### 本机 WezTerm 版本的能力边界（实测，不是猜测）

用 `--config name=value` 是否被拒 + 二进制字符串两种方式探测过：

- **不存在**：`remember_window_size`、`window_origin`、`inner_width`/`inner_height`、`gui-window-close` 事件、`wezterm dump-config` 子命令、`mouse_binding_falls_through`（鼠标绑定透传给程序的开关）、`copy_on_select`
- **存在**：`initial_cols`/`initial_rows`、`window_state`（部分）、`wezterm.on('window-resized')`、`Window:get_dimensions()`、`Window:set_inner_size()`、`Window:set_position()`、`mouse_bindings`（`MouseBinding`）、`act.PasteFrom('Clipboard')`、`Pane:is_alt_screen_active()`、Lua `io.open` 读写

第 5 项的"尺寸记忆"之所以要自己写 Lua，就是因为 `remember_window_size` 在这个 build 里根本没有。

---

## 三、配置载入（改动 1）

`<源包>` 内容原样解压到 `<CFG>`，保留作者的分层结构：

```
wezterm.lua                 入口，注册事件 + 组装 config 模块
config/{init,appearance,bindings,domains,fonts,general,launch}.lua
colors/custom.lua           Catppuccin Mocha 配色
events/{left-status,right-status,tab-title,new-tab-button,window-size,gui-startup}.lua
utils/{backdrops,cells,gpu-adapter,math,opts-validator,platform,str}.lua
backdrops/                  背景图扫描目录（默认目录，由 utils/backdrops.lua:28 决定）
```

未做改动、原样保留的文件里，有几个需要关注的在第六节"遗留"点名。

---

## 四、逐项改动明细

### 4.1 `config/fonts.lua` —— 消掉启动字体警告（改动 2a）

```diff
-local font_family = 'JetBrainsMono Nerd Font'
+local font_family = 'JetBrains Mono'
```

- 原因：本机没装 `JetBrainsMono Nerd Font`，每次启动弹 "Unable to load a font"
- 决策：不额外下载 Nerd Font，直接用系统里已有的内置 **JetBrains Mono**
- 副作用：Nerd Font 专有码位的图标（tab/状态栏那些）**可能显示成方框**。要彻底解决就装 Nerd Font 再把这行改回去
- 顺带记录：`font_size = platform.is_mac and 12 or 9.75`（作者原值，偏小，未动）

### 4.2 `config/launch.lua` —— Windows 分支换成本机真实存在的 shell（改动 2b）

```diff
 if platform.is_win then
-   options.default_prog = { 'pwsh', '-NoLogo' }
+   options.default_prog = { 'powershell', '-NoLogo' }
    options.launch_menu = {
-      { label = 'PowerShell Core', args = { 'pwsh', '-NoLogo' } },
-      { label = 'PowerShell Desktop', args = { 'powershell' } },
+      { label = 'PowerShell', args = { 'powershell', '-NoLogo' } },
       { label = 'Command Prompt', args = { 'cmd' } },
-      { label = 'Nushell', args = { 'nu' } },
-      { label = 'Msys2', args = { 'ucrt64.cmd' } },
       {
          label = 'Git Bash',
-         args = { '<原作者的 scoop 安装路径>/bin/bash.exe' },
+         args = { '<本机 bash.exe 的完整路径>' },
       },
    }
```

- 原因：作者机器上的 `pwsh` / `nu` / `ucrt64.cmd` 本机全无，`default_prog` 指向 `pwsh` 会导致终端根本开不起来；Git Bash 那行原本是作者的 scoop 路径
- 注：diff 右侧的原文是带盘符的实际路径，此处按脱敏要求替换成占位说明，接手时填自己机器上的 `bash.exe` 全路径（注意 `Program File` 那个单数目录名）
- 回滚：整文件用 `<源包>` 里的 `config/launch.lua` 覆盖即可

### 4.3 `.py` 双击/右键 → WezTerm（改动 3 / 3b）

**背景约束**：Windows 11 的"默认终端应用程序"只能选 Console / Windows Terminal，WezTerm 没有实现 delegated-terminal provider，**不可能**通过那条路接管。所以走"改文件关联的 launch command"。

#### 4.3.1 新增包装脚本

文件：`wezterm-run-py.ps1`（放在 `<BIN>`，目录本身也是新建的）：

```powershell
param(
    [Parameter(Mandatory = $true, Position = 0)]
    [string]$Script
)

py $Script

Write-Host ''
Write-Host ('[exit {0}] {1}' -f $LASTEXITCODE, $Script) -ForegroundColor Yellow
```

- `-NoExit` 由注册表那一侧提供，脚本本身只负责跑 + 打印退出码 → 满足"跑完保留窗口"的要求
- 依赖 `py.exe` 在 PATH 里（当前成立）

#### 4.3.2 注册表（**全部写在 HKCU，不需要管理员权限**）

下表中的 `<WZT>` / `<BIN>` 必须替换成接手机器的实际路径，否则不会生效：

| 键 | 值 |
|----|----|
| `HKCU\Software\Classes\Python.File\shell\open\command` (默认) | `"<WZT>\wezterm-gui.exe" start -- powershell -NoLogo -NoExit -File "<BIN>\wezterm-run-py.ps1" "%L"` |
| `HKCU\Software\Classes\SystemFileAssociations\.py\shell\WezTermRun` (默认) | `在 WezTerm 中运行` |
| `...\WezTermRun\Icon` | `"<WZT>\wezterm-gui.exe"` |
| `...\WezTermRun\command` (默认) | `"<WZT>\wezterm-gui.exe" start -- powershell -NoLogo -NoExit -File "<BIN>\wezterm-run-py.ps1" "%1"` |

**原始值（只读记录，HKLM 侧从未被改动）**：

```
HKLM\SOFTWARE\Classes\Python.File\shell\open\command = "py.exe 的完整路径" "%L" %*
```

即：HKCU 只是同名覆盖，删掉 HKCU 那个键就自动回落到 Python 启动器，属于完全可逆的操作。

要点说明：
- `open\command` 用 `%L`（长路径，交给 shell 时展开为绝对路径）；右键 verb 用 `%1`
- HKLM 与 HKCU 的 `Software\Classes` 是按键合并、HKCU 优先；`editwithidle` 等其它子键未受影响
- 写完后调用过 `SHChangeNotify(1006080, 1000, NULL, NULL)` 刷新关联缓存
- **坑（已踩过）**：PowerShell 的 `HKCR:` 驱动器只映射到 `HKLM\Software\Classes`，看不到 HKCU 的覆盖值；校验必须用 `[Microsoft.Win32.Registry]::ClassesRoot`
- **坑（已踩过）**：中文菜单文字写进无 BOM 的 UTF-8 `.ps1`，在 PowerShell 5.1 下会乱码；改用 `[regex]::Unescape('\u5728 WezTerm \u4e2d\u8fd0\u884c')` 生成，落盘的 REG_SZ 是正确的（用 `GetValue` 复核过）
- Win11 右键默认藏在新式菜单里，要点"显示更多选项"才能看到那条 verb

#### 4.3.3 撤销（由接手方自行执行）

```bat
reg delete "HKCU\Software\Classes\Python.File\shell\open" /f
reg delete "HKCU\Software\Classes\SystemFileAssociations\.py\shell\WezTermRun" /f
```

删完再触发一次 `SHChangeNotify`（或注销重登），关联即回到 `py.exe`。

### 4.4 双击 `.bat` / `.cmd` → WezTerm（改动 6，与 4.3 同一手法）

**为什么必须单独做**：`.bat` 走独立的 ProgID `batfile`，`.cmd` 走 `cmdfile`，改 `.py` 一点都波及不到它们。更关键的是两者的原生关联值都是 `"%1" %*` —— **这里没有可替换的解释器**：bat 自己就是被执行的那个进程，控制台窗口是系统在"给它分配控制台"的那一刻按默认终端给出的。WezTerm 不实现 delegated-terminal provider，所以不存在任何全局开关能把 bat 导进来；唯一路子仍是 4.3 那招——把启动动作换成 `wezterm-gui start`，让 cmd 变成 WezTerm 的子进程。

#### 4.4.1 新增包装脚本

文件：`wezterm-run-bat.ps1`（放在 `<BIN>`，与 4.3.1 同目录）：

```powershell
param(
    [Parameter(Mandatory = $true, Position = 0)]
    [string]$Script
)

$dir = Split-Path -Parent $Script
if ($dir) { Set-Location $dir }

& $env:ComSpec /c $Script @args

Write-Host ''
Write-Host ('[exit {0}] {1}' -f $LASTEXITCODE, (Split-Path -Leaf $Script)) -ForegroundColor Yellow
```

- `& $env:ComSpec /c` 是显式创建 cmd 子进程，**不经过 ShellExecute**，因此不会二次命中刚改的 `batfile` 关联而递归开新窗（实测：一次双击只多出一个 wezterm-gui 进程）
- 先 `Set-Location $dir` 是为了补回原生双击的"工作目录 = 脚本所在目录"语义，原因见 4.4.3

#### 4.4.2 注册表（同样全在 HKCU，不需要管理员）

| 键 | 值 |
|----|----|
| `HKCU\Software\Classes\batfile\shell\open\command` (默认) | `"<WZT>\wezterm-gui.exe" start -- powershell -NoLogo -NoExit -File "<BIN>\wezterm-run-bat.ps1" "%L"` |
| `HKCU\Software\Classes\cmdfile\shell\open\command` (默认) | 同上（两个 ProgID 用的是同一条命令） |

**原始值（只读记录，HKLM 侧从未改动）**：

```
HKLM\SOFTWARE\Classes\batfile\shell\open\command  = "%1" %*
HKLM\SOFTWARE\Classes\cmdfile\shell\open\command  = "%1" %*
```

写完同样调用过 `SHChangeNotify(1006080, 1000, NULL, NULL)`。`<WZT>` 展开后含空格（`Program Files`）也没问题，外层引号已覆盖。

#### 4.4.3 踩坑记录（**接手前最值得看的一条**）

第一版没包装脚本，直接写成：

```
"<WZT>\wezterm-gui.exe" start -- cmd /k "%L"
```

实测双击后：宿主确实是 WezTerm（`TERM_PROGRAM=WezTerm`）、带空格的文件名也被 `%L` 完整还原、`cmd /k` 让窗口留在原地——看起来是成功的。但 `%cd%` 打印出来是**用户主目录，而不是 bat 所在目录**。原因是 wezterm 的 `start` 按自己的 `default_cwd`（默认主目录）起进程，把 shell 传进来的工作目录丢掉了。

后果：任何依赖相对路径的批处理会当场失败，比如 `call sub\other.bat`、`type config.ini`、`for %%f in (*.txt)`。只有开头就写 `cd /d %~dp0` 的脚本不受影响（`%~f0` 本身是对的）。

修法就是 4.4.1 那层包装：先 `Set-Location` 到脚本目录再执行。改完实测 `%cd%` = bat 所在目录。

#### 4.4.4 与原生行为的差异

- 跑完停在 **PowerShell 提示符**（承载 shell 是 `powershell -NoExit`），不是原生的 cmd 提示符。想在里面继续敲 cmd 语法，可以在包装脚本末尾再拉起一个 `cmd /k`（**此改法未实测**）
- **"以管理员身份运行"不受影响**，仍走 `shell\runas`，开的是系统终端（见遗留 12）
- 和 `.py` 一样：因为 `wezterm cli` 在本机连不上（见遗留 4），每次双击都是新实例新窗口，不会并入已开着的窗口变新标签

#### 4.4.5 撤销

```bat
reg delete "HKCU\Software\Classes\batfile\shell\open" /f
reg delete "HKCU\Software\Classes\cmdfile\shell\open" /f
```

### 4.5 固定背景照片（改动 4）

问：背景能不能改成一张固定照片？答：能，而且不用改任何逻辑 —— `utils/backdrops.lua:146` 的 `math.random(#self.images)` 在图片只有 1 张时恒等于选中它，所有热键也不会越界。

- 照片被**复制**（不是移动，因为源文件在会被清理的临时目录里）到：`<CFG>\backdrops\cherry-blossom-night.png`（2220×1356，4,174,608 字节）
- `<源包>` 自带的 16 张默认壁纸**移动到** `<IMGBAK>`（没有删除，原样挪回 `backdrops\` 即可恢复随机壁纸）

`utils/backdrops.lua` 的 `_gen_opts()` 两处改动：

```diff
       table.insert(bg_opts, {
          source = { File = self.images[self.current_idx] },
          horizontal_align = 'Center',
+         vertical_align = 'Middle',
       })
@@
          vertical_offset = '-10%',
          horizontal_offset = '-10%',
-         opacity = 0.96,
+         opacity = 0.55,
```

- `opacity` 那一层是**压在图片上面的深色遮罩**（作者原值 0.96 几乎不透明，照片基本看不见）。调到 0.55 后照片清晰、文字仍可读。嫌照片抢戏就往 0.75~0.85 调，嫌文字对比度低就往 0.7 调
- `vertical_align = 'Middle'`：默认是 `Top`，竖图会顶到上面导致下半截只剩纯色
- 图片层没写 `width`/`height`，走 WezTerm 默认的 `"Cover"`（等比放大铺满后裁切），所以任何窗口比例都不会出现黑边
- 彻底回到随机壁纸的做法：16 张挪回来、照片挪走、`opacity` 改回 `0.96`

### 4.6 取消强制最大化 + 窗口尺寸记忆（改动 5）

`events/gui-startup.lua`：

```diff
 local wezterm = require('wezterm')
 local mux = wezterm.mux
+local window_size = require('events.window-size')
 
 M.setup = function()
    wezterm.on('gui-startup', function(cmd)
       local _, _, window = mux.spawn_window(cmd or {})
-      window:gui_window():maximize()
+      local gui = window:gui_window()
+
+      if gui then
+         window_size.restore(gui)
+      end
    end)
```

`wezterm.lua` 注册持久化端（顺序很重要，必须在 `gui-startup` 之前）：

```diff
 require('events.new-tab-button').setup()
+require('events.window-size').setup()
 require('events.gui-startup').setup()
```

**新增文件** `<CFG>\events\window-size.lua`（全文）：

```lua
local wezterm = require('wezterm')

local state_file = wezterm.home_dir .. '/.wezterm-window-size'
local last_saved

local M = {}

local function load()
   local f = io.open(state_file, 'r')
   if not f then
      return nil
   end

   local content = f:read('a')
   f:close()

   if not content then
      return nil
   end

   local w, h = content:match('(%d+)%s+(%d+)')
   if not w then
      return nil
   end

   return tonumber(w), tonumber(h)
end

---Remember the size of the window that was just resized
function M.setup()
   wezterm.on('window-resized', function(window)
      local dims = window:get_dimensions()
      local key = dims.pixel_width .. 'x' .. dims.pixel_height

      if dims.pixel_width < 1 or dims.pixel_height < 1 or key == last_saved then
         return
      end

      local f = io.open(state_file, 'w')
      if f then
         f:write(dims.pixel_width .. ' ' .. dims.pixel_height)
         f:close()
         last_saved = key
      end
   end)
end

---Apply the remembered size to a freshly created gui window
---@param window Window wezterm gui `Window`
function M.restore(window)
   local w, h = load()
   if w then
      window:set_inner_size(w, h)
   end
end

return M
```

- 机制：`window-resized` 每次尺寸变化就把像素宽高写进 `<HOME>` 下的状态文件 `.wezterm-window-size`（纯文本，当前内容 `1400 850`；删掉它就回到系统默认尺寸）；`gui-startup` 创建新窗口后读回来 `set_inner_size`
- 这个 build 没有 `gui-window-close` 事件，所以采用"边拖边存"而不是"关闭时存"；`last_saved` 做去重，避免拖一次窗口写几百次盘

### 4.7 鼠标右键粘贴剪贴板（改动 7）

`config/bindings.lua` 的 `mouse_bindings` 数组末尾追加一条，原有的 CTRL+左键开链接不动：

```lua
{
   event = { Down = { streak = 1, button = 'Right' } },
   mods = 'NONE',
   action = act.PasteFrom('Clipboard'),
},
```

- 动机：原始终端里右键就是粘贴，换到 WezTerm 后这个肌肉记忆断了。`CTRL+SHIFT+V` 本来就有，这条纯粹补手感
- 为什么只能这么写：这个 build 没有"右键粘贴"之类的现成开关，必须落到 `mouse_bindings`。事件形状是 `{ Down = { streak = 1, button = 'Right' } }`（或 `Up`），`mods = 'NONE'` 表示不带任何修饰键
- 生效方式：`automatically_reload_config = true`（见 `config/general.lua`），改完不用重启窗口

**探针验证**（临时配置文件加载 `config/bindings.lua` 后打印注册结果，用完删除）：

```
MB_COUNT=2
MB1 Up/Left    mods=CTRL  action=type:string
MB2 Down/Right mods=NONE  action=table:PasteFrom=Clipboard
```

MB1 是原绑定、MB2 是新增，说明两条都在且没互相顶掉。两个踩坑点：

- `wezterm show-keys` **不打印鼠标绑定**，所以光看它无法确认这条有没有注册上，必须用探针
- `act.OpenLinkAtMouseCursor` 解析出来是 string 而不是 table，探针里对它调 `pairs()` 会抛错并让整份配置回落到默认值——**判断依据是输出顶部写的是 `Default key table` 还是 `Leader: ...`**。第一版探针就死在这里，看着像"配置没生效"其实是探针自己炸了

**已知代价（重要）**：本 build 没有 `mouse_binding_falls_through`（实测报 "not a valid Config field"），所以绑上右键之后，开启鼠标捕获的程序（vim / fzf / htop 的鼠标模式）里的右键可能被这条粘贴吃掉，而不是交给程序本身。真碰到就改用 `pane:is_alt_screen_active()` 做门控（该方法在本 build 存在）：主屏才粘贴，alt-screen 放行。

**没补的另一半语义**：原始终端"有选区时右键 = 复制"没做。等价做法是开 `copy_on_select`，但本 build 明确不认这个字段（见第二节能力边界）。

---

## 五、验证记录

| 验证项 | 手段 | 结果 |
|--------|------|------|
| 配置语法 | `wezterm show-keys` | exit 0，0 error |
| 字体解析 | `wezterm ls-fonts` | 命中系统 JetBrains Mono，无 fallback 警告 |
| 无头模式下 `wezterm.gui.screens()` | 直接调用 | 返回 nil（所以尺寸守卫不能依赖 screens） |
| `remember_window_size` 是否存在 | 二进制字符串 grep + `--config remember_window_size=true` 被拒 | 确认此 build 不支持 |
| Lua 正则 `(%d+)%s+(%d+)` 能否解析状态文件 | 独立 Lua 探针打印捕获组长度与字节 | 首次探针结果自相矛盾，重跑确认两个捕获组都正常，Lua 5.4 行为可靠 |
| 关联是否真的生效 | 读 `[Microsoft.Win32.Registry]::ClassesRoot` 合并视图 | 解析到 wezterm-gui 那条命令，`editwithidle` 仍在 |
| 尺寸记忆是否落盘 | 看状态文件的 mtime 与内容 | 进程启动约 1s 后文件被写（21:40:13，内容仍 `1400 850`），关闭时二次落盘正常 |
| `.bat` 的宿主与参数展开 | 让测试 bat 把 `%~f0` / `%cd%` / `%TERM_PROGRAM%` / `%WT_SESSION%` 写进临时文件 `wezt_bat_proof.txt`，再用 Explorer 的打开路径触发 | `TERM_PROGRAM=WezTerm`、`WT_SESSION` 为空、含空格的文件名被完整还原 |
| `.bat` 的工作目录 | 同上 | 第一版落在主目录（缺陷，见 4.4.3）；加 `Set-Location` 后为脚本所在目录 |
| 不递归开窗 | 前后统计 wezterm-gui 进程数 | 一次双击只多出一个实例；脚本跑完窗口仍存活（`-NoExit` 生效），无残留 cmd 子进程 |
| 右键粘贴是否注册 | 临时探针配置加载 `config/bindings.lua` 并打印 `mouse_bindings` | `MB2 Down/Right mods=NONE action=PasteFrom=Clipboard`，且 `MB1 Up/Left mods=CTRL` 仍在 |
| 选项是否存在 | `--config name=value` 逐条试探，用 `font_size` 做对照组（通过） | `mouse_binding_falls_through`、`copy_on_select` 均被拒："is not a valid Config field" |
| 端到端观感（窗口是否 1400×850、`.py` / `.bat` 是否在 WezTerm 里跑、右键是否粘贴） | —— | **由用户本人验证**（本机约定：修复结果不代判断） |

测试脚本保留在交接会话的工作区里，双击即可自测：

- `_probe.py`：打印 `hello from wezterm wrapper` 和 `argv`，测第 3 项
- `_probe space.bat`：**文件名故意带空格**，用来压测 `%L` 展开和引号嵌套；它会把宿主与 cwd 信息写进临时文件 `wezt_bat_proof.txt`，测第 6 项

---

## 六、已知限制与遗留（**没做的事，接手前必读**）

1. **只记尺寸，不记位置**。这个 build 没有 `window_origin`，`Window` 也没有 `get_position`，读不回上次坐标。要固定位置只能在 `restore()` 里硬编码 `window:set_position(x, y)`。
2. **只对每个进程的第一个窗口生效**。`gui-startup` 只在首个窗口触发，后续 `ALT+T` 新标签、`ALT+N` 新窗口都不会套用记忆尺寸。
3. **最大化状态下关闭会把近全屏尺寸写进状态文件**（例如 2560×1350 之类），下次启动拿到的就是接近全屏而不是上次手动调的尺寸。当前没加判断守卫；要修就在 `window-resized` 里检查 `window:get_dimensions().is_maximized` 后跳过写入。
4. **`wezterm cli` 在本机连不上**，报 `failed to connect to Socket("gui-sock-<pid>")`。后果是注册表里那个 `wezterm-gui.exe start` 每次都新起一个实例，不会把 `.py` / `.bat` 塞进已经开着的窗口变成新标签。属于 WezTerm 单实例 / mux 在本机的已知不通状态。
5. **`config/domains.lua` 还是原作者的私人配置，未清理**：`username` 写的是原作者自己的用户名、`ssh:wsl` 指向 localhost、`wsl:ubuntu-fish` / `wsl:ubuntu-bash` 指向本机**不存在**的 Ubuntu 发行版。`config/bindings.lua:67` 的 `ALT+CTRL+T` 就绑在这个不存在的域上，按了会报错。
6. **`config/appearance.lua` 保留 `front_end = 'WebGpu'` + `webgpu_power_preference = 'HighPerformance'`**，会主动拉独显，笔记本上影响续航。
7. **`config/bindings.lua:124` 的 `ALT+CTRL+Enter` 是单向 `window:maximize()`**，再按不会还原；现在启动不再自动最大化，这条更容易被反复按到，建议改成 maximize/restore 互切。
8. **`wezterm.exe` 不在 PATH**，命令行里只能用全路径调用。
9. **VS Code / Code Runner 的输出仍走它的集成终端**，没接到 WezTerm（当时未选这个接入方式）。
10. 没有安装 Nerd Font，部分图标可能显示为方框（见 4.1）。
11. 键位沿用作者的方案：`SUPER = ALT`（Windows 上刻意避开 Win 键），`LEADER = ALT+CTRL+Space`。
12. **`.bat` / `.cmd` 的"以管理员身份运行"没有被接管**——它走 `batfile\shell\runas` / `cmdfile\shell\runas`，仍旧开系统终端。要做到一致得再覆盖 runas 分支，但那会牵动 UAC 提权流程，风险高于收益，暂未做。
13. **`batfile\shell\open\command` 是恶意软件的经典持久化位置**，安全软件可能对这条改动告警。出现异常时按第八节 3) 的两条 `reg delete` 回滚即可，HKLM 从未改动。
14. **bat 跑完停在 PowerShell 提示符**而不是 cmd 提示符（见 4.4.4）。习惯在窗口里继续敲 cmd 语法的话需要适应，或按 4.4.4 的说明自行调整包装脚本。
15. **右键粘贴会吃掉鼠标捕获程序的右键**。本 build 没有 `mouse_binding_falls_through`，所以 vim / fzf / htop 之类开启鼠标模式后的右键可能不再交给程序。退路见 4.7 的 `is_alt_screen_active()` 门控，目前未加。
16. **"有选区时右键 = 复制"这半截语义没补**，因为 `copy_on_select` 在本 build 不是有效字段（见第二节能力边界），需要等价方案得另找路子。

---

## 七、建议的下一步（按性价比排序）

1. 清 `config/domains.lua`：删掉 `wsl:ubuntu-fish` 相关域，同时改掉 `bindings.lua:67`，否则 `ALT+CTRL+T` 是个哑键
2. 给 `window-resized` 加"最大化时不落盘"守卫（见限制 3）
3. `ALT+CTRL+Enter` 改成最大化/还原互切
4. 把 WezTerm 安装目录加进用户 PATH
5. 想要图标完整显示，就装 JetBrainsMono Nerd Font 并回滚 4.1
6. `font_size = 9.75` 按自己眼睛调

---

## 八、回滚总清单（全部可逆）

```
# 1) 配置改动：用 <源包> 里的同名文件覆盖即可
#    涉及文件：config/fonts.lua, config/launch.lua, utils/backdrops.lua,
#             events/gui-startup.lua, wezterm.lua, config/bindings.lua
#    本次新增（直接删）：events/window-size.lua, backdrops/cherry-blossom-night.png
#    运行时状态文件（直接删）：<HOME> 下的 .wezterm-window-size
#    默认壁纸（从 <IMGBAK> 挪回来）：backdrops\

# 2) .py 关联
reg delete "HKCU\Software\Classes\Python.File\shell\open" /f
reg delete "HKCU\Software\Classes\SystemFileAssociations\.py\shell\WezTermRun" /f
#    包装脚本（直接删）：<BIN> 下的 wezterm-run-py.ps1

# 3) .bat / .cmd 关联
reg delete "HKCU\Software\Classes\batfile\shell\open" /f
reg delete "HKCU\Software\Classes\cmdfile\shell\open" /f
#    包装脚本（直接删）：<BIN> 下的 wezterm-run-bat.ps1
```

改动全部落在系统盘的用户配置目录与 HKCU 注册表；数据盘上除本文档外没有任何新增或修改；HKLM 未写入（全程非管理员）；未删除任何文件（默认壁纸是移动，不是删除）。

---

## 九、键位速查（`config/bindings.lua`，`disable_default_key_bindings = true`）

| 键 | 作用 |
|----|------|
| `F1` / `F2` / `F3` / `F4` / `F5` | 复制模式 / 命令面板 / 启动器 / 标签切换 / 工作区 |
| `ALT+N` / `ALT+W` / `ALT+T` | 新窗口 / 关当前面板 / 新标签 |
| `ALT+\` 、 `ALT+CTRL+\` | 垂直 / 水平分屏 |
| `ALT+CTRL+H J K L` | 方向切面板；`ALT+CTRL+P` 交换面板 |
| `ALT+Enter` | 面板缩放 |
| `ALT+U` / `ALT+D` | 上下滚 5 行 |
| `ALT+/` `,` `.` | 随机背景 / 上一张 / 下一张（只剩 1 张图时都无效果） |
| `ALT+B` | 焦点模式（关掉背景，纯色） |
| `ALT+CTRL+T` | ⚠️ 指向不存在的 WSL 域，见遗留 5 |
| `ALT+CTRL+Space` 然后 `f` / `p` | 字体缩放 / 面板尺寸调整的二级键表 |
| `CTRL+SHIFT+C` / `CTRL+SHIFT+V` | 复制 / 粘贴 |
| `CTRL+单击` | 打开链接 |
| 鼠标右键 | 粘贴剪贴板（本次新增，见 4.7） |
