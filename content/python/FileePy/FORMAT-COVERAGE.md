# Format coverage matrix

对照 Filee README 的格式分类，标注 FileePy 当前实现情况。

图例：✅ 已实现 · 🟡 部分实现（保真度/格式数低于 Filee） · ⬜ 未实现（无可靠 Python 方案，路由如实报无路线）

| Filee 类别 | 代表格式 | 状态 | FileePy 实现 |
|---|---|---|---|
| Images | JPG/PNG/WEBP/BMP/TIFF/GIF/ICO/PPM/TGA/PCX/DDS/JP2/APNG | 🟡 | Pillow 互转、缩放、灰度、转 PDF |
| Images | HEIC/AVIF/QOI/JXL/EXR/HDR/FITS/DICOM/PSD/XCF/PDN | ⬜ | Pillow 可读但不可写；未声明边 |
| Camera RAW | CR2/CR3/NEF/ARW/DNG | ⬜ | 需 rawpy/LibRaw，待实现 |
| Vector | SVG/EMF/WMF/EPS/PS/DXF/DWG | ⬜ | 需 cairosvg/svglib，待实现 |
| PDF | 拆分/合并/渲染/转文本/PDF→图片 | ✅ | pypdf + PyMuPDF |
| PDF | 签名/PDF-A/压缩/OCR 图片型 PDF | ⬜ | 待实现 |
| Documents | DOCX↔TXT/HTML、DOCX 表格→CSV/XLSX | 🟡 | python-docx |
| Documents | DOC/ODT/RTF/WPS/Pages/HWP/OFD/XPS/EML/MSG/PST | ⬜ | 待实现（部分需 LibreOffice） |
| Spreadsheets | XLSX↔CSV/TSV、XLS 读 | 🟡 | openpyxl |
| Spreadsheets | ODS/XLSB/Numbers | ⬜ | 待实现 |
| Presentations | PPTX→Markdown | 🟡 | python-pptx（仅文本摘要） |
| Presentations | PPTX→PDF/图片、ODP/Keynote | ⬜ | 待实现 |
| Text/Markup | HTML→MD/TXT、TXT/MD→PDF/DOCX | 🟡 | 标准库 + reportlab + python-docx |
| Text/Markup | reST/LaTeX/Org/AsciiDoc/Typst/Jupyter → 互转 | ⬜ | 需 pandoc，待实现 |
| E-books | EPUB↔TXT | 🟡 | ebooklib（纯文本，无排版保真） |
| E-books | MOBI/AZW3/FB2/CBZ/CBR/CHM | ⬜ | 待实现（需 calibre） |
| Video | MP4/MOV/MKV/WEBM/AVI/WMV/FLV/MPEG/TS ↔ 互转 | ✅ | ffmpeg |
| Video | 视频→GIF、抽音轨 | ✅ | ffmpeg |
| Audio | MP3/M4A/AAC/WAV/FLAC/OGG/OPUS/WMA/AIFF ↔ 互转 | ✅ | ffmpeg |
| Subtitles | SRT/ASS/WebVTT/SMI/JSON 互转 | ✅ | pysubs2 |
| Subtitles | 视频内嵌字幕轨提取 | ✅ | ffmpeg |
| Archives | ZIP/TAR/GZ/BZ2/XZ/7Z/RAR 解压、打包 ZIP | 🟡 | 标准库 + py7zr + rarfile |
| Data | JSON/JSONL/CSV/TSV/YAML/XML 互转 | ✅ | 标准库 + PyYAML |
| Data | vCard/iCalendar/调色板/FASTA/NEXUS | ⬜ | 待实现 |
| Fonts | TTF/OTF→WOFF/WOFF2 | ✅ | fonttools |
| OCR | 图片→文字 | 🟡 | pytesseract + tesseract |
| CAD | G-code/Gerber/DXF/DWG | ⬜ | 待实现 |
| 3D models | GLB/GLTF/STL/OBJ/3MF/PLY/FBX/3DS | ⬜ | 待实现 |
| Geo | Shapefile/GeoJSON/KML/GPX/OSM/GeoPackage | ⬜ | 待实现 |

## 说明

- 格式注册表中已登记 163 个格式（含大量仅在 Filee 支持、FileePy 尚未实现边的格式），因此 `fileepy formats` 能完整列出，但未实现转换的格式在 `fileepy routes` / `convert` 中会明确报"无路线"。
- 边数量随转换器注册动态统计；`FileePy` 默认最多规划 4 跳。
- 未实现类别不伪装成功，这是刻意设计：宁可报"不支持"，也不产出损坏文件。
