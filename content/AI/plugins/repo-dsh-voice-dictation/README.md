# DSH 全局热键语音听写插件

给 [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness)（DSH）用的**语音听写**插件。按住一个系统级热键说话，松开自动发送。**DSH 在后台、最小化、被其他窗口遮住时同样有效。**

<sub>个人项目，按需自取。不保证兼容未来 DSH 版本。</sub>

---

## 它解决什么问题

页面内的麦克风按钮只在 DSH 有焦点时能用。可实际场景是：你在别的窗口干活，突然想跟助手说句话——这时得先切回 DSH，找到输入框，点麦克风，才能说。

这个插件把触发搬到**系统层**：按住热键就录，松开就发，全程不用切窗口。同时保留输入框里的麦克风按钮，两种方式共用同一套听写核心。

---

## 功能

| 功能 | 说明 |
|---|---|
| **全局热键** | 按住说话，松开自动发送；DSH 失焦也有效 |
| **实时浮窗** | 屏幕角落置顶浮窗，边说边出字，多行滚动保留历史 |
| **输入框麦克风** | 保留点击式听写，文字只进草稿不发送 |
| **Esc 取消** | 按住期间按 Esc → 取消，**输入框恢复成按下前的内容** |
| **误触保护** | 按住不足 0.4 秒视为误触，不录音不发送 |
| **任意键改绑** | 界面上点一下再按任意键（支持组合键）即改绑，立即生效 |
| **热键记忆** | 改绑后跨 DSH 重启保留 |
| **完全离线** | 识别走 DSH 自带的 SenseVoice |

---

## 前置条件

**必须启用 DSH 自带的语音识别 bundle**，它提供 `remote.speech` 识别服务：

```
@deepseek-ai/dsh-experimental-voice-input-bundle
```

SenseVoice 模型由它自动下载到：

```
<DSH_HOME>/speech-to-text/sensevoice/models/sensevoice-onnx/model.int8.onnx   (~228 MB)
<DSH_HOME>/speech-to-text/sensevoice/models/silero/silero_vad.onnx
```

文件必须与内置 `runtime/assets.json` 的 SHA-256 一致，否则 provider 拒绝服务。

---

## 安装

### 1. 放进 profile

Windows：

```powershell
Copy-Item -Recurse .\dsh-voice-dictation "$env:USERPROFILE\.dsh\profiles\desktop\node_modules\@local\dsh-voice-dictation"
```

### 2. 让 profile 认识它

编辑 `<DSH_HOME>/profiles/<profile>/package.json`：

```json
{
  "dsh": {
    "profile": {
      "bundles": [
        "@deepseek-ai/dsh-base",
        "@deepseek-ai/dsh-web-app",
        "@deepseek-ai/dsh-desktop-host",
        "@deepseek-ai/dsh-experimental-voice-input-bundle",
        "@local/dsh-voice-dictation"
      ]
    }
  },
  "dependencies": {
    "@local/dsh-voice-dictation": "link:./node_modules/@local/dsh-voice-dictation"
  }
}
```

### 3. 合并 patch 配置

把本仓库的 `cordis.patch.yml` **合并**进 profile 的 `cordis.patch.yml`（不要覆盖）。

### 4. 重启 DSH 并刷新页面

完全退出 DSH，重新打开，然后页面按 `Ctrl+R`。

---

## 配置

```yaml
- id: local-voice-dictation
  name: "@local/dsh-voice-dictation"
  config:
    # right-ctrl | right-alt | f9 | f10 | shift+space
    # 这只是初始值：用户在界面上改的会存到 hotkey.json，下次启动优先用它
    hotkey: right-ctrl
    # bottom-right | bottom-left | top-right | top-left
    overlayPosition: bottom-right
    overlayMargin: 24
  disabled: false
```

---

## 使用

### 热键听写

1. **按住热键**（默认右 Ctrl）→ 开始录音，角落出现浮窗
2. 说话 → 每 1.2 秒刷新当前句；停顿 0.9 秒后该句定稿并保留
3. **松开** → 停止录音，等最终识别，追加到输入框并**自动发送**

**中途想取消**：按住时按 `Esc` → 浮窗显示「已取消」，输入框恢复成按下热键前的内容，松手不发送。

### 麦克风听写

点输入框左侧麦克风图标 → 说话 → **再点一次**停止。
文字只进草稿，**不会自动发送**（自己确认后再发）。

### 改热键

输入框下方有「⌨ 热键：right-ctrl」按钮：

1. 点一下 → 变成「请按键…」
2. 按下你想用的键。支持组合键（如 `Shift+Space`、`Ctrl+Alt+K`）
3. 立即生效，**不用重启任何进程**；重启 DSH 后仍然是新键

**可用键**：右 Ctrl、右 Alt、F1–F12、ScrollLock、Pause、Insert、Home/End/PageUp/PageDown、字母数字、方向键、空格、Tab、Enter、菜单键、Win 键……

> **不建议绑左 Ctrl / 左 Alt / 左 Shift**——会干扰所有常用快捷键。
> **Copilot 键**在部分笔记本上会显示成 `copilot`（系统层面是 Win+Shift+F23，正常）。

---

## 验收清单

1. 插件启用后，任务管理器里**只有一个** `hotkey-listener.ps1` 和**一个** `hotkey-overlay.ps1`
2. `POST /dsh-hotkey/overlay` 返回 204
3. 按住热键 → 浮窗出现，显示「正在录音…」
4. 说话 → 文字实时刷新
5. 松开 → 文字进输入框并自动发送
6. 切到别的窗口（DSH 失焦）→ 热键仍然有效
7. 连续说 4 句 → 前 3 句留在浮窗上方，第 4 句在底部刷新
8. 按住说话途中按 Esc → 浮窗显示「已取消」，输入框恢复原样，松手不发送
9. 快速点一下热键（<0.4 秒）→ 不发送
10. 点热键按钮改成 F9 → 立即生效，`GET /dsh-hotkey/hotkey` 返回新值
11. 改绑后按原热键 → 不应再触发
12. 重启 DSH → 热键仍是上次选的那个
13. 禁用插件 → 两个进程都消失

---

## 排查

| 现象 | 原因 | 处理 |
|---|---|---|
| 按热键毫无反应 | 监听进程没起来 | 查 `powershell.exe` 命令行是否含 `hotkey-listener` |
| 监听在跑但页面没反应 | `webServer` 未就绪导致路由没注册 | `POST /dsh-hotkey/overlay` 应返回 204；404 说明没注册 |
| 重启 DSH 后彻底失灵 | 同上 | 先禁用再启用插件 |
| 浮窗不出现 | `windowsHide: true` 把 WinForms 窗口也隐藏了 | 改为 `windowsHide: false` + `-WindowStyle Hidden` |
| 浮窗是问号 | 状态文件无 BOM 或脚本用 ANSI 读 | Host 写文件加 `\uFEFF`；脚本显式 UTF-8 读 |
| 一次按键触发两次 | 有重复监听进程 | 互斥锁 + spawn 前按命令行清理 |
| 重启后热键变回默认 | 启动时被配置覆盖 / 文件被删 | 启动读 `hotkey.json`；卸载时不删它 |
| 设定热键后浮窗报错 | 设定那一下同时触发了录音 | 宽限期（800ms）丢弃事件 |
| 按 Shift 显示 `shift+shift` | 用 `event.code` 判修饰键（部分键盘为空） | 改用 `key` + `location` |
| Alt+Tab 里能看到浮窗 | 只设了 `ShowInTaskbar=false` | 加 `WS_EX_TOOLWINDOW` 扩展样式 |

---

## 已知限制

- **仅 Windows**：`GetAsyncKeyState` 与 WinForms 都是 Windows API
- **DSH 完全退出后热键无效**：监听进程随插件启停
- **多会话时写入「最后激活的那个会话」**
- **每次触发会重置浮窗历史**（新一次听写从空记录开始）
- **浮窗不可拖动、不可调大小**：位置靠配置改
- **不是逐字流式**：约每 1.2 秒刷新，略有滞后；真正的逐字流式需要 sherpa-onnx 的流式模型，SenseVoice 离线识别器做不到
- **改 `client.js` 需刷新页面**；改 Host 侧重载插件即可

---

## 文件结构

```
dsh-voice-dictation/
├── index.js                Host 入口：挂载热键桥
├── client.js               页面端：听写核心 / 热键联动 / 浮窗 / 麦克风按钮
├── hotkey.js               进程管理与 HTTP 桥接（3 个路由）
├── hotkey-listener.ps1     按键监听（每 20ms 轮询 GetAsyncKeyState）
├── hotkey-overlay.ps1      置顶浮窗（WinForms）
├── cordis.patch.yml        profile 补丁（合并用）
├── package.json
├── icon.svg
├── locale/                 zh.json / en.json
└── docs/
    └── DETAIL.md           实现细节与坑
```

### 三个路由

| 路由 | 方法 | 用途 |
|---|---|---|
| `/dsh-hotkey/events` | GET (SSE) | 推送 `down` / `up` / `cancel` |
| `/dsh-hotkey/overlay` | POST | 页面写浮窗内容 |
| `/dsh-hotkey/hotkey` | GET / POST | 读/写当前热键绑定 |

---

## 更多

架构说明、为什么必须用 PowerShell、组合键实现、调试方法都在 [docs/DETAIL.md](docs/DETAIL.md)。

---

## License

MIT
