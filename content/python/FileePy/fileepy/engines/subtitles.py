"""Subtitle converters translated in spirit from Filee.Engines.Subtitles."""
from __future__ import annotations

from ..core.converter import Converter, ConverterResult
from ..core.registry import ConversionEdge


class SubtitleConverter(Converter):
    """Convert between SRT / ASS / WebVTT and other pysubs2-supported subtitles."""

    id = "subtitles.convert"
    display_name = "Subtitle converter"
    dependencies = ("pysubs2",)

    def __init__(self):
        fmts = ("srt", "ass", "vtt", "smi", "json")
        self.edges = tuple(ConversionEdge(s, t, 8)
                           for s in fmts for t in fmts if s != t)

    def convert_file(self, src, dst, source_format, target_format, **options):
        import pysubs2
        subs = pysubs2.load(str(src), format_=source_format)
        subs.save(str(dst), format_=target_format)
        return ConverterResult(outputs=[dst])


class VideoToSubtitleConverter(Converter):
    """Extract embedded subtitle tracks to a standalone file via FFmpeg."""

    id = "subtitles.extract"
    display_name = "Extract subtitle track"
    tools = ("ffmpeg",)
    direct_only = True

    def __init__(self):
        self.edges = tuple(ConversionEdge(s, "srt", 14)
                           for s in ("mp4", "mkv", "mov", "webm", "ts"))

    def convert_file(self, src, dst, source_format, target_format, **options):
        import subprocess
        track = options.get("track", 0)
        cmd = ["ffmpeg", "-y", "-i", str(src), "-map", f"0:s:{track}",
               "-c:s", "srt", str(dst)]
        subprocess.run(cmd, check=True, capture_output=True)
        return ConverterResult(outputs=[dst])
