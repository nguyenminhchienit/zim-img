import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .db import initialize
from .modules import analysis, brand, documents, editor, generation, jobs, logs, projects, quality

BASE = Path(__file__).resolve().parent
load_dotenv(BASE.parent / ".env")


def create_app(root=None, examples=None):
    app = FastAPI(title="ZIM AI Book Cover Generator")
    app.state.root = Path(root or BASE.parent / os.getenv("DATA_DIR", "data")).resolve()
    app.state.key = os.getenv("OPENAI_API_KEY", "").strip()
    app.state.model = os.getenv("OPENAI_IMAGE_MODEL", "gpt-image-1")
    if examples is None:
        examples = os.getenv("SEED_EXAMPLES", "true").lower() == "true"
    initialize(app.state.root, examples)
    jobs.initialize(app)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])

    @app.middleware("http")
    async def local_only(request: Request, call_next):
        if request.method not in ("GET", "HEAD") and request.headers.get("sec-fetch-site") == "cross-site":
            return JSONResponse({"detail": "Nguồn yêu cầu không hợp lệ."}, 403)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        return response

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        field = ".".join(map(str, exc.errors()[0]["loc"][1:]))
        return JSONResponse({"detail": f"Vui lòng kiểm tra lại dữ liệu ({field})."}, 422)

    @app.get("/api/info")
    def info():
        images = app.state.images
        return {"ai": images.name == "openvino" or bool(app.state.key),
                "provider": images.name, "model": images.model}

    for module in (projects, documents, brand, generation, editor, quality, logs, analysis, jobs):
        app.include_router(module.router, prefix="/api")
    app.mount("/", StaticFiles(directory=BASE / "static", html=True))
    return app
