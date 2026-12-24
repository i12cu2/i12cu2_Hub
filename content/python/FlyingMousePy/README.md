# FlyingMousePy · 飞鼠格式能力 Python 重写

参考 [flyingmouse-format](https://github.com/LaoFeng-mouse/flyingmouse-format)（Windows 离线格式转换工具）的格式能力矩阵，用 Python 生态重新实现。**每个转换一个独立脚本，彼此解耦**。

## 用法

拖放即用：

```
1) 拖放一个或多个文件/文件夹到脚本图标上
2) 命令行: python 图片转JPG.py 路径1 路径2 ...
3) 双击运行: 用脚本内 CONFIG 配置区的 DEFAULT_PATHS
```

每个脚本顶部有 `CONFIG 配置区`（DPI/质量/密码/语言/尺寸等，带合理默认值）。依赖缺失自动 `pip install`；OCR 需系统安装 **Tesseract**，音视频需 **FFmpeg**。

## 分类与脚本（60 个）

**图片/**（17）
`图片转JPG / PNG / WEBP / TIFF / GIF / AVIF / BMP / TGA / PPM / JP2 / ICO`、`图片缩放`、`图片转灰度`、`图片转PDF`（多图合一）、`图片转ICO多尺寸`（16~256px）、`ICO转图片`、`RAW转图片`（CR2/CR3/NEF/ARW/DNG 等 19 种）

**文本数据/**（9）
`文本转Markdown`、`文本转PDF`、`文本转DOCX`、`文本转EPUB`（按章拆分）、`EPUB转文本`、`XML转JSON`、`JSON转XML`、`CSV转JSON`、`JSON转CSV`

**字幕/**（4）
`字幕转SRT`、`字幕转VTT`、`字幕转ASS`、`字幕转TXT`

**Office/**（8）
`Word转TXT / HTML / Markdown`、`Excel转CSV / JSON`、`CSV转Excel`、`PPT转TXT / Markdown`

**PDF/**（11）
`PDF转TXT / Markdown / DOCX / XLSX（智能表格提取）/ 图片 / HTML`、`PDF合并`、`PDF拆分`、`PDF加密`、`PDF解密`、`PDF信息`

**音视频/**（6）
`视频转MP4 / GIF / MP3`、`音频转MP3 / WAV / FLAC`（FFmpeg）

**OCR/**（2）
`图片OCR转文字`、`PDF图片OCR`

**压缩包/**（3）
`文件夹打包ZIP`、`解压ZIP`、`解压TAR`

## 说明

- 每个脚本完全自包含，只 import 标准库与公开第三方库，可单独拷出使用。
- 输出带后缀写回源目录（如 `xxx_加密.pdf`、`xxx_第1页.png`），同名已存在则跳过。
- 图片多格式批量转换默认带 90 质量；需要精细化参数时改对应脚本的 CONFIG 区。
