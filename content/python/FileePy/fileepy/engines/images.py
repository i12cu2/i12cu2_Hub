"""Image converters (Pillow-based), translated in spirit from Filee.Engines.Magick.

Pillow reads/writes a large share of Filee's raster formats. Where Pillow
cannot write a target (e.g. HEIC), the converter reports a clear
MissingDependency rather than silently producing the wrong thing.
"""
from __future__ import annotations

from pathlib import Path

from ..core.converter import Converter, ConverterResult
from ..core.registry import ConversionEdge

# Formats Pillow can both read and write (best case).
_RW = [
    "jpg", "png", "webp", "bmp", "tiff", "gif", "ico", "ppm",
    "tga", "pcx", "dds", "jp2", "apng",
]
# Formats Pillow can read but generally not write.
_READ_ONLY = ["psd", "heic", "exr", "hdr", "fits", "dicom", "xcf", "pdn",
              "qoi", "jxl", "cur", "avif", "mng", "icns"]


class PillowImageConverter(Converter):
    """Convert between raster image formats using Pillow."""

    id = "pillow.image"
    display_name = "Pillow image converter"
    dependencies = ("Pillow",)

    def __init__(self) -> None:
        sources = _RW + _READ_ONLY
        self.edges = tuple(
            ConversionEdge(s, t, 10)
            for s in sources for t in _RW if s != t
        )

    def convert_file(self, src, dst, source_format, target_format, **options):
        from PIL import Image, ImageOps
        with Image.open(src) as im:
            im = ImageOps.exif_transpose(im)
            mode = im.mode
            # JPEG cannot store alpha.
            if target_format in ("jpg", "jpeg") and mode in ("RGBA", "LA", "P"):
                im = im.convert("RGB")
            save_kwargs = {}
            if target_format in ("jpg", "jpeg"):
                save_kwargs["quality"] = options.get("quality", 90)
            if target_format == "webp":
                save_kwargs["quality"] = options.get("quality", 90)
            if target_format == "png":
                save_kwargs["optimize"] = True
            im.save(dst, format=_pil_format(target_format), **save_kwargs)
        return ConverterResult(outputs=[dst])


def _pil_format(fmt: str) -> str:
    special = {"jpg": "JPEG", "jpeg": "JPEG", "tif": "TIFF", "tiff": "TIFF",
               "webp": "WEBP", "bmp": "BMP", "png": "PNG", "gif": "GIF",
               "ico": "ICO", "ppm": "PPM", "tga": "TGA", "pcx": "PCX",
               "dds": "DDS", "jp2": "JPEG2000", "apng": "PNG"}
    return special.get(fmt.lower(), fmt.upper())


class ImageResizeConverter(Converter):
    """Resize an image by width/height/scale (a Filee 'tool' as a conversion)."""

    id = "pillow.resize"
    display_name = "Image resize"
    dependencies = ("Pillow",)
    direct_only = True

    def __init__(self) -> None:
        self.edges = tuple(ConversionEdge(s, s, 5) for s in _RW + _READ_ONLY)

    def convert_file(self, src, dst, source_format, target_format, **options):
        from PIL import Image, ImageOps
        width = options.get("width")
        height = options.get("height")
        scale = options.get("scale")
        with Image.open(src) as im:
            im = ImageOps.exif_transpose(im)
            w, h = im.size
            if scale:
                size = (max(1, int(w * scale)), max(1, int(h * scale)))
            elif width and height:
                size = (int(width), int(height))
            elif width:
                size = (int(width), max(1, int(h * width / w)))
            elif height:
                size = (max(1, int(w * height / h)), int(height))
            else:
                size = (w, h)
            im = im.resize(size, Image.LANCZOS)
            im.save(dst, format=_pil_format(target_format))
        return ConverterResult(outputs=[dst])


class ImageGrayscaleConverter(Converter):
    """Convert an image to grayscale."""

    id = "pillow.grayscale"
    display_name = "Image grayscale"
    dependencies = ("Pillow",)
    direct_only = True

    def __init__(self) -> None:
        self.edges = tuple(ConversionEdge(s, s, 4) for s in _RW + _READ_ONLY)

    def convert_file(self, src, dst, source_format, target_format, **options):
        from PIL import Image, ImageOps
        with Image.open(src) as im:
            im = ImageOps.exif_transpose(im).convert("L")
            im.save(dst, format=_pil_format(target_format))
        return ConverterResult(outputs=[dst])


class ImageToPdfConverter(Converter):
    """Wrap one or more raster images into a PDF."""

    id = "pillow.to_pdf"
    display_name = "Images to PDF"
    dependencies = ("Pillow",)
    direct_only = True

    def __init__(self) -> None:
        self.edges = tuple(ConversionEdge(s, "pdf", 12)
                           for s in _RW + _READ_ONLY)

    def convert_file(self, src, dst, source_format, target_format, **options):
        from PIL import Image, ImageOps
        paths = options.get("inputs") or [src]
        images = []
        for p in paths:
            with Image.open(p) as im:
                im = ImageOps.exif_transpose(im)
                images.append(im.convert("RGB"))
        images[0].save(dst, "PDF", save_all=True, append_images=images[1:])
        return ConverterResult(outputs=[dst])
