# DSH 自动朗读插件

给 [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness)（DSH）用的**自动朗读**插件：助手回复一完成就自动念出来，不用点任何按钮。

<sub>个人项目，按需自取。不保证兼容未来 DSH 版本。</sub>

---

## 它解决什么问题

DSH 自带一个喇叭按钮，但有两个实际痛点：

1. **每次都要手动点**。长对话里回复一条接一条，手跟不上。
2. **程序化点击不出声**。自动点击不携带用户激活（user activation），浏览器把新建的 `AudioContext` 留在 suspended 状态，动画走了但没声音。

这个插件自己驱动整条链路：直接调 DSH 的 `readAloud` Remote，拿到 PCM 后自己用 WebAudio 播放，并在播第一帧前显式 `resume()`。

---

## 功能

| 功能 | 说明 |
|---|---|
| **自动朗读** | 新回复定稿后自动开始朗读，无需点击 |
| **单控件** | 一个按钮同时管「开关」和「停止」，不增加第二行 |
| **悬停音色面板** | 鼠标移到按钮上浮出音色列表，点选即生效 |
| **朗读高亮** | 正在朗读的回复外有一圈蓝框，不压文字、不加底色 |
| **进度显示** | 按钮上显示 `朗读中 2/5` |
| **可接外部 TTS** | 默认用 DSH 内置 MeloTTS；也可指向本地 GPT-SoVITS / Qwen3-TTS 服务 |

---

## 两种音色来源

### A. 内置 MeloTTS（零配置）

DSH 自带 `sherpa-onnx` 和 MeloTTS 中文模型，装完就能用，不需要任何外部服务。

- 优点：零依赖、开箱可用
- 缺点：只有 `zh-female` 一个音色，不能克隆

### B. 外部 HTTP TTS 服务（可克隆音色）

自己跑一个 TTS 服务（GPT-SoVITS / Qwen3-TTS / 任何说 HTTP 的），插件通过 `POST /synthesize` 调它。

- 优点：可克隆任意音色、可换模型
- 缺点：要自己起服务（本插件支持自动拉起）

服务契约见 [docs/DETAIL.md](docs/DETAIL.md#外部-tts-服务契约)。

---

## 安装

### 1. 放进 profile

```bash
# 假设你的 profile 在 ~/.dsh/profiles/desktop
cp -r dsh-read-aloud ~/.dsh/profiles/desktop/node_modules/@local/dsh-read-aloud
```

Windows：

```powershell
Copy-Item -Recurse .\dsh-read-aloud "$env:USERPROFILE\.dsh\profiles\desktop\node_modules\@local\dsh-read-aloud"
```

### 2. 让 profile 认识它

编辑 `<DSH_HOME>/profiles/<profile>/package.json`，把插件加进 `dsh.profile.bundles` 和 `dependencies`：

```json
{
  "dsh": {
    "profile": {
      "bundles": [
        "@deepseek-ai/dsh-base",
        "@deepseek-ai/dsh-web-app",
        "@deepseek-ai/dsh-desktop-host",
        "@local/dsh-read-aloud"
      ]
    }
  },
  "dependencies": {
    "@local/dsh-read-aloud": "link:./node_modules/@local/dsh-read-aloud"
  }
}
```

> `link:` 后面可以写相对路径或绝对路径（`link:C:/Users/你/.dsh/...`）。
> 版本对不上时用绝对路径更稳。

### 3. 合并 patch 配置

把本仓库的 `cordis.patch.yml` 里的条目**合并**进 `<DSH_HOME>/profiles/<profile>/cordis.patch.yml`。

**不要直接覆盖**那个文件——它通常还存着你自己的设置。

### 4. 重启 DSH 并刷新页面

- 完全退出 DSH（托盘退出），重新打开
- 在页面里按 `Ctrl+R` 刷新

客户端代码（`client.js`）改完必须刷新页面；Host 代码（`index.js`）改完重载插件即可。

---

## 配置

`cordis.patch.yml` 里这个插件的条目：

```yaml
- id: local-read-aloud
  name: "@local/dsh-read-aloud"
  config:
    # 关：用内置 MeloTTS（零依赖）
    # 开：用外部 HTTP TTS 服务
    gptSovits: false
    gptSovitsUrl: http://127.0.0.1:9880

    # 可选：让插件自己拉起服务（省得每次手动开终端）
    gptSovitsPython: ""
    gptSovitsServerScript: ""

    # 默认音色 + 面板里列出的音色
    gptSovitsVoice: zh-female
    gptSovitsVoices:
      - zh-female
  disabled: false
```

| 字段 | 作用 |
|---|---|
| `gptSovits` | `true` 时注册外部服务 provider |
| `gptSovitsUrl` | 服务地址，需要能应答 `GET /health` 和 `POST /synthesize` |
| `gptSovitsPython` | 可选。Python 可执行文件路径，用于自动拉起服务 |
| `gptSovitsServerScript` | 可选。TTS 服务脚本路径（如 `tts_server.py`） |
| `gptSovitsVoice` | 默认音色 |
| `gptSovitsVoices` | 面板里列出的音色（顺序即显示顺序） |

### 自动拉起服务

填了 `gptSovitsPython` + `gptSovitsServerScript` 后，DSH 启动时插件会：

1. 先探 `GET /health`（服务已在跑就什么都不做）
2. 没跑就用那个 Python 拉起脚本
3. 模型加载约 20 秒，期间每 2 秒轮询一次直到就绪
4. **只 spawn 一次**，不会因插件重载而重复启动

> ⚠️ **不要用 PowerShell 的 `Start-Process` 去启动服务**。
> 它在隐藏/非交互会话里会立即退出且退出码为 0，Python 根本没起来，非常难查。
> 直接让 Node `spawn(python, [script])` 即可。

---

## 验收清单

装完逐条检查：

1. 输入框下方出现一个朗读按钮，默认显示「自动朗读：开」
2. 收到一条回复 → **自动开始朗读**，无需任何点击
3. 朗读时按钮变成 `⏹ 朗读中 1/N`（**只出现一个 ⏹**）
4. 正在朗读的回复外有一圈蓝色边框，不压文字
5. 朗读中点按钮 → 立刻静音，回到「自动朗读：开」
6. 关掉开关 → 后续回复不朗读
7. 鼠标悬停按钮 → 上方浮出音色面板；移开 220ms 后消失
8. 面板出现/消失时，**输入框位置不位移**
9. 点面板里另一个音色 → 立即生效，下一次朗读用新音色

---

## 已知限制

- **只有 MeloTTS 一个音色时面板只有一项**——这是 provider 上报的 `info.voices` 决定的，不是 bug
- **首句有 1-3 秒等待**：要等该段合成完成才能播
- **不要自己实现 Markdown 转语音**：切分完全交给 `dsh-read-aloud`，否则高亮和语音会对不上
- **自行播放与官方喇叭按钮互相独立**：两个同时触发会叠音
- **浏览器可能拦自动播放**（桌面端极少见）：会提示 `audio output did not start`，先点一下页面即可

---

## 文件结构

```
dsh-read-aloud/
├── index.js                  Host 入口：注册 TTS provider
├── client.js                 页面端：自动触发 / 播放 / 音色面板
├── gpt-sovits-provider.js    外部 HTTP TTS 的 provider 实现
├── cordis.patch.yml          profile 补丁（合并用）
├── package.json
├── icon.svg
├── locale/                   zh.json / en.json
└── docs/
    └── DETAIL.md             实现细节与坑
```

---

## 更多

实现细节、踩过的坑、调试方法都在 [docs/DETAIL.md](docs/DETAIL.md)。

---

## License

MIT
