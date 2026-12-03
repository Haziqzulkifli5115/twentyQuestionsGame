from pathlib import Path
from urllib.parse import urlsplit

import uvicorn
from fastapi import HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse

LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}
UNSAFE = {"POST", "PUT", "PATCH", "DELETE"}
FALLBACK_PAGES = ("200.html", "index.html")


def host_name(value):
    if not value:
        return ""
    return (urlsplit(f"//{value}").hostname or "").lower()


def origin_name(value):
    return (urlsplit(value).hostname or "").lower() if value else ""


def local_origin(request: Request):
    origin = request.headers.get("origin")
    if origin and origin_name(origin) in LOCAL_HOSTS:
        return origin.rstrip("/")
    return None


def is_local_client(request: Request):
    return bool(request.client) and request.client.host in LOCAL_HOSTS


def protect(app):
    @app.middleware("http")
    async def local_only(request: Request, call_next):
        if host_name(request.headers.get("host")) not in LOCAL_HOSTS:
            return JSONResponse({"detail": "This game only answers this computer."}, status_code=400)
        if request.method in UNSAFE:
            origin = request.headers.get("origin")
            if origin is not None and origin_name(origin) not in LOCAL_HOSTS:
                return JSONResponse({"detail": "Requests from other websites are refused."}, status_code=403)
            if request.headers.get("sec-fetch-site") == "cross-site":
                return JSONResponse({"detail": "Requests from other websites are refused."}, status_code=403)
        return await call_next(request)


def serve_page(app, directory):
    root = Path(directory).resolve()

    @app.get("/{path:path}", include_in_schema=False)
    def page(path: str):
        if path == "api" or path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Not found.")
        wanted = (root / path).resolve()
        if path and wanted.is_relative_to(root) and wanted.is_file():
            return FileResponse(wanted)
        for name in FALLBACK_PAGES:
            if (root / name).is_file():
                return FileResponse(root / name, headers={"Cache-Control": "no-store"})
        raise HTTPException(status_code=404, detail="The game page is missing.")


def run(app, port):
    print(f"Twenty Questions API on http://127.0.0.1:{port}")
    uvicorn.run(app, host="127.0.0.1", port=port)
