"""Run the browser checks against isolated data on an ephemeral loopback port."""
import os
import secrets
import socket
import subprocess
import tempfile
import threading
import time
from pathlib import Path

import uvicorn
from fastapi.responses import FileResponse
from PIL import Image

from backend.accounts import provision
from backend.api import create_app
from backend.db import ROOT, migrate, open_database


def static(path):
    def serve():
        return FileResponse(ROOT / path)
    return serve


def main():
    with tempfile.TemporaryDirectory(prefix="gallery-browser-") as directory, socket.socket() as sock:
        data = Path(directory)
        engine = open_database(data)
        migrate(engine)
        password = secrets.token_urlsafe(24)
        for role in ("owner", "friend"):
            provision(engine, role, role.title(), role + "@example.test", password)
        engine.dispose()
        image = data / "fixture.png"
        Image.new("RGB", (32, 24), (33, 90, 155)).save(image)
        app = create_app(data)
        for asset in ("index.html", "api.js", "app.js", "styles.css", "theme.json", "assets_uploaded/crimson-scroll-desktop.webp",
                      "assets_uploaded/crimson-scroll-mobile.webp"):
            app.add_api_route("/" if asset == "index.html" else "/" + asset, static(asset), methods=["GET"])
        for font in (ROOT / "fonts").glob("*.woff2"):
            app.add_api_route("/fonts/" + font.name, static("fonts/" + font.name), methods=["GET"])
        sock.bind(("127.0.0.1", 0))
        sock.listen()
        server = uvicorn.Server(uvicorn.Config(app, access_log=False, log_level="warning", proxy_headers=False))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            for _ in range(150):
                if server.started:
                    break
                time.sleep(0.1)
            if not server.started:
                raise RuntimeError("Isolated server did not start")
            env = dict(os.environ, TEST_URL=f"http://127.0.0.1:{sock.getsockname()[1]}",
                       TEST_PASSWORD=password, TEST_IMAGE=str(image))
            subprocess.run(["node", "workflows.mjs"], cwd=Path(__file__).parent, env=env, check=True)
        finally:
            server.should_exit = True
            thread.join(10)


if __name__ == "__main__":
    main()
