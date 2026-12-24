# ToolKnitPy · ToolKnit Desktop 工具能力 Python 重写

参考 [toolknit-desktop](https://github.com/ZihangDong/toolknit-desktop)（MIT 许可）的 12 个分类、95 项桌面工具，用 Python 生态重写成独立脚本。**每个工具一个独立 .py，彼此解耦**。

## 用法

与 FileePy / PdfCraftPy 一致：

- **文件处理类**：拖放文件/文件夹到脚本图标上，或 `python 脚本.py 路径1 路径2 ...`
- **工具类**（计算/开发者/硬件等）：`python 脚本.py [参数...]`，无参数用脚本顶部 CONFIG 配置区
- 顶部有 `CONFIG 配置区`（参数、路径、模式等），按需修改

依赖缺失时自动 `pip install`；外部工具（ffmpeg、tesseract、LibreOffice）需自行安装并加入 PATH。

## 分类与脚本（92 个）

**PDF/**（21）：合并、拆分、加页码、裁剪、转图像、转Word、转扫描件、图像转PDF、提取文本、新建空白、旋转、加密、解密、压缩、文字增强、Excel转PDF、Word转PDF、转PPT、转Excel、对象移除、敏感信息遮盖

**图片/**（10）：裁剪、颜色替换、背景移除、格式转换、压缩、长图拼接、图标生成、OCR改字、表格扫描、Logo设计

**PPT/**（7）：转PDF、转图片、提取图片、提取文本、压缩、大纲生成(AI)、草稿生成(AI)

**音频/**（4）：格式转换、BPM测速、剪辑、音频提取

**视频/**（4）：格式转换、截帧、转GIF、屏幕录制

**文本/**（7）：文本统计、文本格式化、音视频转文字、提词器、字幕处理、Markdown转HTML、会议录音纪要(AI)

**计算/**（5）：体脂率、时间戳、房贷、利息、密码生成

**创意/**（4）：配色提取、颜色空间转换、快速截图、打字测试

**清理/**（9）：文件快速搜索、大文件扫描、重复文件查找、系统清理、磁盘空间分析、文档内容搜索、文档对比、批量重命名、文件夹自动化

**AI/**（5）：PDF转Markdown、文字润色、智能翻译、文档生成、表格生成

**硬件/**（9）：硬件概览、CPU内存、显卡显示器、主板固件、磁盘健康、网络设备、电源传感器、剪贴板、任务栏外观

**开发者/**（7）：JSON格式化、Base64编解码、URL编解码、UUID生成、JWT查看、哈希计算、XML格式化

## 说明

- 每个脚本完全自包含，只 import 标准库与公开第三方库，不 import 任何自定义模块
- 输出带后缀写回源目录（如 `_页码.pdf`、`_压缩.pdf`），已存在则跳过
- **AI 类脚本**需要环境变量 `OPENAI_API_KEY`（可选 `OPENAI_BASE_URL` / `OPENAI_MODEL`），未配置时用默认内容
- 比 ToolKnit 的 95 项少 3 项（任务中心、工具串联等纯 GUI 交互类未做）

## 依赖

- 各脚本按需自动安装（pypdf / PyMuPDF / Pillow / openpyxl / python-docx / python-pptx / reportlab / pysubs2 等）
- 外部工具：ffmpeg（音视频）、tesseract（OCR）、LibreOffice（PPT 转 PDF/图片，可选）
- 硬件类脚本使用 Windows 命令（wmic / powercfg / reg / powershell），部分需要 psutil
