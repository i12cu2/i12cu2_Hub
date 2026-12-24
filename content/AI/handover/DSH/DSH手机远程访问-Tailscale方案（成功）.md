# DSH 手机远程访问 · Tailscale 方案（✅ 成功）

> **状态**：✅ **成功，已端到端验证可用**。手机在 4G 等任意网络下，能远程访问电脑上的 DeepSeek Harness。
> **验证时间**：2026-12-16（手机 4G 下成功收发消息）。
> **验证基线**：DSH 0.3.0-rc.1（Desktop 版）、`dsh-plugin-mobile-gateway` 0.13.0、Tailscale 1.106.4、Node 24.9+、pnpm。
> **用途**：让一台全新的 Windows 电脑 + 一个 AI（或人）照着本文档，从零复现「手机远程访问电脑上的 DSH」。
> **约定**：文中 `<电脑Tailscale地址>`、`<手机设备名>`、`<WebUI端口>` 等尖括号内容是占位符，替换成本机实际值。

---

## 1. 这套方案是什么

**目标**：手机 App（Whaleness）连上电脑上的 DSH，能聊天、发任务、看执行过程、审批、传文件；手机**不要求与电脑同一 WiFi**。

**架构（三段式）**：

```
手机 App（Whaleness / Android・iOS）
        │  WebSocket  ws://<电脑Tailscale地址>:3081/ws/mobile
        ▼
    虚拟私有网络 Tailscale（两端登录同一账号，组成一个 tailnet）
        │
        ▼
 电脑上的 DSH Desktop + 插件 dsh-plugin-mobile-gateway
        │  插件在内网 0.0.0.0:3081 上开一个只认 /ws/mobile 的监听
        ▼
   真正干活的 DSH（本机 127.0.0.1:<WebUI端口>）
```

**关键点**：
- 插件提供**局域网监听（TCP 3081）**，对所有网卡生效，所以 Tailscale 的虚拟网卡（100.x.x.x）也能打到它。
- 手机与电脑只要**同属一个 tailnet**，无论各自在什么网络（4G、别人家 WiFi），都能互通；Tailscale 负责打洞或中继。
- App 里保存的是**电脑的** Tailscale 地址，不是手机自己的。

> 本文档只讲**成功的 Tailscale 方案**。本环境另试过 Cloudflare Quick Tunnel，已判定失败，与本方案无关。

---

## 2. 前置条件

| 项目 | 要求 | 检查命令 |
|---|---|---|
| 操作系统 | Windows 10/11 x64 | — |
| DSH | Desktop 版，已能正常打开并聊天 | 看窗口标题/关于页 |
| Node.js | `>= 24.9`（插件要求） | `node --version` |
| pnpm | 可用 | `pnpm --version` |
| 账号 | Tailscale 账号一个（手机、电脑登录同一个） | — |
| 手机 App | Whaleness（Android 7.0+ / iOS 16.1+） | 应用商店/GitHub Releases |

> **重要**：确认「当前实际运行的 **profile 名称**」。Desktop 版通常是 `desktop`，`dsh web` 是 `web`。插件必须装进**正在运行的那个 profile**，否则面板不出现、网关不工作。查看方法见 §3.2。

---

## 3. 快速复现（TL;DR 五步）

熟练后可直接照这个顺序，细节见 §4。

1. 电脑装 **Tailscale**，登录；手机装 Tailscale，**登录同一账号**。
2. 给 DSH 装插件 `dsh-plugin-mobile-gateway`（装进**正在用的** profile）。
3. 让网关进入「常驻」模式，连接方式设为 **Tailscale**，填**电脑的** 100.x 地址。
4. 在 DSH 网页侧边栏「**whaleness 移动设备**」里生成配对二维码，手机 App 扫码。
5. 手机切 4G 发一条消息验证。

---

## 4. 分步详解

### 4.1 电脑端：安装 Tailscale

**方式 A（推荐，直链 MSI，国内相对快）**

```powershell
# 下载到临时目录
$msi = "$env:TEMP\tailscale-setup.msi"
curl.exe -L --retry 3 -o $msi "https://pkgs.tailscale.com/stable/tailscale-setup-1.106.4-amd64.msi"

# 提权安装（必须 RunAs，否则 1603 失败）
$p = Start-Process msiexec.exe -ArgumentList "/i `"$msi`" /quiet /norestart" -Verb RunAs -Wait -PassThru
$p.ExitCode          # 0 = 成功
Test-Path 'C:\Program Files\Tailscale\tailscale.exe'
```

**方式 B**：`winget install --id Tailscale.Tailscale -e`（走 GitHub 下载，国内可能极慢/超时，不推荐）。

**登录（必须做，否则没有 100.x 地址）**：

```powershell
& 'C:\Program Files\Tailscale\tailscale.exe' status
# 若显示 "Logged out. Log in at: https://login.tailscale.com/a/xxxx"，
# 在浏览器打开该链接，用【手机同一个账号】登录
```

**验证**：

```powershell
& 'C:\Program Files\Tailscale\tailscale.exe' status
# 期望看到两行：一行 Windows（本机），一行 android（手机），账号相同
& 'C:\Program Files\Tailscale\tailscale.exe' ip -4
# 输出本机 100.x.x.x —— 这个就是 <电脑Tailscale地址>
```

> 服务 `Tailscale` 应为 `Running / Automatic`（安装后默认）。

---

### 4.2 安装移动网关插件

**先确认 profile**：

```powershell
$env:DSH_PROFILE        # desktop 或 web
$env:DSH_PROFILE_DIR    # 对应 profile 目录
```

**安装**（把 `desktop` 换成你的实际 profile）：

```powershell
dsh plugin --profile desktop add dsh-plugin-mobile-gateway@latest
```

**成功判据**：
1. 终端出现 `+ dsh-plugin-mobile-gateway 0.13.0` 或更高。
2. `%USERPROFILE%\.dsh\profiles\<profile>\package.json` 的 `dsh.profile.bundles` 里出现 `dsh-plugin-mobile-gateway`。

> **必须完整重启 DSH**（完全退出再打开），插件才会加载。
> 重启后，DSH 网页侧边栏**最底部、设置按钮旁边**会出现「**whaleness 移动设备**」入口（图标可能收在窄侧栏里，展开侧边栏更容易看到）。

---

### 4.3 配置网关（两种方式）

#### 方式 A：在网页面板里点（推荐，人来做）

路径：DSH 网页 → 左侧底部「**whaleness 移动设备**」：

1. **网关运行模式** → 选「**常驻开启**」（Persistent）
2. **连接方案** → 选「**Tailscale 私有网络**」
3. **配对入口地址** → 填电脑的 `ws://<电脑Tailscale地址>:3081/ws/mobile`
4. 若提示检测不到网卡，手动粘贴上面的地址保存

#### 方式 B：直接写状态文件（AI/无界面时用，改完**必须重启 DSH**）

文件：`%USERPROFILE%\.dsh\mobile-gateway-devices.json.gateway.json`

最小可用内容（**保留原有 `gatewayId`，不要改**）：

```json
{
  "version": 1,
  "gatewayId": "<原有UUID，勿改>",
  "mode": "persistent",
  "pairingRoute": "tailscale",
  "webrtc": {
    "enabled": false,
    "mode": "ws-only",
    "stunServers": ["stun:stun.cloudflare.com:3478"],
    "negotiationTimeoutMs": 12000,
    "rtcConnectTimeoutMs": 8000,
    "bindTimeoutMs": 5000,
    "maxFrameBytes": 16384,
    "maxLogicalMessageBytes": 16777216,
    "maxPendingNegotiations": 8,
    "maxActiveGroups": 16
  },
  "p2pUrl": "",
  "tailscaleUrl": "ws://<电脑Tailscale地址>:3081/ws/mobile"
}
```

**字段语义**：

| 字段 | 取值 | 说明 |
|---|---|---|
| `mode` | `disabled` / `temporary` / `persistent` | `temporary` 若 5 分钟无设备连入会自动关闭；**推荐 `persistent`** |
| `pairingRoute` | `p2p` / `auto-lan` / `auto` / `lan` / `cloudflare` / `custom` / `tailscale` | 本方案用 `tailscale` |
| `tailscaleUrl` | `ws://<电脑IP>:3081/ws/mobile` | **必须指向电脑**，不是手机 |
| `webrtc.enabled` | `false` | 本方案不需要 P2P，关掉更稳 |

> **优先级**：**已保存的 UI 选择（本文件的 `mode`）> 配置文件里的 `gatewayMode` > 旧字段 `gatewayEnabled`**。
> 所以面板里点过之后，配置文件里的 `gatewayMode` 会被覆盖，改那里没用。

---

### 4.4 电脑端：生成配对二维码

在「whaleness 移动设备」面板里：

1. 确认 **网关模式 = 常驻**、**连接方案 = Tailscale**
2. 确认 **设备认证** 保持开启（默认开）
3. 填一个设备名 → 点「**生成配对二维码**」
4. 二维码有效期默认 **5 分钟**，过期重新生成

---

### 4.5 手机端：配对

1. 手机装 **Tailscale** 并**登录同一账号**（这一步容易漏，漏了连不上）
2. 手机装 **Whaleness**
3. App 里 →「**配对此设备**」→ 扫描电脑上的二维码
4. 成功后 App 首页显示「已连接」，WebUI 面板里该设备显示 **Online**

---

### 4.6 验证

**① 电脑侧连通性**

```powershell
# 看 tailnet 成员
& 'C:\Program Files\Tailscale\tailscale.exe' status
# 期望：手机那行 active（可能带 relay "xxx"）

# 测延迟
& 'C:\Program Files\Tailscale\tailscale.exe' ping --c 10 <手机Tailscale地址>
```

**② 网关日志**（最有用的排障依据）

```powershell
Get-Content "$env:TEMP\mobile-gateway.log" -Tail 30
```

**健康时能看到**：

```
LAN listener ready: 0.0.0.0:3081/ws/mobile (...); authentication forced
client connected (id=N, total=2) device=<手机设备名>
mobile message accepted: session=... text="..."
```

**③ 手机侧**：切到 **4G/5G（关掉 WiFi）**，发一条消息，电脑应能收到。

---

## 5. 关键文件与端口速查

| 项目 | 位置 / 值 |
|---|---|
| 网关运行状态 | `%USERPROFILE%\.dsh\mobile-gateway-devices.json.gateway.json` |
| 已配对设备注册表 | `%USERPROFILE%\.dsh\mobile-gateway-devices.json`（只存 token 哈希） |
| 网关日志 | `%TEMP%\mobile-gateway.log` |
| 插件安装目录 | `%USERPROFILE%\.dsh\profiles\<profile>\node_modules\dsh-plugin-mobile-gateway` |
| 局域网监听 | `0.0.0.0:3081`，路径 `/ws/mobile`，**强制认证** |
| DSH WebUI | `127.0.0.1:<随机端口>`（每次启动可能变，以启动日志/标题为准） |
| Tailscale IP | `100.x.x.x`（`tailscale ip -4`） |

> `3081` 只监听 `/ws/mobile`，**不暴露 WebUI 和 /mgw 管理接口**；且始终要求设备凭证。不要把它直接映射到公网。

---

## 6. 避坑清单（真实踩过，必读）

### 坑 1：装错 profile → 面板不出现
Desktop 应用实际跑的是 `desktop` 这个 profile，`--profile web` 装进去等于装到另一套配置里，当前应用**不会加载**。
**判定**：`$env:DSH_PROFILE`；**规矩**：装进这个值对应的 profile。

### 坑 2：安装报 `EPERM ... package.json.lock`
插件安装要写 `%USERPROFILE%\.dsh\`，位于工作区之外，会被文件沙箱拦截。
**处置**：以**更宽权限**重跑同一条命令（人工批准），或让用户在终端自行执行。

### 坑 3：装完别急——必须**完整重启** DSH
插件在启动时读取状态并挂载面板。不重启：没有「whaleness 移动设备」入口，或网关不生效。

### 坑 4：改状态文件对**运行中的进程不生效**
插件把配置读进内存。改 `*.gateway.json` 后：
- 要么**重启 DSH**；
- 要么在面板里**把对应开关关一下再开**（触发重新加载）。
（管理接口 `/mgw/*` 需要网页登录态，命令行直接调会 401。）

### 坑 5：手机 App「显示已连接但看不到最新回复」
多为 App 的会话刷新/缓存问题，不是连接断了。
**处置**：会话内**下拉刷新**，或**退出会话重进**，或**把 App 从后台彻底划掉重开**。

### 坑 6：Tailscale 延迟高（300ms~2s，偶发超时）
原因：国内没有 DERP 节点，流量绕**美国（sfo/lax）**中继；4G 严格 NAT 下打不洞，只能中继。
**这不是配置错误**。缓解：保持 App 前台、把 App/Tailscale 加入电池优化白名单。
**根治**：国内服务器中转（自建 DERP / frp / 命名隧道），需花钱。

### 坑 7：面板里看不到某个选项
- 名称是「**whaleness 移动设备**」，不是 "Mobile Devices"；在**侧边栏最底部**。
- 侧边栏收窄时只剩图标，展开才能看到文字。

### 坑 8：浏览器打开 WebUI 停在「输入登录令牌」
`http://127.0.0.1:<端口>` 需要登录态。去**已登录的桌面应用** → 设置 → 远程连接，复制带 `?token=` 的链接粘进去；或用「申请配对」。
（日常用桌面应用即可，不必开浏览器。）

### 坑 9：网关状态文件被写入 UTF-8 BOM → **整个网关加载失败、功能全废**
**现象**：重启 DSH 后，网关面板入口消失、3081 无监听、手机连不上，日志停在旧日期；插件状态显示 `fiberPhase=failed`。
**根因**：`mobile-gateway-devices.json.gateway.json` 开头被写入了 **UTF-8 BOM（`EF BB BF`）**，插件的 JSON 解析器不认这个前导字符，启动时直接报 `Unexpected token '' ... is not valid JSON`，网关整体不挂载。
**触发**：写状态文件的工具/脚本用了**带 BOM 的 UTF-8 编码**保存（如某些 Windows 工具、`Set-Content -Encoding UTF8`）。
**修复**（去掉 BOM，用无 BOM 编码重写，**改完必须重启 DSH**）：

```powershell
$f = "$env:USERPROFILE\.dsh\mobile-gateway-devices.json.gateway.json"
$b = [System.IO.File]::ReadAllBytes($f)
# 去掉 BOM（若存在）
if ($b.Length -ge 3 -and $b[0] -eq 0xEF -and $b[1] -eq 0xBB -and $b[2] -eq 0xBF) {
  $b = $b[3..($b.Length - 1)]
}
[System.IO.File]::WriteAllBytes($f, $b)   # 无 BOM 写出
# 校验可解析
[System.Text.Encoding]::UTF8.GetString($b) | ConvertFrom-Json | Out-Null
```

**预防**：**任何写 `*.gateway.json` 的操作，一律用无 BOM 编码**（PowerShell 用 `[System.IO.File]::WriteAllBytes` 或 `UTF8Encoding($false)`；**不要**用 `Set-Content -Encoding UTF8`，它在 Windows 上默认带 BOM）。

---

## 7. 排障对照表

| 现象 | 最可能原因 | 处置 |
|---|---|---|
| 面板没有「whaleness 移动设备」 | 装错 profile / 未完整重启 | 重装到正确 profile 并重启 |
| 手机扫码后一直「正在连接」 | 监听未就绪；刚切网 | 看 `mobile-gateway.log`；等 10s 或重开 App |
| 手机报 401/503 | 需重新配对 / 网关未开 | 重新生成二维码；面板确认网关=常驻 |
| 手机完全连不上且 `tailscale status` 里手机 offline | 手机 Tailscale 未登录/被后台杀 | 手机打开 Tailscale，加白名单 |
| 状态文件改了没反应 | 进程未重载 | 重启 DSH 或面板开关一次 |
| 重启后网关面板消失、3081 无监听、插件 `fiberPhase=failed` | 状态文件带 UTF-8 BOM，JSON 解析失败 | 按**坑 9** 去掉 BOM 后重启 DSH |
| 日志出现 `wait completed: device connected` 但随后断 | 网络抖动 | 观察是否自愈；4G 下偶发正常 |
| 电脑 `tailscale ping` 超时但 App 能用 | ping 走 ICMP 可能被拦，不代表 WebSocket 不通 | 以日志 `client connected` 为准 |

---

## 8. 已知限制

1. **速度**：Tailscale 免费中继在国内普遍慢且抖动，不适合传大文件。
2. **手机在线依赖**：手机 Tailscale 必须运行，Android 后台可能被系统限制 → 偶发断连（会自动重连）。
3. **电脑必须开机且 DSH 运行**；睡眠/退出即断。
4. **WebUI 端口每次启动可能变**，但手机连的是 3081，不受影响。
5. 本方案**不含**推送通知/后台唤醒；纯靠 App 前台连接。

---

## 9. 清理与卸载

**改配置（回退连接方式，写文件注意用无 BOM 编码，改完重启 DSH）**：

```powershell
$noBom = [System.Text.UTF8Encoding]::new($false)
$gw = "$env:USERPROFILE\.dsh\mobile-gateway-devices.json.gateway.json"
$g = Get-Content $gw -Raw | ConvertFrom-Json
$g.pairingRoute = 'tailscale'
$g | ConvertTo-Json -Depth 10 | ForEach-Object {
  [System.IO.File]::WriteAllBytes($gw, $noBom.GetBytes($_))
}
```

**卸载插件**：

```powershell
dsh plugin --profile desktop remove dsh-plugin-mobile-gateway
```

**卸载 Tailscale**：设置 → 应用 → Tailscale → 卸载（或 `winget uninstall Tailscale.Tailscale`）。

---

## 10. 给接手 AI 的最小检查清单

按顺序跑一遍，任一项不通过就先修它：

```powershell
# 1. 环境
node --version              # >= 24.9
$env:DSH_PROFILE            # 记下它，后面所有命令都用这个值

# 2. 插件是否已装
(Get-Content "$env:DSH_PROFILE_DIR\package.json" -Raw | ConvertFrom-Json).dsh.profile.bundles

# 3. Tailscale 是否登录且有 IP
& 'C:\Program Files\Tailscale\tailscale.exe' status
& 'C:\Program Files\Tailscale\tailscale.exe' ip -4

# 4. 网关状态文件是否为 persistent + tailscale，且无 BOM
Get-Content "$env:USERPROFILE\.dsh\mobile-gateway-devices.json.gateway.json" -Raw

# 5. 监听是否起来
Select-String -LiteralPath "$env:TEMP\mobile-gateway.log" -Pattern 'LAN listener ready' | Select-Object -Last 1

# 6. 手机是否连上过
Get-Content "$env:TEMP\mobile-gateway.log" -Tail 20

# 7. 端到端
& 'C:\Program Files\Tailscale\tailscale.exe' ping --c 5 <手机Tailscale地址>
```

**判定标准**：日志出现 `client connected ... device=<手机设备名>` 且手机在 4G 下能发出消息并收到回复 = 复现成功。

---

*本文档记录的是**已验证成功的 Tailscale 方案**，可直接作为施工依据。*
