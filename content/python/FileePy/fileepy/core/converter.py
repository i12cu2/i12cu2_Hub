"""Converter abstraction translated/adapted from Filee.Core.Conversion.IConverter.

Every converter declares a set of directed edges (source format -> target
format). The registry's route planner can chain converters to bridge a
source and target that no single converter connects directly.
"""
from __future__ import annotations

import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Optional

from .errors import MissingDependency
from .registry import ConversionEdge, registry


@dataclass
class ConverterResult:
    """Output of a single conversion step."""
    outputs: List[Path] = field(default_factory=list)
    skipped: bool = False
    detail: str = ""


class Converter:
    """Base class for all converters.

    Subclasses set ``id``, ``display_name``, ``edges`` and optionally
    ``dependencies`` (pip packages) and ``tools`` (external executables),
    then implement :meth:`convert_file`.
    """

    id: str = "base"
    display_name: str = "Base converter"
    max_parallelism: int = 0  # 0 = one per CPU; 1 = not thread-safe
    edges: Iterable[ConversionEdge] = ()
    dependencies: Iterable[str] = ()   # pip package names
    tools: Iterable[str] = ()          # external executables on PATH
    direct_only: bool = False

    # PyPI distribution name -> Python import name. Add entries as needed.
    _IMPORT_NAMES = {
        "pillow": "PIL",
        "python-docx": "docx",
        "python-pptx": "pptx",
        "pymupdf": "fitz",
        "fonttools": "fontTools",
        "pyyaml": "yaml",
        "xlsxwriter": "xlsxwriter",
        "py7zr": "py7zr",
        "rarfile": "rarfile",
        "pytesseract": "pytesseract",
        "easyocr": "easyocr",
        "pysrt": "pysrt",
        "pysubs2": "pysubs2",
        "ebooklib": "ebooklib",
        "pypdf": "pypdf",
        "reportlab": "reportlab",
        "pdfplumber": "pdfplumber",
        "pandas": "pandas",
        "pyvips": "pyvips",
        "wand": "wand",
    }

    @classmethod
    def _import_name(cls, package: str) -> str:
        base = package.split(";")[0].strip()
        base = base.split(">=")[0].split("<")[0].split("==")[0].strip()
        return cls._IMPORT_NAMES.get(base.lower(), base.replace("-", "_"))

    # -- registration ----------------------------------------------------
    def register(self) -> "Converter":
        edges = []
        for e in self.edges:
            eff = ConversionEdge(e.source, e.target, e.cost,
                                 e.direct_only or self.direct_only)
            registry.add_edge(eff)
            edges.append(eff)
        registry.note_converter(self.id)
        return self

    # -- capability checks ----------------------------------------------
    def status(self) -> tuple[bool, str]:
        """Return (available, reason)."""
        missing_pip = []
        for pkg in self.dependencies:
            try:
                __import__(self._import_name(pkg))
            except ImportError:
                missing_pip.append(pkg)
        if missing_pip:
            return False, f"pip install {' '.join(missing_pip)}"
        for tool in self.tools:
            if shutil.which(tool) is None:
                return False, f"external tool not on PATH: {tool}"
        return True, ""

    def require(self) -> None:
        ok, reason = self.status()
        if not ok:
            raise MissingDependency(self.id, reason)

    # -- conversion ------------------------------------------------------
    def convert_file(
        self,
        src: Path,
        dst: Path,
        source_format: str,
        target_format: str,
        **options,
    ) -> ConverterResult:
        raise NotImplementedError(f"{self.id} must implement convert_file()")

    def supports(self, source: str, target: str) -> bool:
        s = registry.get(source)
        t = registry.get(target)
        s_id = s.id if s else source.lower().lstrip(".")
        t_id = t.id if t else target.lower().lstrip(".")
        return any(e.source == s_id and e.target == t_id for e in self.edges)

    def __repr__(self) -> str:
        return f"<Converter {self.id}>"
