"""Audio/video converters via FFmpeg, translated in spirit from Filee.Engines.Media.

These are thin, safe subprocess wrappers: no shell, explicit arguments,
timeout and cancellation-friendly. FFmpeg is an optional external tool.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

from ..core.converter import Converter, ConverterResult
from ..core.registry import ConversionEdge

_VIDEO = ("mp4", "mov", "mkv", "webm", "avi", "wmv", "flv", "mpeg", "ts", "3gp", "ogv", "vob")
_AUDIO = ("mp3", "m4a", "aac", "wav", "flac", "ogg", "opus", "wma", "aiff", "amr", "ape", "wv")


class VideoConverter(Converter):
    """Transcode and remux video formats."""

    id = "ffmpeg.video"
    display_name = "Video converter (FFmpeg)"
    tools = ("ffmpeg",)
    timeout = 3600

    def __init__(self):
        self.edges = tuple(ConversionEdge(s, t, 12)
                           for s in _VIDEO for t in _VIDEO if s != t)

    def convert_file(self, src, dst, source_format, target_format, **options):
        cmd = ["ffmpeg", "-y", "-i", str(src)]
        if options.get("video_codec"):
            cmd += ["-c:v", options["video_codec"]]
        if options.get("audio_codec"):
            cmd += ["-c:a", options["audio_codec"]]
        if options.get("scale"):
            cmd += ["-vf", f"scale={options['scale']}"]
        cmd.append(str(dst))
        subprocess.run(cmd, check=True, capture_output=True, timeout=self.timeout)
        return ConverterResult(outputs=[dst])


class AudioConverter(Converter):
    """Transcode audio formats."""

    id = "ffmpeg.audio"
    display_name = "Audio converter (FFmpeg)"
    tools = ("ffmpeg",)

    def __init__(self):
        self.edges = tuple(ConversionEdge(s, t, 10)
                           for s in _AUDIO for t in _AUDIO if s != t)

    def convert_file(self, src, dst, source_format, target_format, **options):
        cmd = ["ffmpeg", "-y", "-i", str(src)]
        if options.get("bitrate"):
            cmd += ["-b:a", str(options["bitrate"])]
        cmd.append(str(dst))
        subprocess.run(cmd, check=True, capture_output=True, timeout=1800)
        return ConverterResult(outputs=[dst])


class AudioExtractConverter(Converter):
    """Extract the audio track of a video into an audio file."""

    id = "ffmpeg.extract_audio"
    display_name = "Extract audio track"
    tools = ("ffmpeg",)
    direct_only = True

    def __init__(self):
        self.edges = tuple(ConversionEdge(v, a, 10)
                           for v in _VIDEO for a in _AUDIO)

    def convert_file(self, src, dst, source_format, target_format, **options):
        cmd = ["ffmpeg", "-y", "-i", str(src), "-vn", "-c:a",
               {"mp3": "libmp3lame", "m4a": "aac", "wav": "pcm_s16le",
                "flac": "flac", "ogg": "libvorbis"}.get(target_format, "copy"),
               str(dst)]
        subprocess.run(cmd, check=True, capture_output=True, timeout=1800)
        return ConverterResult(outputs=[dst])


class VideoToGifConverter(Converter):
    """Create an animated GIF from a video (12 fps, 480px — Filee's default preset)."""

    id = "ffmpeg.to_gif"
    display_name = "Video to GIF"
    tools = ("ffmpeg",)
    direct_only = True

    def __init__(self):
        self.edges = tuple(ConversionEdge(v, "gif", 14) for v in _VIDEO)

    def convert_file(self, src, dst, source_format, target_format, **options):
        fps = options.get("fps", 12)
        width = options.get("width", 480)
        vf = f"fps={fps},scale={width}:-1:flags=lanczos"
        subprocess.run(["ffmpeg", "-y", "-i", str(src), "-vf", vf, str(dst)],
                       check=True, capture_output=True, timeout=1800)
        return ConverterResult(outputs=[dst])
