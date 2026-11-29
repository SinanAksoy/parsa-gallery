from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from backend.accounts import provision
from backend.api import create_app
from gallery_support import BASE, PASSWORD, enter


@pytest.fixture
def owner(tmp_path):
    with TestClient(create_app(tmp_path), base_url=BASE) as client:
        provision(client.app.state.engine, "owner", "Owner", "owner@example.test", PASSWORD)
        enter(client, "owner")
        yield client


@pytest.fixture
def photograph():
    out = BytesIO()
    Image.new("RGB", (60, 40), "purple").save(out, "JPEG")
    return out.getvalue()
