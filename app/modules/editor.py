from fastapi import APIRouter, Form, HTTPException, Request, UploadFile
from pydantic import ValidationError

from ..db import db
from . import documents, logs, quality

router = APIRouter(tags=["Cover Editor"])


@router.post("/projects/{pid}/covers", status_code=201)
def save(pid: int, request: Request, file: UploadFile, scene: str = Form(max_length=1000000)):
    try:
        design = quality.Scene.model_validate_json(scene)
    except ValidationError as exc:
        raise HTTPException(422, "Dữ liệu bìa chưa hợp lệ. Kiểm tra kích thước và nội dung.") from exc
    with db(request) as conn:
        warnings = quality.check(conn, pid, design)
    preview = documents.upload(request, "preview", file, pid)
    with db(request) as conn:
        log_id = logs.record(conn, pid, "save", "", design.version,
                             design.model_dump_json(), preview["id"])
    return {"id": log_id, "warnings": warnings}
