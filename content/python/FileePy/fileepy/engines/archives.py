"""Archive converters translated in spirit from Filee.Engines.Archives."""
from __future__ import annotations

import tarfile
import zipfile
from pathlib import Path

from ..core.converter import Converter, ConverterResult
from ..core.errors import UnsupportedConversion
from ..core.registry import ConversionEdge

EXTRACTABLE = ("zip", "tar", "gz", "bz2", "xz", "zst", "7z", "rar")


class ArchiveExtractConverter(Converter):
    """Extract an archive into a directory."""

    id = "archives.extract"
    display_name = "Archive extract"
    direct_only = True

    def __init__(self):
        # Target is a directory; represented with the pseudo-format 'dir'.
        self.edges = tuple(ConversionEdge(s, "dir", 10) for s in EXTRACTABLE)

    def convert_file(self, src, dst, source_format, target_format, **options):
        dst.mkdir(parents=True, exist_ok=True)
        if source_format == "zip":
            with zipfile.ZipFile(src) as zf:
                _safe_extract_zip(zf, dst)
        elif source_format in ("tar", "gz", "bz2", "xz", "zst"):
            mode = "r:" + {"gz": "gz", "bz2": "bz2", "xz": "xz",
                           "zst": "xz", "tar": ""}[source_format]
            with tarfile.open(src, mode or "r") as tf:
                _safe_extract_tar(tf, dst)
        elif source_format == "7z":
            import py7zr
            with py7zr.SevenZipFile(src, "r") as zf:
                zf.extractall(dst)
        elif source_format == "rar":
            import rarfile
            with rarfile.RarFile(src) as rf:
                rf.extractall(dst)
        else:
            raise UnsupportedConversion(f"Cannot extract {source_format}")
        return ConverterResult(outputs=[dst])


class ArchiveZipConverter(Converter):
    """Pack files/folders into a ZIP."""

    id = "archives.to_zip"
    display_name = "Files to ZIP"
    direct_only = True

    def __init__(self):
        self.edges = (ConversionEdge("dir", "zip", 10),)

    def convert_file(self, src, dst, source_format, target_format, **options):
        inputs = options.get("inputs") or [src]
        with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as zf:
            for item in inputs:
                p = Path(item)
                if p.is_dir():
                    for f in p.rglob("*"):
                        if f.is_file():
                            zf.write(f, f.relative_to(p.parent))
                else:
                    zf.write(p, p.name)
        return ConverterResult(outputs=[dst])


def _safe_extract_zip(zf: zipfile.ZipFile, dst: Path) -> None:
    for member in zf.namelist():
        target = (dst / member).resolve()
        if not str(target).startswith(str(dst.resolve())):
            raise UnsupportedConversion(f"Unsafe path in archive: {member}")
    zf.extractall(dst)


def _safe_extract_tar(tf: tarfile.TarFile, dst: Path) -> None:
    root = dst.resolve()
    for member in tf.getmembers():
        target = (dst / member.name).resolve()
        if not str(target).startswith(str(root)):
            raise UnsupportedConversion(f"Unsafe path in archive: {member.name}")
    tf.extractall(dst)
