from typing import Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel, ConfigDict, Field

from ..db import db, now, project

router = APIRouter(prefix="/projects", tags=["Projects"])


class Details(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=180)
    author: str = Field(default="", max_length=140)
    description: str = Field(default="", max_length=3000)
    status: Literal["draft", "design", "done"] = "draft"
    archived: bool = False
    favorite: bool = False


@router.get("")
def listing(request: Request):
    with db(request) as conn:
        return conn.execute("""
            SELECT p.*,
              (SELECT preview FROM logs WHERE project_id=p.id AND scene IS NOT NULL
                ORDER BY id DESC LIMIT 1) preview,
              (SELECT count(*) FROM logs WHERE project_id=p.id AND scene IS NOT NULL) versions,
              (SELECT count(*) FROM assets WHERE project_id=p.id AND kind='reference') refs,
              (SELECT name FROM assets WHERE project_id=p.id AND kind='pdf') pdf
            FROM projects p ORDER BY updated DESC, id DESC
        """).fetchall()


@router.post("", status_code=201)
def create(request: Request, data: Details):
    with db(request) as conn:
        stamp = now()
        cur = conn.execute("""
            INSERT INTO projects(title,author,description,status,archived,created,updated,favorite)
            VALUES(:title,:author,:description,:status,:archived,:stamp,:stamp,:favorite)
        """, dict(data.model_dump(), stamp=stamp))
        return project(conn, cur.lastrowid)


@router.get("/{pid}")
def detail(pid: int, request: Request):
    with db(request) as conn:
        item = project(conn, pid)
        item["files"] = conn.execute("""
            SELECT * FROM assets WHERE project_id=? AND kind IN ('pdf','reference')
            ORDER BY created DESC
        """, (pid,)).fetchall()
        return item


@router.put("/{pid}")
def update(pid: int, data: Details, request: Request):
    with db(request) as conn:
        conn.execute("""
            UPDATE projects SET title=:title,author=:author,description=:description,
            status=:status,archived=:archived,favorite=:favorite,updated=:stamp WHERE id=:pid
        """, dict(data.model_dump(), stamp=now(), pid=pid))
        return project(conn, pid)
