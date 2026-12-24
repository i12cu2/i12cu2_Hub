# Voicebox 语音合成工具 — 使用与数据结构归档

> 归档日期：2026-12-17
> 归档原因：这是本机实际用来做**音色克隆**的第三方软件，产出过可用的音色；
> 后续 GPT-SoVITS / Qwen3-TTS 的很多素材（参考音频、音色 prompt）都来自它。
> 如果换机或重装，本文档能还原"当时是怎么做出那个音色的"。

---

## 0. 它是什么

**Voicebox** 是一个 Windows 桌面 TTS 应用（`sh.voicebox.app`），带图形界面，支持：

- 多种 TTS 引擎（Kokoro / Qwen3-TTS / Chatterbox / Piper / ZipVoice）
- **零样本音色克隆**：给一段参考音频，就能用自己的文字合成同音色语音
- 本地离线运行（模型下载后可断网）
- 可导出生成的音频（`.voicebox` 包格式）

**关键价值**：它的"克隆"比我们手搓的流程简单，音质达标——**本机的「胆子肥嘟嘟的」音色就是在它里面做的**。

---

## 1. 安装位置与结构

### 1.1 程序文件

```
C:\Program Files\Voicebox\
├── voicebox.exe            24.4 MB   ← 主程序（GUI）
├── voicebox-server.exe    489.8 MB   ← 后端服务（含推理引擎）
├── voicebox-mcp.exe        20.5 MB   ← MCP 接口（可被 AI 调用）
└── Uninstall Voicebox.lnk
```

> `voicebox-server.exe` 有 490 MB，因为它把 Python 运行时和依赖都打包进去了。

### 1.2 用户数据（重要）

```
C:\Users\<用户>\AppData\Roaming\sh.voicebox.app\     约 5 GB
├── backends\          5.1 GB   ← 推理引擎（Python 运行时 + torch + CUDA 库）
│   └── cuda\_internal\
│       ├── python312.dll
│       ├── torch\               4 GB（CUDA 版）
│       ├── kokoro\              推理代码
│       ├── qwen_tts\            Qwen3-TTS 推理包
│       ├── transformers\
│       └── misaki\ pypinyin\ jieba\ ...
├── profiles\          1 MB    ← 克隆音色的参考音频
├── cache\            190 KB   ← 预计算的音色 prompt（ICL 模式）
├── generations\       1 MB    ← 生成过的音频
├── captures\          0       ← 录音缓存（没用过）
└── voicebox.db       132 KB   ← SQLite 数据库（音色/生成记录）
```

### 1.3 模型缓存（HuggingFace 格式）

Voicebox 下载的模型都在标准 HF 缓存里：

```
C:\Users\<用户>\.cache\huggingface\hub\
├── models--hexgrad--Kokoro-82M                312 MB   （英文）
├── models--hexgrad--Kokoro-82M-v1.1-zh       ~365 MB   （中文，后来我们自己下的）
├── models--Qwen--Qwen3-TTS-12Hz-1.7B-Base    8.7 GB   （零样本克隆）
├── models--Qwen--Qwen3-TTS-12Hz-1.7B-CustomVoice 4.3 GB（自带音色）
├── models--ResembleAI--chatterbox            3.0 GB   （多语言克隆）
└── models--openai--whisper-base              281 MB   （语音识别，辅助用）
```

> **这些模型就是后来我们直接拿来用的**：`tts_server.py` 里的 Qwen 音色读的就是
> `models--Qwen--Qwen3-TTS-12Hz-1.7B-Base` 这份权重。所以 Voicebox 相当于
> 帮我们"代下载"了模型。

---

## 2. 数据库结构（`voicebox.db`）

SQLite 数据库，只读查询方式：

```python
import sqlite3
db = r'C:\Users\<用户>\AppData\Roaming\sh.voicebox.app\voicebox.db'
con = sqlite3.connect(f'file:{db}?mode=ro', uri=True)
```

### 2.1 主要表

| 表 | 行数（本机） | 作用 |
|---|---|---|
| `profiles` | 1 | 音色档案（克隆的说话人） |
| `profile_samples` | 1 | 每个音色的参考音频 + 参考文本 |
| `generations` | 4 | 生成过的音频记录 |
| `generation_versions` | 4 | 每条的版本（可加效果链） |
| `generation_settings` | 1 | 全局生成参数 |
| `effect_presets` | 4 | 音效预设 |
| `captures` | 0 | 录音（未用） |
| `stories` / `projects` | 0 | 故事/项目（未用） |

### 2.2 `profiles` 表

```sql
id             TEXT   -- UUID
name           TEXT   -- 音色名，例如「胆子肥嘟嘟的」
description    TEXT
language       TEXT   -- en / zh
avatar_path    TEXT
effects_chain  TEXT
voice_type     TEXT   -- 'cloned'（克隆）/ 'preset'（预设）
preset_engine  TEXT
preset_voice_id TEXT
design_prompt  TEXT
default_engine TEXT
created_at     TEXT
updated_at     TEXT
```

本机实测数据：

```
('373724b4-84a4-4bc2-a738-948fa58014b2', '胆子肥嘟嘟的', 'cloned', 'en', None)
```

> 注意：`language` 存的是 `en`，但实际生成的都是中文（`generations.language = 'zh'`）。
> 这个字段在 Voicebox 里似乎指"界面语言"或"默认参考语言"，不影响中文合成。

### 2.3 `profile_samples` 表（参考音频）

```sql
id              TEXT   -- 样本 UUID
profile_id      TEXT   -- 属于哪个音色
audio_path      TEXT   -- 相对路径，如 profiles\<uuid>\<uuid>.wav
reference_text  TEXT   -- 参考音频的逐句文本（换行分隔）
```

本机的参考文本（**这是克隆的关键**）：

```
找我
你的手机到底干什么吃的
为什么不理我
每天我给你发早安
你都不回一个最后等了半天给我发个表情敷衍我
肥嘟嘟
肥嘟嘟
你胆子真是肥嘟嘟
...
```

### 2.4 `generations` 表（生成记录）

```sql
id          TEXT
profile_id  TEXT
text        TEXT    -- 合成的文本
language    TEXT    -- zh
audio_path  TEXT    -- generations\<uuid>.wav
duration    REAL    -- 秒
seed        INTEGER
instruct    TEXT
engine      TEXT    -- 'qwen' / 'kokoro' / 'chatterbox' ...
model_size  TEXT    -- '1.7B'
status      TEXT    -- completed / failed
error       TEXT
is_favorited INTEGER
source      TEXT    -- manual
created_at  TEXT
```

本机 4 条记录全部是 `engine='qwen', model_size='1.7B'`，说明**只用过 Qwen3-TTS 引擎**。

---

## 3. 音色 prompt 缓存（`cache/*.prompt`）

这是 Voicebox 最有价值的中间产物。

### 3.1 是什么

`cache\` 下有 `.prompt` 文件（约 90 KB），内容是 **PyTorch 序列化的 `VoiceClonePromptItem` 列表**，里面包含：

```python
VoiceClonePromptItem(
    ref_code=tensor(344, 16),          # 参考音频的语义 token（ICL 的核心）
    ref_spk_embedding=tensor(2048,),   # 说话人向量
    x_vector_only_mode=False,          # 不用纯向量模式
    icl_mode=True,                     # 用 ICL 模式
    ref_text='找我\n你的手机到底...',   # 参考文本
)
```

### 3.2 为什么重要

我们后来在 `tts_server.py` 里直接 `torch.load()` 这个文件当 `voice_clone_prompt` 用，
**复现了 Voicebox 原本的音质**。

关键发现：**必须用 ICL 模式**（`icl_mode=True`，带 `ref_code` + `ref_text`）。
只用 `x_vector_only_mode=True`（仅说话人向量）会导致音色发闷、不像。

```python
# 正确用法（复现 Voicebox 音质）
prompt = torch.load(r'...\cache\73950e88c469de6d933d17aa1ff8ae79.prompt',
                    map_location='cpu', weights_only=False)
wavs, sr = model.generate_voice_clone(
    text='要合成的文字',
    language='Chinese',
    voice_clone_prompt=prompt,     # ← 直接用缓存
)
```

### 3.3 本机的两个 prompt

| 文件 | 大小 | 参考文本开头 | 状态 |
|---|---|---|---|
| `73950e88....prompt` | 92.7 KB | 找我 / 你的手机到底干什么吃的 | ✅ 对应现存音色「胆子肥嘟嘟的」 |
| `ee007a6e....prompt` | 97.4 KB | 我分享的视频你不看 / 你胆子肥嘟嘟 | ⚠️ 对应已删除的音色 |

---

## 4. 完整操作流程（复现"做一个音色"）

### 4.1 前提

- Voicebox 已安装（`C:\Program Files\Voicebox\`）
- 首次启动会下载引擎到 `AppData\Roaming\sh.voicebox.app\backends\`

### 4.2 做克隆音色

1. 打开 Voicebox
2. 进入 **Profiles / 音色** 页面
3. 点 **新建音色**（New Profile）
4. **上传参考音频**：一段 10-30 秒的干净人声（wav/mp3）
   - 越长越好，但**内容要多样**（同一句话重复多遍效果反而差）
   - 本机「胆子肥嘟嘟的」用了 27.5 秒，但内容是同一句重复，导致音色偏糊
5. **填参考文本**：音频里说的原话（逐行）
6. 选择引擎：**Qwen3-TTS 1.7B**（本机验证过，中文效果好）
7. 保存

### 4.3 生成语音

1. 选中音色
2. 输入要合成的文字
3. 点生成
4. 生成完可播放 / 导出

### 4.4 导出

Voicebox 支持导出 `.voicebox` 包（zip 格式）：

```
generation---------------.voicebox\
├── manifest.json      # 元数据（文本、时长、音色信息）
└── audio\
    └── <uuid>.wav     # 音频
```

本机的导出样本在：
```
C:\Users\<用户>\.cache\huggingface\hub\generation---------------.voicebox\
```

---

## 5. 与其他方案的对比（本机实测）

| 方案 | 训练需求 | 音色还原 | 速度（RTF） | 本机结论 |
|---|---|---|---|---|
| **Voicebox**（Qwen 引擎） | 无需训练，给参考音频即可 | **好** | 3.8（慢） | 音色基础来源 |
| GPT-SoVITS 微调 | 35-44 段素材，25 轮，约 1 小时 | 中 | 0.66 | 速度快，音色一般 |
| Kokoro 中文 | 无（预设音色） | 不能克隆 | **0.13** | 极快，只能选预设 |
| Qwen3-TTS 直连 | 无需训练 | **好** | 3.8 | 与 Voicebox 同源 |

**结论**：
- Voicebox 本质就是 **Qwen3-TTS 的图形界面封装**
- 我们后来做的事 = 绕过 GUI，直接调 Qwen3-TTS，并**复用它的 prompt 缓存**
- 所以 Voicebox 的价值：**帮我们下载模型 + 产出可复用的音色 prompt**

---

## 6. 换机迁移要点

如果要在新机器上还原 Voicebox 的音色：

### 6.1 最小迁移集（约 4 MB）

```
必带文件：
├── voicebox.db                                   132 KB   （音色记录）
├── profiles\<uuid>\<uuid>.wav                    1.3 MB   （参考音频）
└── cache\73950e88....prompt                      93 KB    （音色 prompt）

可选：
└── generations\*.wav                             1 MB     （历史生成样本）
```

**拿到这三样，配合 Qwen3-TTS 模型，就能完全复现音色**（不需要装 Voicebox）。

### 6.2 完整迁移（5 GB）

直接复制整个 `AppData\Roaming\sh.voicebox.app\`。
注意 `backends\` 里的引擎是**绑定 Python 3.12 + CUDA 版本**的，换机器可能不兼容，
建议新机器重装 Voicebox 让它自己下引擎。

### 6.3 模型缓存迁移

`C:\Users\<用户>\.cache\huggingface\hub\models--Qwen--Qwen3-TTS-12Hz-1.7B-Base\`
（4.3 GB 精简 / 8.7 GB 完整）—— 这是**音色能否复现的关键**。

---

## 7. 已知问题与经验

### 7.1 参考音频太长 + 内容重复 → 音色糊

「胆子肥嘟嘟的」参考音频 27.5 秒，但内容是同一句话重复 6 遍（"肥嘟嘟"×6）。
实测换成 6-10 秒的片段反而不如直接用它缓存的 prompt。

**经验**：
- 参考音频 **10-20 秒、内容多样** 最佳
- 同一句话重复录制 → 说话人向量被"平均"掉，音色发闷

### 7.2 `language: en` 但生成中文

`profiles.language` 存 `en` 不影响中文合成（`generations.language` 才是实际语言）。
别被这个字段误导。

### 7.3 引擎代码可单独提取

`backends\cuda\_internal\qwen_tts\` 是完整的 Qwen3-TTS 推理包，
**复制出来就能脱离 Voicebox 独立使用**（我们就是这么做的）。

但要注意：
- 不能把整个 `_internal` 加进 `sys.path`（自带 `python312.dll` 会与 Python 3.11 冲突）
- 只复制 `qwen_tts` 包本身

### 7.4 `sox` 模块缺失

`qwen_tts` 的 25Hz tokenizer 依赖 `sox`，但 Voicebox 环境里也没装。
解决：把 `import sox` 改成可选导入（12Hz 模型用不到）。

### 7.5 模型目录可能不存在

如果 Voicebox 只用了 Kokoro 没用 Qwen，`models--Qwen--*` 目录会是空的。
本机是完整下载过的，所以可以直接给 `tts_server.py` 用。

---

## 8. 相关文件索引

| 路径 | 说明 |
|---|---|
| `C:\Program Files\Voicebox\` | 程序（含 server 490MB） |
| `%APPDATA%\sh.voicebox.app\voicebox.db` | 音色与生成记录（SQLite） |
| `%APPDATA%\sh.voicebox.app\profiles\` | 参考音频 |
| `%APPDATA%\sh.voicebox.app\cache\*.prompt` | **音色 prompt（最有价值）** |
| `%APPDATA%\sh.voicebox.app\generations\` | 生成过的音频 |
| `%APPDATA%\sh.voicebox.app\backends\cuda\_internal\` | 推理引擎（可提取 qwen_tts） |
| `%USERPROFILE%\.cache\huggingface\hub\models--Qwen--*` | Qwen3-TTS 权重 |
| `%USERPROFILE%\.cache\huggingface\hub\generation---------------.voicebox\` | 导出样例 |

---

## 9. 一句话总结

**Voicebox = Qwen3-TTS 的带界面的封装。它的核心价值是两个副产品：
① 帮下载了 Qwen3-TTS 模型；② 缓存了可复用的音色 prompt。
拿到这两样，不装 Voicebox 也能复现音色。**
