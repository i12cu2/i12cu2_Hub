"""Format registry and format metadata.

Translated/adapted from Filee.Core.Formats.FormatRegistry and FormatFields.
Formats are identified by a lower-case id (the usual file extension). Each
format belongs to one FormatCategory and has aliases (alternative spellings).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, Iterable, List, Optional, Set


class FormatCategory(str, Enum):
    IMAGE = "image"
    VECTOR = "vector"
    PDF = "pdf"
    DOCUMENT = "document"
    SPREADSHEET = "spreadsheet"
    PRESENTATION = "presentation"
    TEXT = "text"
    EBOOK = "ebook"
    VIDEO = "video"
    AUDIO = "audio"
    SUBTITLE = "subtitle"
    DATA = "data"
    ARCHIVE = "archive"
    FONT = "font"
    CAD = "cad"
    GEO = "geo"
    MODEL3D = "model3d"
    CAD_GEO = "cad_geo"
    HWP = "hwp"
    OFD = "ofd"
    XPS = "xps"
    RAW = "raw"
    MEDICAL = "medical"
    EXECUTABLE = "executable"
    OTHER = "other"


@dataclass(frozen=True)
class Format:
    """A file format known to FileePy.

    id        canonical id, e.g. "png"
    name      display name, e.g. "PNG"
    category  category for grouping and toolbar profiles
    aliases   alternative extensions/spellings (lower-case, no dot)
    """
    id: str
    name: str
    category: FormatCategory
    aliases: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "id", self.id.lower().lstrip("."))
        object.__setattr__(self, "name", self.name.upper() if len(self.name) <= 5 else self.name)
        object.__setattr__(self, "aliases", tuple(a.lower().lstrip(".") for a in self.aliases))

    def matches(self, ext: str) -> bool:
        e = ext.lower().lstrip(".")
        return e == self.id or e in self.aliases


@dataclass(frozen=True)
class ConversionEdge:
    """A directed conversion capability from one format to another.

    cost: relative cost; the route planner prefers lower-cost paths.
    direct_only: this edge may not be used as an intermediate hop.
    """
    source: str
    target: str
    cost: int = 10
    direct_only: bool = False


class FormatRegistry:
    """Holds all known formats and conversion edges."""

    def __init__(self) -> None:
        self._formats: Dict[str, Format] = {}
        self._by_alias: Dict[str, str] = {}
        self._edges: List[ConversionEdge] = []
        self._converter_count: Dict[str, int] = {}

    # -- formats ---------------------------------------------------------
    def register(self, fmt: Format) -> Format:
        self._formats[fmt.id] = fmt
        for key in (fmt.id, *fmt.aliases):
            self._by_alias[key] = fmt.id
        return fmt

    def new(self, id_: str, name: str, category: FormatCategory,
            aliases: Iterable[str] = ()) -> Format:
        return self.register(Format(id_, name, category, tuple(aliases)))

    def get(self, key: str) -> Optional[Format]:
        key = key.lower().lstrip(".")
        fid = self._by_alias.get(key, key)
        return self._formats.get(fid)

    def require(self, key: str) -> Format:
        fmt = self.get(key)
        if fmt is None:
            raise KeyError(f"Unknown format: {key}")
        return fmt

    def all(self) -> List[Format]:
        return list(self._formats.values())

    def by_category(self, category: FormatCategory) -> List[Format]:
        return [f for f in self._formats.values() if f.category == category]

    # -- edges -----------------------------------------------------------
    def add_edge(self, edge: ConversionEdge) -> None:
        self._edges.append(edge)

    def edges_from(self, fmt_id: str) -> List[ConversionEdge]:
        fid = self.get(fmt_id)
        fid = fid.id if fid else fmt_id
        return [e for e in self._edges if e.source == fid]

    def all_edges(self) -> List[ConversionEdge]:
        return list(self._edges)

    def note_converter(self, converter_id: str) -> None:
        self._converter_count[converter_id] = self._converter_count.get(converter_id, 0) + 1

    def stats(self) -> dict:
        return {
            "formats": len(self._formats),
            "aliases": len(self._by_alias),
            "edges": len(self._edges),
            "converters": len(self._converter_count),
        }


# A single process-wide registry, mirroring Filee's global FormatRegistry.Known.
registry = FormatRegistry()

# -- Built-in format catalogue (subset of Filee's 270+ formats) ----------
# Images
_IMAGES = [
    ("jpg", "JPG", ("jpeg",)), ("png", "PNG", ()), ("webp", "WEBP", ()),
    ("bmp", "BMP", ()), ("tiff", "TIFF", ("tif",)), ("gif", "GIF", ()),
    ("ico", "ICO", ()), ("icns", "ICNS", ()), ("avif", "AVIF", ()),
    ("psd", "PSD", ("psb",)), ("tga", "TGA", ()), ("ppm", "PPM", ()),
    ("heic", "HEIC", ()), ("qoi", "QOI", ()), ("dds", "DDS", ()),
    ("pcx", "PCX", ()), ("jxl", "JPEG XL", ("jpegxl",)), ("jp2", "JPEG 2000", ()),
    ("apng", "APNG", ()), ("mng", "MNG", ()), ("cur", "CUR", ()),
    ("exr", "OpenEXR", ()), ("hdr", "HDR", ()), ("fits", "FITS", ()),
    ("dicom", "DICOM", ("dcm",)), ("xcf", "GIMP XCF", ()), ("pdn", "Paint.NET", ()),
]
# Camera RAW
_RAW = [
    ("cr2", "CR2", ()), ("cr3", "CR3", ()), ("nef", "NEF", ()),
    ("arw", "ARW", ()), ("dng", "DNG", ()),
]
# Vector
_VECTOR = [
    ("svg", "SVG", ("svgz",)), ("svgz", "SVGZ", ()), ("emf", "EMF", ()),
    ("wmf", "WMF", ()), ("ai", "AI", ("ait",)), ("eps", "EPS", ()),
    ("ps", "PS", ()), ("dxf", "DXF", ()), ("dwg", "DWG", ()),
]
# PDF
_PDF = [("pdf", "PDF", ()), ("pdfa", "PDF/A", ())]
# Documents
_DOCUMENT = [
    ("docx", "DOCX", ("docm", "dotx")), ("doc", "DOC", ()),
    ("odt", "ODT", ("fodt", "ott")), ("rtf", "RTF", ()),
    ("wps", "WPS", ()), ("pages", "Pages", ()), ("hwp", "HWP", ()),
    ("hwpx", "HWPX", ()), ("ofd", "OFD", ()), ("xps", "XPS", ("oxps",)),
    ("eml", "EML", ()), ("msg", "MSG", ()), ("pst", "PST", ()),
]
# Spreadsheets
_SPREADSHEET = [
    ("xlsx", "XLSX", ("xlsm", "xltx")), ("xls", "XLS", ("xlt",)),
    ("xlsb", "XLSB", ()), ("ods", "ODS", ("ots", "fods")),
    ("csv", "CSV", ("tsv",)), ("json", "JSON", ("jsonl",)),
]
# Presentations
_PRESENTATION = [
    ("pptx", "PPTX", ("pptm", "potx", "ppsx")), ("ppt", "PPT", ()),
    ("odp", "ODP", ("otp", "fodp")),
]
# Text / markup
_TEXT = [
    ("txt", "TXT", ("log",)), ("md", "Markdown", ("markdown",)),
    ("html", "HTML", ("htm",)), ("htm", "HTML", ()),
    ("mhtml", "MHTML", ("mht",)), ("rst", "reStructuredText", ()),
    ("latex", "LaTeX", ("tex",)), ("org", "Org", ()),
    ("asciidoc", "AsciiDoc", ("adoc",)), ("typst", "Typst", ()),
    ("ipynb", "Jupyter", ()), ("xml", "XML", ()), ("yaml", "YAML", ("yml",)),
    ("toml", "TOML", ()),
]
# E-books
_EBOOK = [
    ("epub", "EPUB", ("kepub",)), ("mobi", "MOBI", ()),
    ("azw3", "AZW3", ("azw",)), ("fb2", "FB2", ()),
    ("cbz", "CBZ", ()), ("cbr", "CBR", ()), ("cb7", "CB7", ()),
    ("chm", "CHM", ()), ("lit", "LIT", ()), ("lrf", "LRF", ()),
]
# Video
_VIDEO = [
    ("mp4", "MP4", ("m4v",)), ("mov", "MOV", ()), ("mkv", "MKV", ()),
    ("webm", "WEBM", ()), ("avi", "AVI", ()), ("wmv", "WMV", ()),
    ("flv", "FLV", ()), ("mpeg", "MPEG", ("mpg",)), ("ts", "TS", ("m2ts",)),
    ("3gp", "3GP", ()), ("ogv", "OGV", ()), ("vob", "VOB", ()),
    ("m3u8", "HLS", ()), ("gifv", "GIFV", ()),
]
# Audio
_AUDIO = [
    ("mp3", "MP3", ()), ("m4a", "M4A", ()), ("aac", "AAC", ()),
    ("wav", "WAV", ()), ("flac", "FLAC", ()), ("ogg", "OGG", ("oga",)),
    ("opus", "OPUS", ()), ("wma", "WMA", ()), ("aiff", "AIFF", ("aif",)),
    ("amr", "AMR", ()), ("ape", "APE", ()), ("wv", "WavPack", ()),
    ("tta", "TTA", ()), ("dsf", "DSD", ("dff",)), ("mid", "MIDI", ("midi",)),
]
# Subtitles
_SUBTITLE = [
    ("srt", "SRT", ()), ("ass", "ASS", ("ssa",)), ("vtt", "WebVTT", ("webvtt",)),
    ("smi", "SAMI", ()), ("lrc", "LRC", ()), ("ttml", "TTML", ()),
]
# Archives
_ARCHIVE = [
    ("zip", "ZIP", ()), ("7z", "7Z", ()), ("rar", "RAR", ()),
    ("tar", "TAR", ()), ("gz", "GZ", ("tgz", "tar.gz")),
    ("bz2", "BZ2", ("tar.bz2",)), ("xz", "XZ", ("tar.xz",)),
    ("zst", "ZST", ("tar.zst",)), ("iso", "ISO", ()), ("cab", "CAB", ()),
]
# Data
_DATA = [
    ("vcard", "vCard", ("vcf",)), ("ics", "iCalendar", ("ical",)),
    ("gpl", "GPL palette", ()), ("act", "Adobe Color Table", ()),
    ("fasta", "FASTA", ()), ("nexus", "NEXUS", ()), ("phylip", "PHYLIP", ()),
]
# Fonts
_FONT = [
    ("ttf", "TTF", ()), ("otf", "OTF", ()), ("woff", "WOFF", ()),
    ("woff2", "WOFF2", ()), ("eot", "EOT", ()), ("fon", "FON", ()),
]
# CAD / 3D / Geo
_CAD = [("gcode", "G-code", ("gco", "ngc")), ("gerber", "Gerber", ("gbr", "gtl", "gbl"))]
_GEO = [
    ("shp", "Shapefile", ()), ("geojson", "GeoJSON", ()), ("kml", "KML", ("kmz",)),
    ("gpx", "GPX", ()), ("osm", "OSM", ()), ("gpkg", "GeoPackage", ()),
]
_MODEL3D = [
    ("glb", "GLB", ()), ("gltf", "glTF", ()), ("stl", "STL", ()),
    ("obj", "OBJ", ("mtl",)), ("3mf", "3MF", ()), ("ply", "PLY", ()),
    ("fbx", "FBX", ()), ("3ds", "3DS", ()),
]

for _cat, _items in [
    (FormatCategory.IMAGE, _IMAGES),
    (FormatCategory.RAW, _RAW),
    (FormatCategory.VECTOR, _VECTOR),
    (FormatCategory.PDF, _PDF),
    (FormatCategory.DOCUMENT, _DOCUMENT),
    (FormatCategory.SPREADSHEET, _SPREADSHEET),
    (FormatCategory.PRESENTATION, _PRESENTATION),
    (FormatCategory.TEXT, _TEXT),
    (FormatCategory.EBOOK, _EBOOK),
    (FormatCategory.VIDEO, _VIDEO),
    (FormatCategory.AUDIO, _AUDIO),
    (FormatCategory.SUBTITLE, _SUBTITLE),
    (FormatCategory.ARCHIVE, _ARCHIVE),
    (FormatCategory.DATA, _DATA),
    (FormatCategory.FONT, _FONT),
    (FormatCategory.CAD, _CAD),
    (FormatCategory.GEO, _GEO),
    (FormatCategory.MODEL3D, _MODEL3D),
]:
    for _id, _name, _aliases in _items:
        registry.new(_id, _name, _cat, _aliases)
