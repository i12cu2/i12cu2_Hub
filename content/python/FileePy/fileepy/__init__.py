"""FileePy - a Python re-implementation of Filee's format-conversion model.

Public API
----------
registry : global format/converter registries
routing  : Dijkstra route planner over converter edges
pipeline : ConversionJob / run a conversion
"""
from .core.registry import registry, Format, FormatCategory, ConversionEdge
from .core.converter import Converter, ConverterResult
from .core.routing import RoutePlanner
from .core.pipeline import convert, ConversionJob, JobState

__version__ = "0.1.0"
__all__ = [
    "registry", "Format", "FormatCategory", "ConversionEdge",
    "Converter", "ConverterResult", "RoutePlanner",
    "convert", "ConversionJob", "JobState",
]
