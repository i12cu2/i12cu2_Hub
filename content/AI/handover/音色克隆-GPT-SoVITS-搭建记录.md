# GPT-SoVITS 音色克隆 — 搭建记录

归档日期：2026-12-16
状态：**✅ 已落地，当前使用**

> **脱敏说明**：本文中的音色名称均为示例代称，具体人物/作品名称已做替换。

---

## 一、选型背景

音色克隆试过两条技术路线：**GPT-SoVITS**（微调）和 **CosyVoice**（零样本）。
试听对比后采用 GPT-SoVITS。

| 项目 | GPT-SoVITS | CosyVoice |
|---|---|---|
| 原理 | 微调，把音色训进模型 | 零样本，每次靠参考音频 |
| 换音色成本 | 需重新训练（约 10-60 分钟） | 换一段参考音频即可 |
| 素材要求 | 需要 1 分钟以上的干净音频 | 十几秒也能试 |
| 对参考音频的依赖 | 训练后不依赖 | 每次推理都依赖 |
| 音质 | **高** | 中 |
| 平台 | Windows 原生可用 | 需 Linux |

**取舍**：要质量选 GPT-SoVITS，要快速试音色选 CosyVoice。

> CosyVoice 方案详情见 `音色克隆-CosyVoice-搭建记录.md`

---

## 二、成果

| 音色 | 素材 | 轮数 | 最终 loss | 效果 |
|---|---|---|---|---|
| 音色 A | 35 段 / 5.6 分钟 | 25 | 1713 | 3/5 正确 |
| 音色 B | 11 段 / 70 秒 | 25 | 228 | 3/5 正确 |

---

## 三、目录结构

```
<工作目录>\voice-clone\
├── env\
│   ├── GPT-SoVITS        44.69 GB  代码 + 预训练模型
│   └── miniconda3         8.74 GB  Python 环境
├── models\               训练产物备份
├── samples\              原始素材 + 切片
└── output\               生成的音频
```

训练产物实际位置：`env\GPT-SoVITS\logs\<实验名>\s1\ckpt\`

---

## 四、环境搭建

### 磁盘要求

约 50 GB。

### 1. 获取代码

```powershell
git clone https://github.com/RVC-Boss/GPT-SoVITS.git
cd GPT-SoVITS
```

### 2. Python 环境

```powershell
conda create -y -n gptsovits python=3.11
conda activate gptsovits
```

### 3. PyTorch

**注意显卡架构**。RTX 50 系是 sm_120，必须用 cu128：

```powershell
pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu128
```

实测安装 torch 2.11.0+cu128。

### 4. 依赖

```powershell
pip install -r requirements.txt
```

| 问题 | 解决 |
|---|---|
| `torchaudio.load()` 报缺 torchcodec | 全部改用 `soundfile` |
| `openai-whisper` 编译失败 | `--no-build-isolation` |
| `pkg_resources` 缺失 | `pip install "setuptools<81"` |

---

## 五、训练流程

### 步骤 1：切分素材

1. ffmpeg 解码为 32kHz 单声道 WAV
2. 按 3-7 秒切片，**切点落在静音处**
3. 每段单独 ASR 转写
4. 过滤中文字符少于 5 个的片段

```javascript
spawnSync(FFMPEG, ['-y', '-i', src, '-ac', '1', '-ar', '32000', '-sample_fmt', 's16', wav32])
```

**切点必须落在静音处**，否则句子被切断，模型学到的尾音不完整。

### 步骤 2：修正标注

ASR 会听错专有名词。示例：某音色的名字被识别成一个音近的错词。

```javascript
const FIXES = [
  ['关注关注<错词>', '关注关注<正确名>'],
  ['<错词>', '<正确名>'],
]
```

**这一步不能省**——错误标注会让模型学错发音。

### 步骤 3：预处理

| 阶段 | 脚本 | 产物 |
|---|---|---|
| 1/3 | `prepare_datasets/1-get-text.py` | `3-bert/` |
| 2/3 | `prepare_datasets/2-get-hubert-wav32k.py` | `4-cnhubert/`、`5-wav32k/` |
| 3/3 | `prepare_datasets/3-get-semantic.py` | `6-name2semantic-0.tsv` |

环境变量：

```python
env['PYTHONPATH'] = f'{ROOT}\\GPT_SoVITS;{ROOT}'
env['CUDA_VISIBLE_DEVICES'] = '0'
```

11 段素材约 90 秒完成。

### 步骤 4：训练 s1

**官方的 pytorch-lightning 训练在本机会崩溃**（0xC0000005 访问违例），
必须用自写训练循环：

```python
for epoch in range(1, epochs + 1):
    for batch in loader:
        x = batch['phoneme_ids'].long().to(dev)
        y = batch['semantic_ids'].long().to(dev)
        bert = batch['bert_feature'].float().to(dev)   # 必须转 float32
        out = net(x, x_lens, y, y_lens, bert)
        loss = out[0] if isinstance(out, tuple) else out
        opt.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(), grad_clip)
        opt.step()
        sched.step()
```

配置要点：

```yaml
train:
  epochs: 25
  precision: '32'          # 16-mixed 会崩溃
data:
  num_workers: 0           # Windows 下 >0 会卡死
pretrained_s1: .../pretrained_models/s1v3.ckpt
```

### 步骤 5：转推理格式

**这一步最容易漏。** 训练保存的是原始 `net.state_dict()`，推理要求：

1. 外层包 `{'weight': ..., 'config': ...}`
2. 所有 key 加 `model.` 前缀

```python
raw = torch.load(SRC, map_location='cpu', weights_only=False)
state = raw.get('state_dict', raw)
prefixed = {k if k.startswith('model.') else f'model.{k}': v for k, v in state.items()}
torch.save({'weight': prefixed, 'config': cfg}, DST)
```

### 步骤 6：推理

```python
from GPT_SoVITS.inference_webui import change_gpt_weights, change_sovits_weights, get_tts_wav

change_gpt_weights(gpt_path='.../s1latest_infer.ckpt')
change_sovits_weights(sovits_path='.../v2Pro/s2Gv2Pro.pth')

results = list(get_tts_wav(
    ref_wav_path=REF, prompt_text=REF_TEXT, prompt_language='中文',
    text='你好，我是示例角色。', text_language='中文',
    top_k=15, top_p=1, temperature=1, speed=1,
))
```

**参考文本必须与参考音频严格对应**，从训练 list 读取最保险。

---

## 六、关键经验

### 训练轮数不是越多越好

| 轮数 | 素材 | loss | 效果 |
|---|---|---|---|
| 15 | 35 段 | 3339 | 3/5 ✅ |
| **25** | 35 段 | **1713** | **3/5 最佳** |
| 30 | 44 段 | 661 | 0/3 ❌ 过拟合 |

**loss 最低不一定最好。** 30 轮时 loss 只有 661，但第 3 句完全丢失。

### 素材质量比数量重要

70 秒（11 段）训出 loss 228，效果与 35 段相当。

反例：44 段素材中有 26 段因语速异常被过滤，有效只剩 18 段，反而更差。

### 爆音必须处理

原始输出 70-95% 采样点满幅削波：

```python
peak = float(np.abs(w).max())
if peak > 0:
    w = w / peak * 0.85
```

### torchaudio 全部改用 soundfile

torch 2.11 的 `torchaudio.load()` 依赖 torchcodec。需改 `inference_webui.py` 三处：

```python
import soundfile as sf
data, sr = sf.read(path, dtype='float32', always_2d=True)
audio = torch.from_numpy(data).transpose(0, 1)
```

### 专有名词是难点

模型对角色名发音容易出错（例如把名字读成音近的其他字）。
原因是素材里该名字出现次数太少，ASR 也没识准。
缓解办法：补充包含该名字的音频素材。

---

## 七、验证方法

**必须把生成的音频转写回文字**，不能只看时长。

时长正常不代表内容正确。曾出现过 8.8 秒音频但内容完全无关的情况。

验证流程：

```
生成音频 → ASR 转写 → 与预期文本逐字比对 → 统计完全一致率
```

---

## 八、HTTP 服务

常驻内存，避免每次推理重新加载：

```powershell
$env:PYTHONPATH='...\GPT-SoVITS;...\GPT-SoVITS\GPT_SoVITS'
python tts_server.py
```

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/health` | 返回服务状态 |
| POST | `/synthesize` | `{"text":"...","speed":1.0}` → WAV |

默认端口 9880，可用 `GPT_SOVITS_PORT` 覆盖。

---

## 九、新增音色清单

1. 素材放到 `samples\`
2. 改切分脚本的 `SRC`/`OUT`/`NAME`，运行
3. 检查并修正 ASR 标注错字
4. 建配置 `configs\s1-<名字>.yaml`
5. 跑预处理三步
6. `TRAIN_EXP=<名字>` 跑训练
7. 转推理格式
8. 生成样本

---

## 十、时间成本参考

| 任务 | 耗时 |
|---|---|
| 环境搭建（首次） | 1-2 小时 |
| 素材切分 + 标注 | 5-15 分钟 |
| 预处理（11 段） | 90 秒 |
| 预处理（44 段） | 约 3 分钟 |
| 训练 25 轮（11 段） | 约 8 分钟 |
| 训练 25 轮（35 段） | 约 60 分钟 |
| 生成 5 句样本 | 约 1 分钟 |

---

## 十一、复盘

**产出**：
- 2 个可用音色模型
- 1 套完整训练/推理/服务脚本

**主要教训**：
- 效果验证必须转写回文字
- 训练轮数不是越多越好
- loss 下降 ≠ 主观效果提升
- 小数据集容易过拟合
