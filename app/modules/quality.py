from typing import Literal
from uuid import uuid4
from math import radians, cos, sin

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, model_validator

from ..db import db, project
from .brand import Hex, current

router = APIRouter(tags=["Quality Validation"])


class Layer(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    id: str = Field(default_factory=lambda: uuid4().hex, pattern=r"^[a-zA-Z0-9_-]{1,64}$")
    type: Literal["text", "image", "title", "subtitle", "background", "illustration", "logo", "decoration"]
    rotation: float = Field(default=0, ge=-360, le=360)
    opacity: float = Field(default=1, ge=0, le=1)
    z_index: int = 0
    content: str = ""
    locked: bool = False
    key: str = Field(default="", max_length=32)
    text: str = Field(default="", max_length=3000)
    font: str = Field(default="Arial", max_length=40)
    color: Hex = "#000000"
    size: float = Field(default=48, ge=1, le=600)
    width: float = Field(gt=0, le=50000)
    height: float = Field(gt=0, le=50000)
    x: float = Field(ge=-50000, le=50000)
    y: float = Field(ge=-50000, le=50000)
    sx: float = Field(default=1, gt=0, le=5000)
    sy: float = Field(default=1, gt=0, le=5000)
    bold: bool = False

    @model_validator(mode="after")
    def synchronize(self):
        if self.type == "logo" and bool(self.key) == bool(self.text.strip()):
            raise ValueError("Logo cần một ảnh hoặc một dòng chữ.")
        self.content = self.key or self.text or self.color
        return self


class Scene(BaseModel):
    width: int = Field(ge=200, le=5000)
    height: int = Field(ge=200, le=5000)
    background: Hex
    gradient_end: Hex | None = None
    layers: list[Layer] = Field(max_length=100)
    version: int = Field(ge=0)

    @model_validator(mode="after")
    def layer_order(self):
        if len(set(layer.id for layer in self.layers)) != len(self.layers):
            raise ValueError("Duplicate layer ID")
        self.layers.sort(key=lambda layer: layer.z_index)
        for i, layer in enumerate(self.layers):
            layer.z_index = i
        return self


def check(conn, pid, scene):
    item = project(conn, pid)
    brand = current(conn, scene.version) if scene.version else None
    cfg = brand["config"] if brand else None
    warnings = []
    colors = {scene.background.lower()}
    if not any(l.type != "background" and l.opacity for l in scene.layers):
        warnings.append("Bìa còn trống.")
    for layer in scene.layers:
        if layer.type in ("image", "illustration") or (layer.type == "logo" and layer.key):
            sample = item["sample"] and layer.key == f'sample-{item["sample"]}'
            valid = conn.execute("""
                SELECT 1 FROM assets WHERE id=? AND mime LIKE 'image/%'
                AND (project_id=? OR kind='logo')
            """, (layer.key, pid)).fetchone()
            if not sample and not valid:
                raise HTTPException(422, "Hình ảnh không hợp lệ cho dự án này.")
        elif layer.type in ("text", "title", "subtitle", "logo"):
            colors.add(layer.color.lower())
            if layer.font not in ("Arial", "Georgia", "Inter"):
                if not conn.execute("SELECT 1 FROM assets WHERE id=? AND kind='font'", (layer.font,)).fetchone():
                    raise HTTPException(422, "Không tìm thấy phông chữ.")
            if cfg and cfg["fonts"] and layer.font not in cfg["fonts"]:
                warnings.append("Có chữ dùng phông ngoài danh sách thương hiệu.")
        else:
            colors.add(layer.color.lower())
        angle = radians(layer.rotation)
        if any(not (-1 <= layer.x + a*cos(angle) - b*sin(angle) <= scene.width+1
                    and -1 <= layer.y + a*sin(angle) + b*cos(angle) <= scene.height+1)
               for a in (0, layer.width*layer.sx) for b in (0, layer.height*layer.sy)):
            warnings.append("Một số đối tượng vượt mép bìa và sẽ bị cắt.")
    if cfg:
        if cfg["ratios"] and not any(abs(scene.width/scene.height - r["width"]/r["height"]) < .002
                                     for r in cfg["ratios"]):
            warnings.append("Tỷ lệ bìa nằm ngoài danh sách đã cấu hình.")
        if cfg["colors"] and colors - {c["value"].lower() for c in cfg["colors"]}:
            warnings.append("Có màu nền hoặc màu chữ ngoài bảng màu thương hiệu.")
    return list(dict.fromkeys(warnings))


@router.post("/projects/{pid}/validate")
def validate(pid: int, scene: Scene, request: Request):
    with db(request) as conn:
        return {"warnings": check(conn, pid, scene)}
