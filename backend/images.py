"""Read bounded photograph uploads and produce metadata-free WebP derivatives."""
from io import BytesIO

from fastapi import HTTPException, Request
from PIL import Image, ImageOps

MAX_BYTES = 18 * 1024 * 1024
MAX_PIXELS = 32_000_000
MAX_SIDE = 16_384
FORMATS = ("JPEG", "PNG", "WEBP", "AVIF")


async def read_upload(request: Request):
    length = request.headers.get("content-length")
    if length is not None and (
        not length.isascii() or not length.isdecimal() or len(length) > 10 or int(length) > MAX_BYTES
    ):
        raise HTTPException(413, "Photograph exceeds the upload limit")
    stream = BytesIO()
    async for chunk in request.stream():
        if stream.tell() + len(chunk) > MAX_BYTES:
            raise HTTPException(413, "Photograph exceeds the upload limit")
        stream.write(chunk)
    stream.seek(0)
    return stream


def derivatives(stream):
    try:
        with Image.open(stream, formats=FORMATS) as image:
            if max(image.size) > MAX_SIDE or image.width * image.height > MAX_PIXELS:
                raise HTTPException(413, "Photograph dimensions exceed the limit")
            if getattr(image, "is_animated", False):
                raise HTTPException(422, "Choose a still photograph")
            image.verify()
        stream.seek(0)
        with Image.open(stream, formats=FORMATS) as image:
            image.thumbnail((2048, 2048), Image.Resampling.LANCZOS)
            oriented = ImageOps.exif_transpose(image)
            pixels = oriented.convert("RGBA" if oriented.has_transparency_data else "RGB")
        pixels.info.clear()
        result = {}
        for variant, size in (("display", 2048), ("thumb", 384)):
            pixels.thumbnail((size, size), Image.Resampling.LANCZOS)
            encoded = BytesIO()
            pixels.save(encoded, format="WEBP", quality=85)
            result[variant] = encoded.getvalue()
        return result
    except Image.DecompressionBombError:
        raise HTTPException(413, "Photograph dimensions exceed the limit") from None
    except (OSError, ValueError, SyntaxError, EOFError):
        raise HTTPException(422, "Invalid photograph") from None
