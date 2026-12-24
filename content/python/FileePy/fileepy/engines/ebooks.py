"""E-book converters translated in spirit from Filee.Engines.Ebooks."""
from __future__ import annotations

import html
import re
from pathlib import Path

from ..core.converter import Converter, ConverterResult
from ..core.registry import ConversionEdge


class EpubToTextConverter(Converter):
    """Extract an EPUB's text to a single TXT file."""

    id = "ebooks.epub_to_text"
    display_name = "EPUB to TXT"
    dependencies = ("ebooklib",)
    edges = (ConversionEdge("epub", "txt", 10),)

    def convert_file(self, src, dst, source_format, target_format, **options):
        from ebooklib import epub
        book = epub.read_epub(str(src))
        parts = []
        for item in book.get_items():
            if item.get_type() == 9:  # ITEM_DOCUMENT
                raw = item.get_content().decode("utf-8", errors="replace")
                raw = re.sub(r"(?is)<(script|style).*?</\1>", "", raw)
                raw = re.sub(r"<[^>]+>", " ", raw)
                parts.append(html.unescape(raw))
        dst.write_text("\n\n".join(parts), encoding="utf-8")
        return ConverterResult(outputs=[dst])


class TextToEpubConverter(Converter):
    """Wrap plain text into a minimal EPUB."""

    id = "ebooks.text_to_epub"
    display_name = "TXT to EPUB"
    dependencies = ("ebooklib",)
    edges = (ConversionEdge("txt", "epub", 14),)

    def convert_file(self, src, dst, source_format, target_format, **options):
        from ebooklib import epub
        book = epub.EpubBook()
        book.set_identifier("fileepy-" + src.stem)
        book.set_title(src.stem)
        book.set_language("zh")
        text = src.read_text(encoding="utf-8", errors="replace")
        body = "<br/>".join(html.escape(l) for l in text.splitlines())
        chapter = epub.EpubHtml(title=src.stem, file_name="chapter.xhtml", lang="zh")
        chapter.content = f"<html><body><h1>{html.escape(src.stem)}</h1><p>{body}</p></body></html>"
        book.add_item(chapter)
        book.toc = (chapter,)
        book.add_item(epub.EpubNcx())
        book.add_item(epub.EpubNav())
        book.spine = ["nav", chapter]
        epub.write_epub(str(dst), book)
        return ConverterResult(outputs=[dst])
