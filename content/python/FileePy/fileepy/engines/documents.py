"""Document converters translated in spirit from Filee.Engines.Office/DocumentReaders.

python-docx / openpyxl / python-pptx cover the OOXML family; markdown is
handled with a small local HTML renderer to avoid a hard dependency.
"""
from __future__ import annotations

import html
import re
from pathlib import Path

from ..core.converter import Converter, ConverterResult
from ..core.registry import ConversionEdge


class DocxToTextConverter(Converter):
    id = "docx.to_text"
    display_name = "DOCX to TXT"
    dependencies = ("python-docx",)
    edges = (ConversionEdge("docx", "txt", 10),)

    def convert_file(self, src, dst, source_format, target_format, **options):
        import docx
        d = docx.Document(str(src))
        lines = [p.text for p in d.paragraphs]
        dst.write_text("\n".join(lines), encoding="utf-8")
        return ConverterResult(outputs=[dst])


class TextToDocxConverter(Converter):
    id = "docx.from_text"
    display_name = "TXT/Markdown to DOCX"
    dependencies = ("python-docx",)

    def __init__(self):
        self.edges = (ConversionEdge("txt", "docx", 12),
                      ConversionEdge("md", "docx", 12))

    def convert_file(self, src, dst, source_format, target_format, **options):
        import docx
        d = docx.Document()
        for line in src.read_text(encoding="utf-8", errors="replace").splitlines():
            d.add_paragraph(line)
        d.save(str(dst))
        return ConverterResult(outputs=[dst])


class DocxToHtmlConverter(Converter):
    id = "docx.to_html"
    display_name = "DOCX to HTML"
    dependencies = ("python-docx",)
    edges = (ConversionEdge("docx", "html", 12),)

    def convert_file(self, src, dst, source_format, target_format, **options):
        import docx
        d = docx.Document(str(src))
        parts = ["<!DOCTYPE html><html><body>"]
        for p in d.paragraphs:
            parts.append(f"<p>{html.escape(p.text)}</p>")
        parts.append("</body></html>")
        dst.write_text("\n".join(parts), encoding="utf-8")
        return ConverterResult(outputs=[dst])


class XlsxToCsvConverter(Converter):
    id = "xlsx.to_csv"
    display_name = "XLSX to CSV"
    dependencies = ("openpyxl",)

    def __init__(self):
        self.edges = (ConversionEdge("xlsx", "csv", 10),
                      ConversionEdge("xls", "csv", 14))

    def convert_file(self, src, dst, source_format, target_format, **options):
        import csv
        import openpyxl
        wb = openpyxl.load_workbook(str(src), data_only=True, read_only=True)
        ws = wb.active
        with open(dst, "w", newline="", encoding="utf-8") as fh:
            writer = csv.writer(fh)
            for row in ws.iter_rows(values_only=True):
                writer.writerow(["" if v is None else v for v in row])
        wb.close()
        return ConverterResult(outputs=[dst])


class CsvToXlsxConverter(Converter):
    id = "xlsx.from_csv"
    display_name = "CSV/TSV to XLSX"
    dependencies = ("openpyxl",)

    def __init__(self):
        self.edges = (ConversionEdge("csv", "xlsx", 10),
                      ConversionEdge("tsv", "xlsx", 10))

    def convert_file(self, src, dst, source_format, target_format, **options):
        import csv
        import openpyxl
        delim = "\t" if source_format == "tsv" else ","
        wb = openpyxl.Workbook()
        ws = wb.active
        with open(src, newline="", encoding="utf-8", errors="replace") as fh:
            for row in csv.reader(fh, delimiter=delim):
                ws.append(row)
        wb.save(str(dst))
        return ConverterResult(outputs=[dst])


class PptxToTextConverter(Converter):
    id = "pptx.to_text"
    display_name = "PPTX to Markdown"
    dependencies = ("python-pptx",)
    edges = (ConversionEdge("pptx", "md", 12),)

    def convert_file(self, src, dst, source_format, target_format, **options):
        from pptx import Presentation
        prs = Presentation(str(src))
        lines = []
        for i, slide in enumerate(prs.slides, 1):
            lines.append(f"## Slide {i}")
            for shape in slide.shapes:
                if shape.has_text_frame:
                    lines.append(shape.text_frame.text)
        dst.write_text("\n\n".join(lines), encoding="utf-8")
        return ConverterResult(outputs=[dst])


class HtmlToMarkdownConverter(Converter):
    """Minimal HTML -> Markdown (headings, paragraphs, links, emphasis)."""

    id = "html.to_markdown"
    display_name = "HTML to Markdown"
    edges = (ConversionEdge("html", "md", 10), ConversionEdge("htm", "md", 10))

    def convert_file(self, src, dst, source_format, target_format, **options):
        raw = src.read_text(encoding="utf-8", errors="replace")
        raw = re.sub(r"(?is)<(script|style).*?</\1>", "", raw)
        raw = re.sub(r"(?i)<h1[^>]*>(.*?)</h1>",
                     lambda m: "# " + m.group(1), raw)
        raw = re.sub(r"(?i)<h2[^>]*>(.*?)</h2>",
                     lambda m: "## " + m.group(1), raw)
        raw = re.sub(r"(?i)<h3[^>]*>(.*?)</h3>",
                     lambda m: "### " + m.group(1), raw)
        raw = re.sub(r'(?i)<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>',
                     lambda m: f"[{m.group(2)}]({m.group(1)})", raw)
        raw = re.sub(r"(?i)<(b|strong)[^>]*>(.*?)</\1>", r"**\2**", raw)
        raw = re.sub(r"(?i)<(i|em)[^>]*>(.*?)</\1>", r"*\2*", raw)
        raw = re.sub(r"(?i)<br\s*/?>", "\n", raw)
        raw = re.sub(r"(?is)</p>", "\n\n", raw)
        raw = re.sub(r"<[^>]+>", "", raw)
        raw = html.unescape(raw)
        raw = re.sub(r"\n{3,}", "\n\n", raw).strip()
        dst.write_text(raw + "\n", encoding="utf-8")
        return ConverterResult(outputs=[dst])


class HtmlToTextConverter(Converter):
    id = "html.to_text"
    display_name = "HTML to TXT"
    edges = (ConversionEdge("html", "txt", 8), ConversionEdge("htm", "txt", 8))

    def convert_file(self, src, dst, source_format, target_format, **options):
        raw = src.read_text(encoding="utf-8", errors="replace")
        raw = re.sub(r"(?is)<(script|style).*?</\1>", "", raw)
        raw = re.sub(r"(?i)<br\s*/?>", "\n", raw)
        raw = re.sub(r"(?is)</(p|div|h[1-6]|li)>", "\n", raw)
        raw = re.sub(r"<[^>]+>", "", raw)
        raw = html.unescape(raw)
        raw = re.sub(r"\n{3,}", "\n\n", raw).strip()
        dst.write_text(raw + "\n", encoding="utf-8")
        return ConverterResult(outputs=[dst])


class DocxTableToCsvConverter(Converter):
    """Extract the first DOCX table to CSV (Filee: DOCX tables -> XLSX/CSV)."""

    id = "docx.table_to_csv"
    display_name = "DOCX tables to CSV"
    dependencies = ("python-docx",)

    def __init__(self):
        self.edges = (ConversionEdge("docx", "csv", 12),
                      ConversionEdge("html", "csv", 16))

    def convert_file(self, src, dst, source_format, target_format, **options):
        import csv
        if source_format == "docx":
            import docx
            d = docx.Document(str(src))
            rows = [[c.text for c in row.cells] for t in d.tables for row in t.rows]
        else:
            import re
            raw = src.read_text(encoding="utf-8", errors="replace")
            rows = []
            for tr in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", raw):
                rows.append([html.unescape(re.sub(r"<[^>]+>", "", cell)).strip()
                             for cell in re.findall(r"(?is)<t[dh][^>]*>(.*?)</t[dh]>", tr)])
        with open(dst, "w", newline="", encoding="utf-8") as fh:
            csv.writer(fh).writerows(rows)
        return ConverterResult(outputs=[dst])
