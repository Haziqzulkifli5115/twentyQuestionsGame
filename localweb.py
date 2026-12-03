from pathlib import Path
from urllib.parse import urlsplit

import uvicorn
from fastapi import Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

HERE = Path(__file__).resolve().parent
LOCAL_HOSTS = {"127.0.0.1", "localhost"}
UNSAFE = {"POST", "PUT", "PATCH", "DELETE"}


def host_name(value):
    if not value:
        return ""
    return (urlsplit(f"//{value}").hostname or "").lower()


def origin_name(value):
    return (urlsplit(value).hostname or "").lower() if value else ""


def protect(app):
    @app.middleware("http")
    async def local_only(request: Request, call_next):
        if host_name(request.headers.get("host")) not in LOCAL_HOSTS:
            return JSONResponse({"detail": "This page only answers this computer."}, status_code=400)
        if request.method in UNSAFE:
            origin = request.headers.get("origin")
            if origin is not None and origin_name(origin) not in LOCAL_HOSTS:
                return JSONResponse({"detail": "Requests from other websites are refused."}, status_code=403)
            if request.headers.get("sec-fetch-site") == "cross-site":
                return JSONResponse({"detail": "Requests from other websites are refused."}, status_code=403)
        return await call_next(request)


def serve_page(app):
    app.mount("/", StaticFiles(directory=HERE / "static", html=True), name="static")


def run(app, port):
    print(f"Open http://127.0.0.1:{port}")
    uvicorn.run(app, host="127.0.0.1", port=port)
