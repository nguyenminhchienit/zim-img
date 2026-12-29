import io
import json
import re
from pathlib import Path
from threading import Lock
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from fontTools.ttLib import TTFont
from PIL import Image
import httpx
import pymupdf
from pydantic import BaseModel, Field

from ..db import db, now, project

router = APIRouter(tags=["Document Processing"])
pdf_lock = Lock()  # MuPDF must not be used concurrently by worker threads.
LIMITS = {"pdf": 40, "font": 8, "reference": 12, "logo": 12, "preview": 12, "art": 20}
FONTS = {".ttf": "font/ttf", ".otf": "font/otf", ".woff": "font/woff", ".woff2": "font/woff2"}


def inspect(kind, name, data):
    stream = io.BytesIO(data)
    try:
        if kind == "pdf":
            if not data.startswith(b"%PDF-"):
                raise ValueError
            with pdf_lock, pymupdf.open(stream=data, filetype="pdf") as reader:
                if reader.needs_pass or not reader.page_count:
                    raise ValueError
                return "application/pdf", reader.page_count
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


def store(request, kind, name, data, pid=None, *, replace=True):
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
                    if not replace and selected_pages(conn, pid)[0]:
                        raise HTTPException(409, "Dự án đã có PDF.")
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


class PageSelection(BaseModel):
    pdf: str
    pages: list[int] = Field(min_length=1, max_length=60)


def selected_pages(conn, pid):
    row = conn.execute("""
        SELECT a.id,e.pages FROM assets a LEFT JOIN extracts e ON e.pdf=a.id
        WHERE a.project_id=? AND a.kind='pdf'
    """, (pid,)).fetchone()
    if not row:
        return None, []
    return row["id"], json.loads(row["pages"] or "[]")


@router.post("/projects/{pid}/extract")
def extract(pid: int, data: PageSelection, request: Request):
    with db(request) as conn:
        pdf, _ = selected_pages(conn, pid)
        if pdf != data.pdf:
            raise HTTPException(409, "PDF đã thay đổi. Hãy tải lại dự án.")
    numbers = sorted(set(data.pages))
    if numbers[0] < 2:
        raise HTTPException(422, "Trang đầu là bìa và luôn bị loại.")
    with pdf_lock, pymupdf.open(request.app.state.root / "files" / pdf, filetype="pdf") as doc:
        if numbers[-1] > len(doc):
            raise HTTPException(422, "Có trang nằm ngoài PDF.")
        pages = [{"page": n, "text": re.sub(r"[^\S\n]+|[\x00-\x09\x0b-\x1f]+", " ",
                  doc[n-1].get_text("text", sort=True)).strip()} for n in numbers]
    with db(request) as conn:
        conn.execute("INSERT OR REPLACE INTO extracts VALUES(?,?,?)",
                     (pdf, json.dumps(pages, ensure_ascii=False), now()))
    return pages


@router.post("/projects/{pid}/sample", status_code=201)
def sample(pid: int, request: Request):
    """Import the public reading sample on explicit request. Never replace a user's PDF."""
    with db(request) as conn:
        project(conn, pid)
        if selected_pages(conn, pid)[0]:
            raise HTTPException(409, "Dự án đã có PDF.")
    url = ("https://media.zim.vn/629d997dde5544001ef1ed9c/"
           "tong-hop-tu-vung-hay-theo-16-chu-de-trong-bai-thi-ielts-speaking-demo.pdf")
    try:
        with httpx.stream("GET", url, timeout=35) as reply:
            reply.raise_for_status()
            data = bytearray()
            for chunk in reply.iter_bytes(chunk_size=65536):
                data.extend(chunk)
                if len(data) > LIMITS["pdf"] * 1024**2:
                    raise HTTPException(413, "Bản đọc thử quá lớn.")
    except httpx.HTTPError as exc:
        raise HTTPException(502, "Không tải được bản đọc thử. Hãy dùng tệp PDF trên máy.") from exc
    return store(request, "pdf", "Understanding Vocab for IELTS Speaking - Demo.pdf",
                 bytes(data), pid, replace=False)
