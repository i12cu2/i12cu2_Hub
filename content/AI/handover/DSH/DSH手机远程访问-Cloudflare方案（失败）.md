# DSH 手机远程访问 · Cloudflare Quick Tunnel 方案（❌ 失败）

> **状态**：❌ **失败，已弃用，请勿在新环境照此施工。**
> **失败时间**：2026-12-15 ~ 2026-12-16。
> **失败原因**：申请 Cloudflare 免费临时隧道时，被**持续限流（HTTP 429）**，超过 24 小时未解除，始终无法成功注册隧道，方案不可用。
> **本文档用途**：**仅作为失败原因记录与参考**，说明该方案在本环境为何失败、踩了什么坑，避免他人重蹈覆辙。
> **验证基线**：DSH 0.3.0-rc.1（Desktop 版）、`dsh-plugin-mobile-gateway` 0.13.0、cloudflared 2026.9.3。

---

## 1. 这个方案原本想做什么

用 **Cloudflare 免费临时隧道（Quick Tunnel）**，给电脑的 DSH 网关提供一个**免账号、免域名**的公网地址，让手机在任意网络下连上来。理论上国内边缘节点延迟可能更低（实测 TCP 连接约 168ms）。

**架构设想**：

```
手机 App（Whaleness）
        │  WebSocket  wss://<随机名>.trycloudflare.com/ws/mobile
        ▼
  Cloudflare 边缘（免费隧道中转）
        │
        ▼
 电脑 DSH + 插件（cloudflared 建隧道 → 3082 → 网关）
```

> 本文档只讲**失败的 Cloudflare 方案**。本环境另有成功的方案，与本文档无关，请勿混用。

---

## 2. 尝试的步骤（最终未能走通）

1. 启用插件的 Cloudflare 配置：写状态文件 `%USERPROFILE%\.dsh\mobile-gateway-devices.json.cloudflare.json`，内容为 `{"version":1,"enabled":true,"mode":"quick","hostname":"","token":""}`。
2. 把网关配对路由改为 `cloudflare`，重启 DSH，让插件拉起 cloudflared。
3. cloudflared 启动后，向 `trycloudflare.com` 申请新的临时隧道。
4. **在这一步反复失败**，日志持续报：

```
quick tunnel provisioning failed with status 429: [10000] Tunnelstore request failed
```

始终拿不到 `wss://xxx.trycloudflare.com` 地址，手机无法配对。

---

## 3. 失败根因：429 限流

**现象**：`quick tunnel provisioning failed with status 429: [10000] Tunnelstore request failed`

**实测结果**：从第一次触发限流起，**超过 24 小时**反复单次探测，Cloudflare 始终返回 429，**限流未解除**，方案始终无法启用。

**成因**：
1. 插件对隧道程序有「崩溃即约 10 秒后重启」的自动重试机制；
2. **每次重启都等于向 Cloudflare 申请一个新隧道**；
3. 当 cloudflared 因文件被占用等原因反复崩溃，短时间内会累积几十次申请 → 触发 Cloudflare 反滥用限流；
4. 被限流后每次重试仍是 429，形成「越试越封」的死循环。

**本环境最终判定**：该免费方案在本网络/账号下**不可靠**，限流持续超过一天未解除，**判定失败，弃用**。

---

## 4. 教训（避免重蹈覆辙）

- **不要**短时间内反复重启 DSH / 反复开关隧道 / 反复手动跑 cloudflared 测试——**每一次申请都会累计进限流**；
- 一旦出现 429，**立即停手**：把 `enabled` 改回 `false`（或结束 cloudflared 进程）打断循环；
- 判断是否解除：单独跑一次 `cloudflared tunnel --url http://127.0.0.1:<port>`，只跑约 15 秒看输出，**不要连试多次**；
- **本环境实测限流持续 > 24 小时未解除**，说明该免费方案**不适合作为正式/长期方案**。

---

## 5. 配置与文件位置（供排查参考）

| 项目 | 位置 / 值 |
|---|---|
| Cloudflare 隧道状态 | `%USERPROFILE%\.dsh\mobile-gateway-devices.json.cloudflare.json` |
| cloudflared 缓存 | `%USERPROFILE%\.dsh\cloudflared-bin\<版本>-win32-x64.exe` |
| 网关日志 | `%TEMP%\mobile-gateway.log` |
| 网关配对路由 | 需在 `mobile-gateway-devices.json.gateway.json` 里把 `pairingRoute` 设为 `cloudflare` |

**Cloudflare 状态文件**（已弃用，仅记录）：

```json
{"version":1,"enabled":true,"mode":"quick","hostname":"","token":""}
```

---

## 6. cloudflared 下载技巧（GitHub 在国内常超时，仅参考）

虽然方案已失败，但若日后仍需排查，cloudflared 程序从 GitHub 下载在国内常超时，可走镜像：

```powershell
$dir = "$env:USERPROFILE\.dsh\cloudflared-bin"
New-Item -ItemType Directory -Path $dir -Force | Out-Null
$dest = "$dir\2026.9.3-win32-x64.exe"
# 直连 github 很慢时用镜像
curl.exe -L --retry 5 --connect-timeout 20 --max-time 1200 -o $dest `
  "https://cdn.gh-proxy.com/https://github.com/cloudflare/cloudflared/releases/download/2026.9.3/cloudflared-windows-amd64.exe"
# 校验（必须等于下面这个值，否则插件会拒绝使用）
(Get-FileHash $dest -Algorithm SHA256).Hash.ToLower()
# f096265ec2fcbe9bb6e2d64268db167ced3fcbb83d894bdb9e2fcdb26f2ea7e2
```

**注意**：
- 插件期望**无空格**的文件名 `<版本>-win32-x64.exe`；带空格/改名的文件会被判为无效并尝试删除。
- **下载期间不要**让插件同时去校验（会 `EBUSY: resource busy or locked`）。下载完再让插件启动。
- Quick Tunnel **每次 DSH 重启地址都会变**，需重新扫码；要固定地址需用「命名隧道（Named Tunnel）」，需自有域名（本环境未采用）。

---

## 7. 清理（本方案已弃用，建议清除残留）

```powershell
# 删除 Cloudflare 配置
Remove-Item -LiteralPath "$env:USERPROFILE\.dsh\mobile-gateway-devices.json.cloudflare.json" -Force -ErrorAction SilentlyContinue

# 若文件被进程占用，先结束 cloudflared 再删
Get-Process | Where-Object { $_.Name -like '*cloudflared*' -or $_.Name -like '*2026.9.3*' } | Stop-Process -Force
Remove-Item -LiteralPath "$env:USERPROFILE\.dsh\cloudflared-bin" -Recurse -Force -ErrorAction SilentlyContinue
```

> 清理后，记得把网关配对路由改回实际可用的方案，并**重启 DSH**。写状态文件时务必用**无 BOM 编码**，避免写坏文件。

---

## 8. 结论

- **Cloudflare Quick Tunnel 方案：❌ 失败，已弃用。**
- 失败原因是**申请被 429 限流，超过 24 小时未解除**，本环境无法启用。
- 本文档仅作失败记录，**不要据此在生产环境施工**。

---

*本文档记录的是**已失败并弃用的 Cloudflare 方案**，仅用于复盘与避坑。*
