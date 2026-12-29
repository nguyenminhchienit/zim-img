import json
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Request, UploadFile
from pydantic import BaseModel, ConfigDict, Field, model_validator

from ..db import db, now
from .documents import upload

router = APIRouter(prefix="/brand", tags=["Brand Management"])
Name = Annotated[str, Field(min_length=1, max_length=180)]
Percent = Annotated[float, Field(ge=0, le=100)]
Hex = Annotated[str, Field(pattern=r"^#[A-Fa-f0-9]{6}$")]


class Named(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: Name


class Color(Named):
    value: Hex


class Ratio(Named):
    width: float = Field(gt=0, le=10000)
    height: float = Field(gt=0, le=10000)

    @model_validator(mode="after")
    def proportions(self):
        if not 0.25 <= self.width / self.height <= 4:
            raise ValueError("Tỷ lệ ngoài phạm vi")
        return self


class Region(Named):
    role: Literal["", "title", "subtitle", "illustration", "logo", "decoration"] = ""
    x: Percent
    y: Percent
    width: Percent
    height: Percent

    @model_validator(mode="after")
    def boundaries(self):
        if not self.width or not self.height or self.x+self.width > 100 or self.y+self.height > 100:
            raise ValueError("Vùng nằm ngoài bìa")
        return self


class Brand(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    logo: str | None = None
    logo_mode: Literal["image", "text"] = "image"
    logo_text: str = Field(default="", max_length=60, pattern=r"^[^\x00-\x1f\x7f\u2028\u2029]*$")
    illustration_style: str = Field(default="", max_length=500)
    fonts: list[str] = Field(default_factory=list, max_length=40)
    colors: list[Color] = Field(default_factory=list, max_length=100)
    ratios: list[Ratio] = Field(default_factory=list, max_length=40)
    regions: list[Region] = Field(default_factory=list, max_length=60)
    rules: list[Annotated[str, Field(min_length=1, max_length=2000)]] = Field(default_factory=list, max_length=100)

    @model_validator(mode="after")
    def require_logo_text(self):
        if self.logo_mode == "text" and not self.logo_text:
            raise ValueError("Vui lòng nhập nội dung logo.")
        return self


class Change(BaseModel):
    base: int
    config: Brand


def current(conn, version=None):
    row = (conn.execute("SELECT * FROM brands ORDER BY version DESC LIMIT 1").fetchone()
           if version is None else conn.execute("SELECT * FROM brands WHERE version=?", (version,)).fetchone())
    if not row:
        if version is not None:
            raise HTTPException(404, "Không tìm thấy phiên bản.")
        return {"version": 0, "config": Brand().model_dump(), "assets": []}
    config = json.loads(row["config"])
    keys = config["fonts"] + [config["logo"]]
    assets = conn.execute("SELECT * FROM assets WHERE id IN (" + ",".join("?" for _ in keys) + ")", keys)
    return dict(dict(row), config=config, assets=assets.fetchall())


@router.get("")
def settings(request: Request, version: int | None = None):
    with db(request) as conn:
        return current(conn, version)


@router.get("/versions")
def versions(request: Request):
    with db(request) as conn:
        return conn.execute("SELECT version,created FROM brands ORDER BY version DESC").fetchall()


@router.post("/files/{kind}", status_code=201)
def add(kind: Literal["logo", "font"], file: UploadFile, request: Request):
    return upload(request, kind, file)


@router.post("", status_code=201)
def save(change: Change, request: Request):
    with db(request) as conn:
        conn.execute("BEGIN IMMEDIATE")
        if current(conn)["version"] != change.base:
            raise HTTPException(409, "Phiên bản đã thay đổi. Hãy tải lại trang để xem bản mới nhất.")
        config = change.config
        for kind, keys in (("logo", [config.logo] if config.logo is not None else []), ("font", config.fonts)):
            for key in keys:
                if not conn.execute("SELECT 1 FROM assets WHERE id=? AND kind=?", (key, kind)).fetchone():
                    raise HTTPException(422, "Logo hoặc phông chữ không hợp lệ.")
        snapshot = config.model_dump()
        if not config.logo_text:
            snapshot.pop("logo_mode")
            snapshot.pop("logo_text")
        if not config.illustration_style:
            snapshot.pop("illustration_style")
        for region in snapshot["regions"]:
            if not region["role"]:
                region.pop("role")
        conn.execute("INSERT INTO brands(config,created) VALUES(?,?)", (json.dumps(snapshot), now()))
        return current(conn)
