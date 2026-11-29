from io import BytesIO

import pytest
from fastapi import HTTPException, Request
from PIL import Image

from backend import images


@pytest.mark.parametrize("source_format", images.FORMATS)
def test_derivatives(source_format):
    stream = BytesIO()
    source = Image.new("RGB", (2600, 1300), "green")
    exif = Image.Exif()
    exif[274] = 6
    exif[315] = "Disposable metadata"
    source.save(stream, source_format, exif=exif)
    output = images.derivatives(stream)
    for variant, size in (("display", 2048), ("thumb", 384)):
        with Image.open(BytesIO(output[variant])) as image:
            assert image.format == "WEBP" and not image.getexif()
            assert max(image.size) == size
            if source_format == "JPEG":
                assert image.height == size


def test_invalid_and_excessive_dimensions(monkeypatch):
    with pytest.raises(HTTPException) as broken:
        images.derivatives(BytesIO(b"not an image"))
    assert broken.value.status_code == 422
    stream = BytesIO()
    Image.new("RGB", (100, 100)).save(stream, "PNG")
    monkeypatch.setattr(images, "MAX_PIXELS", 9999)
    with pytest.raises(HTTPException) as too_large:
        images.derivatives(stream)
    assert too_large.value.status_code == 413


@pytest.mark.anyio
async def test_chunked_upload_limit(monkeypatch):
    monkeypatch.setattr(images, "MAX_BYTES", 5)
    chunks = iter((b"123", b"456"))

    async def receive():
        return {"type": "http.request", "body": next(chunks), "more_body": True}

    request = Request({"type": "http", "headers": []}, receive)
    with pytest.raises(HTTPException) as caught:
        await images.read_upload(request)
    assert caught.value.status_code == 413
