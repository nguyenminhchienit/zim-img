from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from ..db import db, project
from .brand import Hex, current

router = APIRouter(tags=["Quality Validation"])


class Layer(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    type: Literal["text", "image"]
    key: str = Field(default="", max_length=32)
    text: str = Field(default="", max_length=3000)
    font: str = Field(default="Arial", max_length=40)
    color: Hex = "#000000"
    size: float = Field(default=48, ge=1, le=600)
    width: float = Field(gt=0, le=50000)
    height: float = Field(gt=0, le=50000)
    x: float = Field(ge=-50000, le=50000)
    y: float = Field(ge=-50000, le=50000)
    sx: float = Field(gt=0, le=5000)
    sy: float = Field(gt=0, le=5000)
    bold: bool = False


class Scene(BaseModel):
    width: int = Field(ge=200, le=2400)
    height: int = Field(ge=200, le=2400)
    background: Hex
    layers: list[Layer] = Field(max_length=100)
    version: int = Field(ge=0)


def check(conn, pid, scene):
    item = project(conn, pid)
    brand = current(conn, scene.version) if scene.version else None
    cfg = brand["config"] if brand else None
    warnings = []
    colors = {scene.background.lower()}
    if not scene.layers:
        warnings.append("Bìa còn trống.")
    for layer in scene.layers:
        if layer.type == "image":
            sample = item["sample"] and layer.key == f'sample-{item["sample"]}'
            valid = conn.execute("""
                SELECT 1 FROM assets WHERE id=? AND mime LIKE 'image/%'
                AND (project_id=? OR kind='logo')
            """, (layer.key, pid)).fetchone()
            if not sample and not valid:
                raise HTTPException(422, "Hình ảnh không hợp lệ cho dự án này.")
        else:
            colors.add(layer.color.lower())
            if layer.font not in ("Arial", "Georgia", "Inter"):
                if not conn.execute("SELECT 1 FROM assets WHERE id=? AND kind='font'", (layer.font,)).fetchone():
                    raise HTTPException(422, "Không tìm thấy phông chữ.")
            if cfg and cfg["fonts"] and layer.font not in cfg["fonts"]:
                warnings.append("Có chữ dùng phông ngoài danh sách thương hiệu.")
        if (min(layer.x, layer.y) < -1 or layer.x + layer.width*layer.sx > scene.width+1
                or layer.y + layer.height*layer.sy > scene.height+1):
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
