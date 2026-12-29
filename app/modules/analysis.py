"""Project-scoped analysis. The model never receives a PDF or unapproved references."""
import json
from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from ..db import db, now, project
from . import brand, documents, inference, direction

router = APIRouter(prefix="/projects/{pid}/analysis", tags=["Book analysis"])


class ContentRequest(BaseModel):
    pdf: str
    pages: list[int]
    content_only: Literal[True]


class References(BaseModel):
    references: list[str] = Field(min_length=1, max_length=6)
    permitted: Literal[True]


class Review(BaseModel):
    status: Literal["confirmed", "rejected", "pending"]


def latest(conn, pid, kind, inputs=None):
    row = conn.execute("""
        SELECT id,inputs,result FROM analyses WHERE project_id=? AND kind=? AND result IS NOT NULL
        ORDER BY id DESC LIMIT 1
    """, (pid, kind)).fetchone()
    if not row:
        return None
    stored = json.loads(row["inputs"])
    if inputs is not None and stored != inputs:
        return None
    return {"id": row["id"], "inputs": stored, "result": json.loads(row["result"])}


def content_inputs(pdf, pages):
    return {"pdf": pdf, "pages": [p["page"] for p in pages]}


def identity_for(conn, pid):
    run = latest(conn, pid, "identity")
    if not run:
        return None
    available = {r[0] for r in conn.execute(
        "SELECT id FROM assets WHERE project_id=? AND kind='reference'", (pid,))}
    if not available.issuperset(run["inputs"]["references"]):
        return None
    reviews = dict(conn.execute("SELECT position,status FROM rule_reviews WHERE run=?", (run["id"],)))
    for i, rule in enumerate(run["result"]["rules"]):
        rule["status"] = reviews.get(i, "pending")
    return run


def context(conn, pid):
    pdf, pages = documents.selected_pages(conn, pid)
    content = latest(conn, pid, "content", content_inputs(pdf, pages))
    identity = identity_for(conn, pid)
    settings = brand.current(conn)
    approved = {}
    if identity:
        approved = {str(i): rule["description"] for i, rule in enumerate(identity["result"]["rules"])
                    if rule["status"] == "confirmed"}
    inputs = {"content": content["id"] if content else None, "brand": settings["version"],
              "identity": identity["id"] if approved else None, "approved": list(approved)}
    return pages, content, identity, settings, approved, inputs


@router.get("")
def overview(pid: int, request: Request):
    with db(request) as conn:
        project(conn, pid)
        pages, content, identity, settings, _, inputs = context(conn, pid)
        plan = latest(conn, pid, "plan", inputs) if content else None
        choice = conn.execute("SELECT position FROM concept_choices WHERE project_id=? AND run=?",
                              (pid, plan["id"] if plan else None)).fetchone()
        history = conn.execute("""
            SELECT id,kind,model,created,error,duration_ms,input_tokens,output_tokens
            FROM analyses WHERE project_id=? ORDER BY id DESC
        """, (pid,)).fetchall()
        return {"pages": pages, "content": content, "identity": identity, "plan": plan,
                "brand_version": settings["version"], "selected": choice[0] if choice else None,
                "history": history}


@router.get("/runs/{run}")
def log(pid: int, run: int, request: Request):
    with db(request) as conn:
        row = conn.execute("SELECT * FROM analyses WHERE id=? AND project_id=?", (run, pid)).fetchone()
        if not row:
            raise HTTPException(404, "Không tìm thấy lần phân tích.")
        reviews = dict(conn.execute("SELECT position,status FROM rule_reviews WHERE run=?", (run,)))
        return dict(dict(row), inputs=json.loads(row["inputs"]), reviews=reviews)


@router.post("/content")
def analyze_content(pid: int, data: ContentRequest, request: Request):
    with db(request) as conn:
        title = project(conn, pid)["title"]
        pdf, pages = documents.selected_pages(conn, pid)
    inputs = content_inputs(pdf, pages)
    if not pdf or data.pdf != pdf or data.pages != inputs["pages"] or any(n < 2 for n in data.pages):
        raise HTTPException(409, "Tập trang đã thay đổi. Hãy trích xuất lại.")
    if not any(p["text"].strip() for p in pages):
        raise HTTPException(422, "Không có văn bản. Hãy chọn trang có lớp chữ hoặc dùng PDF đã OCR.")
    if sum(len(p["text"]) for p in pages) > 9000:
        raise HTTPException(422, "Hãy chọn ít trang hơn để tổng nội dung không vượt 9.000 ký tự.")
    return inference.run(request, pid, "content", inputs,
        "Phân tích các trang nội dung. Trích tên sách, phụ đề (chuỗi rỗng nếu thiếu), chủ đề, "
        "người đọc, mục tiêu học, điểm nổi bật cụ thể và khái niệm gợi hình. "
        "Tên dự án là gợi ý chính về kỹ năng cần học. Không nhầm nội dung một đề bài, "
        "ví dụ hoặc mục lục với chủ đề toàn sách. Nếu tài liệu mâu thuẫn, nêu rõ trong highlights. "
        "Giữ nguyên tên sách. Khi không đủ bằng chứng ghi Chưa rõ.", {"project_title":title,"pages":pages})


@router.post("/identity")
def analyze_identity(pid: int, data: References, request: Request):
    with db(request) as conn:
        keys = {r[0] for r in conn.execute(
            "SELECT id FROM assets WHERE project_id=? AND kind='reference'", (pid,))}
    refs = data.references
    if len(set(refs)) != len(refs) or not keys.issuperset(refs):
        raise HTTPException(422, "Chỉ chọn các bìa tham chiếu riêng biệt thuộc dự án này.")
    return inference.run(request, pid, "identity", {"references": refs, "permitted": True},
        "Phân tích các bìa theo thứ tự ảnh, đánh số từ 1. Nêu màu, kiểu chữ, vị trí logo, "
        "thứ bậc thị giác, bố cục và phong cách minh họa. Chỉ suy luận quy luật quan sát được. "
        "Đối chiếu nhiều bìa, tối đa 4 quy luật. Mỗi quy luật phải có evidence là mảng số thứ tự "
        "ảnh thực sự làm bằng chứng và confidence là số nguyên 0 đến 100. Nếu không rõ hãy trả rules rỗng.",
        {"image_numbers": list(range(1, len(refs)+1))})


@router.put("/rules/{run}/{index}")
def review(pid: int, run: int, index: int, data: Review, request: Request):
    with db(request) as conn:
        conn.execute("BEGIN IMMEDIATE")
        identity = identity_for(conn, pid)
        if not identity or identity["id"] != run or not 0 <= index < len(identity["result"]["rules"]):
            raise HTTPException(409, "Quy luật đã thay đổi, vui lòng tải lại.")
        conn.execute("INSERT OR REPLACE INTO rule_reviews VALUES(?,?,?,?)", (run, index, data.status, now()))
        return {"status": data.status}


@router.post("/plan")
def propose(pid: int, request: Request, cover_title: str = ""):
    with db(request) as conn:
        _, content, _, settings, approved, inputs = context(conn, pid)
        if not content:
            raise HTTPException(422, "Hãy phân tích nội dung PDF trước.")
        cfg = dict(settings["config"])
        names = {a["id"]: a["name"] for a in settings["assets"]}
        cfg["fonts"] = [names[key] for key in cfg["fonts"]]
        cfg["logo"] = names.get(cfg["logo"])
        title = cover_title.strip() or project(conn, pid)["title"]
    payload = {"cover_title":title, "visual_subject":direction.anchor(title)[0],
               "book": content["result"], "brand_settings": cfg, "confirmed_rules": list(approved.values())}
    if len(json.dumps(payload, ensure_ascii=False)) > 10000:
        raise HTTPException(422, "Ngữ cảnh quá dài. Hãy rút gọn quy tắc và cấu hình thương hiệu.")
    return inference.run(request, pid, "plan", inputs,
        "Ưu tiên cover_title và visual_subject. Nếu ngữ liệu chỉ là đề bài minh họa, tuyệt đối không "
        "dùng chủ đề của đề bài thay cho kỹ năng trong tiêu đề. "
        "Đề xuất 2 concept bằng tiếng Việt. Concept đầu diễn tả mục tiêu học, concept sau diễn tả "
        "một hoạt động trong sách. Dùng hai chủ thể khác nhau, hai lý do khác nhau. "
        "Không vẽ cuốn sách, bàn học hay người đang học. Tìm ẩn dụ từ hành động hoặc kỹ năng "
        "cụ thể được dạy. Mô tả sự biến đổi của cùng một đường nét giữa hai trạng thái. "
        "Mỗi concept dùng MỘT hình ảnh trung tâm với "
        "một phép biến đổi thị giác để diễn tả quá trình học đặc thù của sách, không liệt kê "
        "hoặc xếp các vật cạnh nhau. Chọn basis là trường dữ liệu của sách làm căn cứ. "
        "Trong rationale, giải thích bằng một chi tiết cụ thể của sách. Viết prompt minh họa "
        "không chữ và bố cục tiêu đề, khoảng trống, hình chính. Tuân thủ cấu hình và quy luật "
        "đã xác nhận. Không tự gán quy chuẩn thương hiệu.", payload)


@router.put("/choice/{run}/{index}")
def choose(pid: int, run: int, index: int, request: Request):
    with db(request) as conn:
        conn.execute("BEGIN IMMEDIATE")
        *_, inputs = context(conn, pid)
        plan = latest(conn, pid, "plan", inputs)
        if not plan or plan["id"] != run or not 0 <= index < len(plan["result"]["concepts"]):
            raise HTTPException(409, "Concept đã thay đổi. Hãy tải lại phân tích.")
        conn.execute("INSERT OR REPLACE INTO concept_choices VALUES(?,?,?,?)", (pid, run, index, now()))
        return {"selected": index}
