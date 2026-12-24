# FileePy

Python 格式转换工具包，参考 [Filee](https://github.com/KnifeLemon/Filee) 的架构（格式注册 + `IConverter` 边 + Dijkstra 路由规划 + 任务管线），用 Python 生态重新实现其格式转换能力。

> 这是 Filee 的**派生作品**，架构与部分代码转译自 Filee（MIT，© 2026 Myeonggu Kim (KnifeLemon) and Filee contributors）。详见 [NOTICE](NOTICE)、[LICENSE](LICENSE)、[THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md)。

## 定位

与 `../Change/` 下"一个格式 = 一个独立 .py 脚本"的风格不同，FileePy 是一个**可复用的包**：

- 格式注册与别名体系（163 个格式）
- 每个转换器声明若干 `source -> target` 边
- `RoutePlanner` 用 Dijkstra 自动串联多步转换（默认最多 4 跳，如 `docx -> csv -> xlsx`、`epub -> txt -> pdf`）
- 依赖按需检查，缺什么明确告诉你装什么，不会静默产出错误结果

## 安装

```bash
pip install -e .            # 仅框架
pip install -e '.[full]'    # 全部可选依赖
pip install -e '.[images,pdf,office,data]'  # 按需
```

外部引擎（FFmpeg、Tesseract OCR）需单独安装并加入 PATH。

## 用法

### 命令行

```bash
fileepy formats                    # 列出所有格式
fileepy formats --category image   # 按类别筛选
fileepy routes docx xlsx           # 查看转换路线
fileepy check                      # 检查各转换器依赖是否齐全
fileepy convert photo.png --to jpg
fileepy convert *.png --to webp -o converted
fileepy convert note.txt --to pdf --quality 90
```

### Python API

```python
from fileepy import convert, RoutePlanner, registry

job = convert("a.png", "jpg", "a.jpg")
print(job.state.value, job.outputs)   # completed [PosixPath('a.jpg')]

# 查看多步路线
print([str(s) for s in RoutePlanner().plan("epub", "pdf")])  # epub->txt, txt->pdf

# 格式注册信息
print(registry.stats())
```

## 当前覆盖

见 [FORMAT-COVERAGE.md](FORMAT-COVERAGE.md)。大致分为：

| 领域 | 状态 | 依赖 |
|---|---|---|
| 图片互转、缩放、灰度、图片转 PDF | 已实现 | Pillow |
| PDF 拆分/合并/渲染/转文本、文本转 PDF | 已实现 | pypdf / PyMuPDF / reportlab |
| DOCX↔文本/HTML、DOCX 表格、XLSX↔CSV、PPTX 摘要、HTML→MD/TXT | 已实现 | python-docx / openpyxl / python-pptx |
| JSON/CSV/TSV/YAML/XML 互转 | 已实现 | PyYAML |
| 字幕互转、提取视频字幕轨 | 已实现 | pysubs2 / ffmpeg |
| EPUB↔TXT | 已实现 | ebooklib |
| 音视频转码、抽音轨、视频转 GIF | 已实现 | ffmpeg |
| 压缩包解压/打包 | 已实现 | 标准库 / py7zr / rarfile |
| 图片 OCR | 已实现 | pytesseract + tesseract |
| TTF/OTF→WOFF/WOFF2 | 已实现 | fonttools |
| HWP/OFD/CAD/3D/地理信息 | **未实现**（无可靠 Python 库，路由如实报"无路线"） | — |

## 测试

```bash
python selftest.py    # 无需第三方依赖：注册、路由、依赖状态
python e2e_test.py    # 需安装依赖：11 项真实文件转换
```

## 目录

```
FileePy/
├── pyproject.toml
├── LICENSE / NOTICE / THIRD-PARTY-NOTICES.md
├── README.md / FORMAT-COVERAGE.md
├── fileepy/
│   ├── __init__.py
│   ├── cli.py
│   ├── core/          # 注册表 / converter 抽象 / 路由 / 管线 / 异常
│   └── engines/       # images, pdf, documents, data, subtitles,
│                      # ebooks, media, archives, misc
└── selftest.py / e2e_test.py
```
