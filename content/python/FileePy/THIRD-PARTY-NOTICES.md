# Third-party notices

FileePy relies on the following third-party Python libraries and external
tools. Each keeps its own license; install only what you need via the
optional dependency groups in `pyproject.toml`.

| Component | Used for | License |
|---|---|---|
| [Filee](https://github.com/KnifeLemon/Filee) | architecture reference / translated code | MIT |
| Pillow | images | HPND |
| pyvips / libvips | large images | LGPL-2.1 |
| Wand (ImageMagick) | images | MIT / ImageMagick |
| pypdf | PDF read/merge/split | BSD-3-Clause |
| PyMuPDF | PDF render/extract | AGPL-3.0 / commercial |
| reportlab | PDF generation | BSD-3-Clause |
| pdfplumber | PDF tables/text | MIT |
| python-docx | DOCX | MIT |
| openpyxl | XLSX | MIT |
| python-pptx | PPTX | MIT |
| XlsxWriter | XLSX writing | BSD-2-Clause |
| PyYAML | YAML | MIT |
| pandas | dataframes | BSD-3-Clause |
| pysrt / pysubs2 | subtitles | MIT / BSD-3-Clause |
| ebooklib | EPUB | MIT |
| py7zr | 7z archives | LGPL-2.1 |
| rarfile | RAR read | ISC |
| pytesseract / Tesseract | OCR | Apache-2.0 / Apache-2.0 |
| easyocr | OCR | Apache-2.0 |
| FFmpeg | audio/video | LGPL-2.1+ / GPL |

External optional engines (FFmpeg, Tesseract, Ghostscript, LibreOffice,
calibre, Pandoc) must be installed separately and invoked as subprocesses;
they are not bundled with FileePy.
