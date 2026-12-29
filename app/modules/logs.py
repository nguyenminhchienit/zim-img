import json

from fastapi import APIRouter, HTTPException, Request

from ..db import db, now, project

router = APIRouter(prefix="/logs", tags=["Generation Logs"])


def record(conn, pid, action, prompt, version, scene=None, preview=None, error=None):
    stamp = now()
    result = conn.execute("""
        INSERT INTO logs(project_id,action,prompt,brand_version,scene,preview,error,created)
        VALUES(?,?,?,?,?,?,?,?)
    """, (pid, action, prompt, version or None, scene, preview, error, stamp))
    if scene:
        conn.execute("UPDATE projects SET updated=? WHERE id=?", (stamp, pid))
    return result.lastrowid


@router.get("")
def history(request: Request, pid: int | None = None):
    with db(request) as conn:
        if pid is not None:
            project(conn, pid)
        return conn.execute("""
            SELECT l.id,l.project_id,p.title,l.action,l.prompt,l.brand_version,l.preview,
                l.error,l.created,l.scene IS NOT NULL editable
            FROM logs l JOIN projects p ON p.id=l.project_id
            WHERE (? IS NULL OR p.id=?) ORDER BY l.id DESC
        """, (pid, pid)).fetchall()


@router.get("/{log_id}")
def revision(log_id: int, request: Request):
    with db(request) as conn:
        row = conn.execute("SELECT * FROM logs WHERE id=?", (log_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Không tìm thấy bản ghi.")
        return dict(dict(row), scene=json.loads(row["scene"]) if row["scene"] else None)
