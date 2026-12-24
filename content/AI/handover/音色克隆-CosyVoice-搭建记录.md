# CosyVoice 音色克隆 — 搭建记录

归档日期：2026-12-16
状态：**✅ 搭建成功，方案可用；对比后音质不如 GPT-SoVITS，未采用**

> **脱敏说明**：本文中的音色名称均为示例代称，具体人物/作品名称已做替换。

> **说明**：CosyVoice 并非搭建失败。它在本机能跑通并生成可听语音，
> 只是试听对比后主观效果不如 GPT-SoVITS。本机删除相关文件是为省空间（46.8 GB），
> 如果以后需要零样本方案，按本文可以重新搭起来。

---

## 一、选型背景

音色克隆试过两条技术路线：**CosyVoice**（零样本）和 **GPT-SoVITS**（微调）。
试听对比后采用 GPT-SoVITS。

| 项目 | CosyVoice | GPT-SoVITS |
|---|---|---|
| 原理 | 零样本，每次靠参考音频 | 微调，把音色训进模型 |
| 换音色成本 | 换一段参考音频即可 | 需重新训练（约 10-60 分钟） |
| 素材要求 | 十几秒也能试 | 需要 1 分钟以上的干净音频 |
| 对参考音频的依赖 | 每次推理都依赖 | 训练后不依赖 |
| 音质 | 中 | **高** |
| 平台 | 需 Linux | Windows 原生可用 |

**取舍**：要质量选 GPT-SoVITS，要快速试音色选 CosyVoice。

> GPT-SoVITS 方案详情见 `音色克隆-GPT-SoVITS-搭建记录.md`

---

## 二、各版本表现

| 版本 | 模式 | Windows | Linux(CPU) | 结果 |
|---|---|---|---|---|
| 300M-SFT (v1) | SFT 内置音色 | — | ✅ 可用 | 2/3 正确，但无法克隆 |
| 300M-SFT (v1) | 零样本 | — | ✅ **可用** | 2/3 正确，可克隆 |
| CosyVoice2-0.5B | 零样本 | ❌ 乱码 | ⚠️ 输出异常 | 未跑通 |
| CosyVoice3-0.5B | 零样本 | ❌ 乱码 | ⚠️ 输出异常 | 未跑通 |

**v1（300M-SFT）是唯一跑通的版本**，后续优先用它。

---

## 三、关键技术发现

### 1. v2/v3 在 Windows 上文本条件失效

```
文本嵌入 norm:      0.7126   (9 个 token)
语音嵌入 norm:     15.2644   (250 个 token)
                    比值 21.42 倍
```

输入不同文本，输出 logits 余弦相似度 **0.9983**（几乎相同）。
模型完全忽略输入文本，只复述参考音频。

放大中文嵌入 2.36 倍试过，无效。

### 2. 中文 token 嵌入幅度偏小

```
id < 1 万  (英文常用)  平均 norm: 0.6855
id > 10 万 (中文)      平均 norm: 0.2904
                       比值 2.36 倍
```

### 3. 参考音频首尾静音会被编码成同一 token

静音对应 token id **6486**：

```
含静音: 6486 出现 11 次 / 87 tokens
裁掉后: 6486 出现  0 次 / 73 tokens
```

**零样本必须先裁首尾静音**，否则模型会复述静音段。

### 4. v3 的 `<|endofprompt|>` token id 不一致

上游硬编码 151646，实际 tokenizer 是 151665，需动态查找：

```python
eop_ids = {151646, 151665}
assert any(t in eop_ids for t in text.flatten().tolist())
```

### 5. 显卡兼容性

```
RTX 50 系 = sm_120
torch 2.3.1 只支持到 sm_90
→ CUDA error: no kernel image is available
```

官方要求 torch 2.3.1，新显卡需要 2.7+，两者不可兼得。
**唯一办法是用 CPU**（慢 20-50 倍）。

---

## 四、搭建步骤

### 必须用 Linux（WSL2 即可）

```bash
wsl --install Ubuntu-24.04
apt-get install -y git wget curl build-essential sox libsox-dev unzip
conda create -y -n cosyvoice python=3.10
pip install torch==2.3.1 torchaudio==2.3.1 --index-url https://download.pytorch.org/whl/cu121
pip install -r requirements.txt
conda install -y -c conda-forge pynini     # pip 编译会失败
```

### 模型

| 模型 | 大小 | 来源 |
|---|---|---|
| CosyVoice-300M-SFT | 2.14 GB | modelscope `iic/CosyVoice-300M-SFT` |
| CosyVoice2-0.5B | 3.25 GB | modelscope `iic/CosyVoice2-0.5B` |
| CosyVoice3-0.5B | 5.37 GB | modelscope `FunAudioLLM/Fun-CosyVoice3-0.5B-2512` |

v3 还需复制 CosyVoice2 的 `CosyVoice-BlankEN/`（Qwen tokenizer）。

### 推理（v1 零样本，已验证可用）

```python
import torch
torch.cuda.is_available = lambda: False   # 显卡不兼容，强制 CPU

from cosyvoice.cli.cosyvoice import AutoModel
cosy = AutoModel(model_dir='pretrained_models/CosyVoice-300M-SFT')

for out in cosy.inference_zero_shot(
    '你好，我是示例角色。',        # 目标文本
    '参考音频的准确转写',          # prompt text（必须准确）
    '/path/to/reference.wav',
    stream=False,
):
    audio = out['tts_speech']
```

---

## 五、依赖踩坑顺序

按顺序处理，每修完一个才暴露下一个：

| 报错 | 解决 |
|---|---|
| `No module named 'ruamel'` | `pip install ruamel.yaml` |
| `Loader has no attribute max_depth` | 降到 `ruamel.yaml==0.17.40` |
| `huggingface-hub 2.7.0` 太新 | `pip install "huggingface-hub<1.0"` |
| `No module named 'safetensors'` | `pip install safetensors` |
| `tokenizers 0.23.3` 太新 | `pip install "tokenizers>=0.21,<0.22"` |
| `No module named 'typeguard'` | `pip install typeguard` |
| `No module named 'scipy'` | `pip install scipy` |
| `No module named 'einops'` | `pip install einops` |
| `No module named 'PIL'` | `pip install pillow` |
| `No module named 'lightning_utilities'` | `pip install lightning-utilities` |
| `No module named 'torchmetrics'` | `pip install --no-deps torchmetrics` |
| `torch.library has no attribute register_fake` | **卸载 torchvision** |
| `TorchCodec is required` | 改用 soundfile |

**重要**：pip 装依赖时会偷偷升级 torch，每次装完必须检查并强制恢复 2.3.1：

```bash
pip install --no-deps --force-reinstall torch-2.3.1+cu121*.whl
```

---

## 六、本机删除的文件

| 路径 | 大小 |
|---|---|
| Windows CosyVoice 目录 | 12.62 GB |
| conda cosyvoice 环境 | 6.00 GB |
| WSL Ubuntu 磁盘 | 28.17 GB |
| **合计** | **46.8 GB** |

WSL 已 `wsl --unregister Ubuntu-24.04` 注销。
Docker 的 WSL 实例未受影响。

---

## 七、什么情况下值得重新搭

| 场景 | 建议 |
|---|---|
| 想快速试很多音色 | ✅ 零样本更方便，不用训练 |
| 只有几十秒素材 | ✅ 零样本不受素材量限制 |
| 要最高音质 | ❌ 用 GPT-SoVITS |
| 想要 Windows 原生 | ❌ 必须 Linux |
| 有 sm_90 或更低的老显卡 | ✅ 可跑 GPU，快很多 |
