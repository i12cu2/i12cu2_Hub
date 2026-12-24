"""PDF converters translated in spirit from Filee.Engines.Pdf.

Uses pypdf (merge/split/rotate), PyMuPDF (render/extract) and reportlab
(text/markdown to PDF).
"""
from __future__ import annotations

from pathlib import Path

from ..core.converter import Converter, ConverterResult
from ..core.registry import ConversionEdge


class PdfSplitConverter(Converter):
    """Split a PDF into single-page PDFs (or page ranges)."""

    id = "pdf.split"
    display_name = "PDF split"
    dependencies = ("pypdf",)
    direct_only = True

    def __init__(self):
        self.edges = (ConversionEdge("pdf", "pdf", 6),)

    def convert_file(self, src, dst, source_format, target_format, **options):
        from pypdf import PdfReader, PdfWriter
        reader = PdfReader(str(src))
        ranges = options.get("ranges")
        outputs = []
        if ranges is None:
            for i, page in enumerate(reader.pages):
                out = dst.parent / f"{dst.stem}_p{i+1}{dst.suffix}"
                w = PdfWriter()
                w.add_page(page)
                with open(out, "wb") as fh:
                    w.write(fh)
                outputs.append(out)
        else:
            for i, rng in enumerate(ranges):
                w = PdfWriter()
                for p in rng:
                    w.add_page(reader.pages[p - 1])
                out = dst.parent / f"{dst.stem}_{i+1}{dst.suffix}"
                with open(out, "wb") as fh:
                    w.write(fh)
                outputs.append(out)
        return ConverterResult(outputs=outputs)


class PdfMergeConverter(Converter):
    """Merge several PDFs into one, preserving order."""

    id = "pdf.merge"
    display_name = "PDF merge"
    dependencies = ("pypdf",)
    direct_only = True

    def __init__(self):
        self.edges = (ConversionEdge("pdf", "pdf", 6),)

    def convert_file(self, src, dst, source_format, target_format, **options):
        from pypdf import PdfWriter
        inputs = options.get("inputs") or [src]
        writer = PdfWriter()
        for p in inputs:
            writer.append(str(p))
        with open(dst, "wb") as fh:
            writer.write(fh)
        return ConverterResult(outputs=[dst])


class PdfToPngConverter(Converter):
    """Render PDF pages to PNG images."""

    id = "pdf.to_png"
    display_name = "PDF to PNG"
    dependencies = ("PyMuPDF",)

    def __init__(self):
        self.edges = (ConversionEdge("pdf", "png", 12),)

    def convert_file(self, src, dst, source_format, target_format, **options):
        import fitz  # PyMuPDF
        dpi = options.get("dpi", 150)
        zoom = dpi / 72
        doc = fitz.open(str(src))
        outputs = []
        for i, page in enumerate(doc):
            pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom))
            out = dst.parent / f"{dst.stem}_p{i+1}.png"
            pix.save(str(out))
            outputs.append(out)
        doc.close()
        return ConverterResult(outputs=outputs)


class PdfToTextConverter(Converter):
    """Extract text from a PDF."""

    id = "pdf.to_text"
    display_name = "PDF to TXT"
    dependencies = ("pypdf",)

    def __init__(self):
        self.edges = (ConversionEdge("pdf", "txt", 10),)

    def convert_file(self, src, dst, source_format, target_format, **options):
        from pypdf import PdfReader
        reader = PdfReader(str(src))
        text = "\n\n".join((p.extract_text() or "") for p in reader.pages)
        dst.write_text(text, encoding="utf-8")
        return ConverterResult(outputs=[dst])


class TextToPdfConverter(Converter):
    """Render plain text / markdown to PDF via reportlab."""

    id = "pdf.from_text"
    display_name = "Text/Markdown to PDF"
    dependencies = ("reportlab",)

    def __init__(self):
        self.edges = (
            ConversionEdge("txt", "pdf", 12),
            ConversionEdge("md", "pdf", 12),
        )

    def convert_file(self, src, dst, source_format, target_format, **options):
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfgen import canvas
        text = src.read_text(encoding="utf-8", errors="replace")
        c = canvas.Canvas(str(dst), pagesize=A4)
        width, height = A4
        y = height - 40
        for raw in text.splitlines():
            line = raw.rstrip()
            # Minimal markdown cleanup; a full renderer is out of scope.
            for token in ("# ", "## ", "### ", "**", "__", "`"):
                line = line.replace(token, "")
            while len(line) > 95:
                c.drawString(40, y, line[:95])
                line = line[95:]
                y -= 14
                if y < 40:
                    c.showPage()
                    y = height - 40
            c.drawString(40, y, line)
            y -= 14
            if y < 40:
                c.showPage()
                y = height - 40
        c.save()
        return ConverterResult(outputs=[dst])
