import base64

import httpx
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from ..db import db, project
from . import brand, documents, logs

router = APIRouter(tags=["AI Generation"])


class Prompt(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    prompt: str = Field(min_length=1, max_length=3000)


def generate_image(key, model, prompt):
    response = httpx.post(
        "https://api.openai.com/v1/images/generations",
        headers={"Authorization": f"Bearer {key}"},
        json={"model": model, "size": "1024x1536", "n": 1,
              "prompt": "Full bleed book cover artwork, no lettering or mockup. " + prompt},
        timeout=180,
    )
    response.raise_for_status()
    return base64.b64decode(response.json()["data"][0]["b64_json"], validate=True)


@router.post("/projects/{pid}/generate")
def generate(pid: int, data: Prompt, request: Request):
    state = request.app.state
    with db(request) as conn:
        project(conn, pid)
        version = brand.current(conn)["version"]
    error = None
    art = None
    if not state.key:
        error = "Chưa cấu hình OPENAI_API_KEY trên máy chủ."
    else:
        try:
            image = generate_image(state.key, state.model, data.prompt)
            art = documents.store(request, "art", "artwork.png", image, pid)["id"]
        except (httpx.HTTPError, LookupError, TypeError, ValueError, HTTPException):
            error = "Không tạo được ảnh. Kiểm tra kết nối, khóa API và hạn mức."
    with db(request) as conn:
        logs.record(conn, pid, "ai", data.prompt, version, preview=art, error=error)
    if error:
        raise HTTPException(502 if state.key else 503, error)
    return {"id": art}
