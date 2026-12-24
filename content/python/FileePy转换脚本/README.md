# FileePy · 拖放式格式转换脚本集

本目录存放从 [Filee](https://github.com/KnifeLemon/Filee) 转换能力转译而来的 **Python 独立脚本**，风格与本仓库 `Change/` 下的既有脚本一致：**每个脚本完全自包含、彼此解耦、不 import 任何自定义模块，可单独拖放运行**。

当前共 **61 个脚本**，覆盖约 **313 个格式转换对**、**97 种格式**。Filee 宣传的 "270+ formats" 指格式种类，其转换实现同样由几十个 converter 支撑；本目录以脚本为单位，一个脚本可接受多种源格式（如 `图片转JPG.py` 接受 14 种图片）。

> 如果你希望"一个格式对 = 一个独立脚本"，见 [../FileePy单转/](../FileePy单转/)（279 个脚本，行为与本目录一致）。两套并存，按需取用。

> 派生自 Filee（MIT，© 2026 Myeonggu Kim (KnifeLemon) and Filee contributors），架构与转换思路参考其格式能力，用 Python 生态重写。

## 怎么用（拖放）

把 **一个或多个文件/文件夹** 拖到某个脚本的图标上即可：

- 脚本递归收集拖入路径下的**所有子文件、孙文件**
- 只处理符合源格式的文件（例如拖到 `txt转pdf.py` 就只挑其中的 `.txt`）
- 转换成 **同名、同目录** 的目标文件（如 `note.txt` → 同目录 `note.pdf`）
- **目标已存在则跳过**，不覆盖；结束打印 `成功 / 跳过 / 失败 / 共` 统计

也可以命令行传路径：

```powershell
python 图片转JPG.py "D:\照片" "D:\单张.png"
```

双击运行时，用脚本内 `DEFAULT_PATHS = [r""]` 填写默认路径兜底。

## 通用约定

| 项 | 规则 |
|---|---|
| 命名 | `源转目标.py`（中文），如 `txt转pdf.py`、`pdf转txt.py` |
| 输出位置 | 源文件所在目录，同名换后缀 |
| 已存在目标 | 跳过（不覆盖） |
| 依赖 | 脚本顶部自动检测；缺失时自动 `pip install`（ffmpeg/tesseract 需自行安装） |
| 入参 | 命令行/`sys.argv` 优先，无参数时用脚本内默认路径 |

多文件合并类脚本（拖入全部项目合成一个输出）：
- `PDF/PDF合并.py` → 第一个文件所在目录生成 `合并.pdf`
- `压缩包/打包ZIP.py` → 第一个项目所在目录生成 `打包.zip`
- `图片/图片转PDF.py` → 第一个图片所在目录生成 `图片合并.pdf`

## 脚本清单

### 图片/（17）
`图片转JPG / PNG / WEBP / BMP / TIFF / GIF / ICO / PPM / TGA`、`图片转灰度`、`图片缩放`、`图片转PDF`（多图合一）、`图片转HEIC`、`图片转AVIF`、`HEIC转JPG`、`HEIC转PNG`（HEIC/HEIF/AVIF→JPG/PNG）、`RAW转JPG`（CR2/NEF/ARW/DNG 等）

### PDF/
`PDF转TXT`、`PDF转PNG`（每页一图）、`PDF拆页`、`TXT转PDF`、`PDF合并`

### 文档/（10）
`DOCX转TXT`、`TXT转DOCX`、`DOCX转HTML`、`XLSX转CSV`、`CSV转XLSX`、`PPTX转TXT`、`HTML转TXT`、`HTML转Markdown`、`ODT转TXT`、`RTF转TXT`

### 数据/
`JSON转CSV`、`CSV转JSON`、`JSON转YAML`、`YAML转JSON`、`JSON转XML`

### 字幕/
`字幕转SRT`、`字幕转ASS`、`字幕转VTT`

### 矢量/（2）
`SVG转PNG`、`SVG转PDF`

### CAD/（2）
`DXF转PDF`、`DXF转SVG`

### 电子书/（2）
`EPUB转TXT`、`TXT转EPUB`

### 地理/（5）
`GeoJSON转SHP`、`SHP转GeoJSON`、`GeoJSON转GPKG`、`CSV转GeoJSON`、`GeoJSON转KML`

### 音视频/
`视频转MP3`、`MP3转WAV`、`视频转GIF`、`压缩视频720P`

### 压缩包/
`解压ZIP`、`解压TAR`、`打包ZIP`

### OCR/
`图片转文字`（Tesseract）

### 字体/
`TTF转WOFF`、`TTF转WOFF2`

## 说明

- 每个脚本完全自包含，只 import 标准库与公开的第三方库，**不依赖任何自定义模块**，可单独拷出使用。
- 依赖缺失时脚本会尝试自动 `pip install`；FFmpeg / Tesseract 属于外部程序，需自行安装并加入 PATH。
- 这些脚本是从 Filee 的转换能力中，选取 Python 生态能可靠实现的部分转译而来；HWP/OFD/CAD/3D 等无可靠 Python 方案的方向未纳入。
