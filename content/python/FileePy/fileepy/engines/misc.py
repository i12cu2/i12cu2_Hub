"""Best-effort converters for miscellaneous domains.

OCR is included here because it shares the "picture -> text" shape with
Filee's Clean/Ocr engines. Font conversion uses fontTools. Other domains
(CAD / 3D / Geo / HWP / OFD) are intentionally left unregistered because
no reliable Python implementation exists yet; the route planner reports
them honestly as unsupported rather than producing broken output.
"""
from __future__ import annotations

from ..core.converter import Converter, ConverterResult
from ..core.registry import ConversionEdge


class OcrImageToTextConverter(Converter):
    """Recognize text in an image via Tesseract."""

    id = "ocr.image_to_text"
    display_name = "Image OCR to TXT"
    dependencies = ("pytesseract", "Pillow")
    tools = ("tesseract",)

    def __init__(self):
        self.edges = (
            ConversionEdge("jpg", "txt", 20),
            ConversionEdge("png", "txt", 20),
            ConversionEdge("tiff", "txt", 20),
            ConversionEdge("bmp", "txt", 20),
        )

    def convert_file(self, src, dst, source_format, target_format, **options):
        import pytesseract
        lang = options.get("lang", "eng")
        text = pytesseract.image_to_string(str(src), lang=lang)
        dst.write_text(text, encoding="utf-8")
        return ConverterResult(outputs=[dst])


class FontTtfToWoffConverter(Converter):
    """Convert TTF/OTF to WOFF/WOFF2 via fontTools."""

    id = "fonts.ttf_to_woff"
    display_name = "TTF/OTF to WOFF"
    dependencies = ("fonttools",)

    def __init__(self):
        self.edges = (
            ConversionEdge("ttf", "woff", 10),
            ConversionEdge("otf", "woff", 10),
            ConversionEdge("ttf", "woff2", 12),
            ConversionEdge("otf", "woff2", 12),
        )

    def convert_file(self, src, dst, source_format, target_format, **options):
        from fontTools.ttLib import TTFont
        font = TTFont(str(src))
        font.flavor = "woff" if target_format == "woff" else "woff2"
        font.save(str(dst))
        return ConverterResult(outputs=[dst])
