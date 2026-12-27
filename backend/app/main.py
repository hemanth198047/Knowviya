import logging
from contextlib import asynccontextmanager
from threading import Thread

from alembic import command
from alembic.config import Config
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy import select

from .config import ROOT, get_settings
from .db import session_factory
from .models import Document
from .routes import auth, documents, learning, notes, quizzes, tutor

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
CSP = (
    "default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: blob:; font-src 'self' data:; worker-src 'self' blob:; "
    "object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
)


def migrate() -> None:
    config = Config()
    config.set_main_option("script_location", str(ROOT / "backend" / "migrations"))
    command.upgrade(config, "head")


@asynccontextmanager
async def lifespan(_: FastAPI):
    get_settings().data_dir.mkdir(parents=True, exist_ok=True)
    migrate()
    with session_factory()() as db:  # resume work interrupted by a restart
        stuck = list(db.scalars(select(Document.id).where(Document.status == "processing")))
    if stuck:
        Thread(target=lambda: [documents.process(i) for i in stuck], daemon=True).start()
    yield


def create_app() -> FastAPI:
    app = FastAPI(title=get_settings().app_name, lifespan=lifespan, docs_url="/api/docs", openapi_url="/api/openapi.json")

    @app.middleware("http")
    async def guard(request: Request, call_next):
        # A custom header cannot be set cross-site without CORS, which is not enabled (CSRF defence).
        unsafe = request.method not in ("GET", "HEAD", "OPTIONS")
        if unsafe and request.url.path.startswith("/api/") and request.headers.get("x-knowviya") != "1":
            return JSONResponse({"detail": "Missing request header."}, 403)
        length = request.headers.get("content-length", "")
        if length.isdigit() and int(length) > (get_settings().max_upload_mb + 1) * 1024 * 1024:
            return JSONResponse({"detail": "File is too large."}, 413)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        if not request.url.path.startswith("/api/"):
            response.headers["Content-Security-Policy"] = CSP
        return response

    for module in (auth, documents, tutor, quizzes, notes, learning):
        app.include_router(module.router)

    web = ROOT / "frontend" / "dist"
    if web.is_dir():
        @app.get("/{path:path}", include_in_schema=False)
        def spa(path: str):
            if path.startswith("api/"):
                return JSONResponse({"detail": "Not found."}, 404)
            target = (web / path).resolve()
            if target.is_file() and target.is_relative_to(web.resolve()):
                return FileResponse(target)
            return FileResponse(web / "index.html")

    return app


app = create_app()
