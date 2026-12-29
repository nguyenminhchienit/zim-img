import io
from pathlib import Path
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from fontTools.ttLib import TTFont
from PIL import Image
from pypdf import PdfReader

from ..db import db, now, project

router = APIRouter(tags=["Document Processing"])
LIMITS = {"pdf": 40, "font": 8, "reference": 12, "logo": 12, "preview": 12, "art": 20}
FONTS = {".ttf": "font/ttf", ".otf": "font/otf", ".woff": "font/woff", ".woff2": "font/woff2"}


def inspect(kind, name, data):
    stream = io.BytesIO(data)
    try:
        if kind == "pdf":
            if not data.startswith(b"%PDF-"):
                raise ValueError
            reader = PdfReader(stream)
            if reader.is_encrypted or not len(reader.pages):
                raise ValueError
            return "application/pdf", len(reader.pages)
        if kind == "font":
            mime = FONTS[Path(name).suffix.lower()]
            with TTFont(stream) as font:
                if not font.getBestCmap():
                    raise ValueError
            return mime, None
        with Image.open(stream, formats=["PNG", "JPEG", "WEBP"]) as image:
            if image.width * image.height > 25000000 or image.is_animated:
                raise ValueError
            image.load()
            return Image.MIME[image.format], None
    except Exception as exc:
        raise HTTPException(422, "Tệp sai định dạng, bị khóa, hỏng hoặc ảnh quá 25 megapixel.") from exc


def store(request, kind, name, data, pid=None):
    if len(data) > LIMITS[kind] * 1024**2:
        raise HTTPException(413, f"Tệp vượt quá {LIMITS[kind]} MB.")
    mime, pages = inspect(kind, name, data)
    key = uuid4().hex
    path = request.app.state.root / "files" / key
    try:
        with db(request) as conn:
            conn.execute("BEGIN IMMEDIATE")
            if pid is not None:
                project(conn, pid)
                if kind == "pdf":
                    conn.execute("UPDATE assets SET kind='old_pdf' WHERE project_id=? AND kind='pdf'", (pid,))
                if kind in ("pdf", "reference"):
                    conn.execute("UPDATE projects SET updated=? WHERE id=?", (now(), pid))
            path.write_bytes(data)
            conn.execute("INSERT INTO assets VALUES(?,?,?,?,?,?,?,?)",
                         (key, pid, kind, name, mime, len(data), pages, now()))
            return dict(conn.execute("SELECT * FROM assets WHERE id=?", (key,)).fetchone())
    except Exception:
        path.unlink(missing_ok=True)
        raise


def upload(request, kind, file, pid=None):
    name = Path(file.filename or "upload").name[:240]
    return store(request, kind, name, file.file.read(LIMITS[kind] * 1024**2 + 1), pid)


@router.post("/projects/{pid}/files/{kind}", status_code=201)
def add(pid: int, kind: Literal["pdf", "reference"], file: UploadFile, request: Request):
    return upload(request, kind, file, pid)


@router.delete("/projects/{pid}/files/{key}")
def remove(pid: int, key: str, request: Request):
    with db(request) as conn:
        # Keep bytes for references already used in a saved cover.
        result = conn.execute("""
            UPDATE assets SET kind='removed' WHERE id=? AND project_id=? AND kind IN ('pdf','reference')
        """, (key, pid))
        if not result.rowcount:
            raise HTTPException(404, "Không tìm thấy tệp.")
        conn.execute("UPDATE projects SET updated=? WHERE id=?", (now(), pid))
        return {"removed": True}


@router.get("/files/{key}")
def download(key: str, request: Request):
    with db(request) as conn:
        row = conn.execute("SELECT * FROM assets WHERE id=?", (key,)).fetchone()
    if not row:
        raise HTTPException(404, "Không tìm thấy tệp.")
    return FileResponse(request.app.state.root / "files" / row["id"], media_type=row["mime"],
                        filename=row["name"], content_disposition_type="inline")
