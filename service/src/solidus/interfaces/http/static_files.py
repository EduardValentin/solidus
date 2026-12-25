import re
from html import escape
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse, Response

SERVICE_SEGMENTS = ("api", "mcp")
INDEX = "index.html"
BASE_TAG = re.compile(r'<base\s+href="/"\s*/?>')


def mount_frontend(app: FastAPI, directory: Path, base_path: str) -> None:
    """Serves the built frontend under the base path; call it after every other route is added."""
    root = directory.resolve()
    tag = f'<base href="{escape(base_path)}/">'
    index = BASE_TAG.sub(lambda _: tag, (root / INDEX).read_text(encoding="utf-8"))

    def serve(path: str = "") -> Response:
        if path.split("/", 1)[0] in SERVICE_SEGMENTS:
            raise HTTPException(status_code=404)
        file = _built_file(root, path)
        if file is None or file == root / INDEX:
            return HTMLResponse(index, headers={"Cache-Control": "no-cache"})
        return FileResponse(file)

    if base_path:
        app.add_api_route(base_path, serve, include_in_schema=False)
    app.add_api_route(f"{base_path}/{{path:path}}", serve, include_in_schema=False)


def _built_file(root: Path, path: str) -> Path | None:
    try:
        file = (root / path).resolve()
        return file if file.is_relative_to(root) and file.is_file() else None
    except (OSError, ValueError):
        return None
