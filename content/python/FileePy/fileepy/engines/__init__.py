"""Conversion engines, grouped by domain (mirrors Filee.Engines)."""
from __future__ import annotations

from ..core.pipeline import register_converter
from ..core.converter import Converter

_LOADED = False


def _register(cls: type[Converter]) -> None:
    try:
        register_converter(cls())
    except Exception as exc:  # an engine must never break import of the rest
        import sys
        print(f"fileepy: failed to load {cls.__name__}: {exc}", file=sys.stderr)


def load_all() -> None:
    """Instantiate and register every built-in converter exactly once."""
    global _LOADED
    if _LOADED:
        return
    _LOADED = True

    from . import images, pdf, documents, data, subtitles, ebooks, media, archives, misc
    for module in (images, pdf, documents, data, subtitles, ebooks, media, archives, misc):
        for name in dir(module):
            obj = getattr(module, name)
            if (isinstance(obj, type) and issubclass(obj, Converter)
                    and obj is not Converter and obj.__module__ == module.__name__):
                _register(obj)
