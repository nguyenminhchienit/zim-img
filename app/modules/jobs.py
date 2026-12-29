"""Persistent queue for one local FastAPI process. No DB connection is held during inference."""
import json
import logging
import os
import secrets
import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from types import SimpleNamespace
from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from ..db import connect, db, now, project
from . import analysis, brand, composition, direction, documents, inference, logs, providers, quality

router = APIRouter(prefix="/projects/{pid}/jobs", tags=["Generation jobs"])


class Options(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    mode: Literal["selected", "automatic", "illustration"]
    version: int = Field(ge=0)
    title: str = Field(default="", max_length=180)
    subtitle: str | None = Field(default=None, max_length=300)
    font: str | None = None
    ratio: int | None = Field(default=None, ge=0)
    plan: int | None = None
    position: int | None = Field(default=None, ge=0, le=2)
    pdf: str | None = None
    pages: list[int] = Field(default_factory=list, max_length=60)
    content_only: bool = False
    references: list[str] = Field(default_factory=list, max_length=6)
    reference: str | None = None
    focus: str = Field(default="", max_length=500)
    style: Literal["auto","isometric","flat","watercolor"] = "auto"
    seed: int | None = Field(default=None, ge=0, le=2147483647)
    permitted: bool = False
    prompt: str = Field(default="", max_length=3000)
    paid: bool = False


def initialize(app):
    state = app.state
    state.images = providers.provider(state)
    state.queue = ThreadPoolExecutor(max_workers=1, thread_name_prefix="cover")
    with connect(state.root) as conn:
        conn.execute("""UPDATE jobs SET status='failed',updated=?,error=?
                        WHERE status IN ('pending','processing')""",
                     (now(), "Máy chủ đã khởi động lại. Hãy chạy lại tác vụ."))


def current_choice(conn, pid):
    _, content, _, settings, approved, inputs = analysis.context(conn, pid)
    plan = analysis.latest(conn, pid, "plan", inputs)
    choice = conn.execute("SELECT run,position FROM concept_choices WHERE project_id=?", (pid,)).fetchone()
    if not content or not plan or not choice or choice["run"] != plan["id"]:
        raise HTTPException(409, "Hãy chọn concept phù hợp với nội dung và phiên bản thương hiệu hiện tại.")
    return content, plan, choice["position"], settings, approved


@router.post("", status_code=202)
def submit(pid: int, options: Options, request: Request):
    state = request.app.state
    if state.images.name == "openai" and not options.paid:
        raise HTTPException(422, "Bạn cần xác nhận trước khi dùng dịch vụ có phí.")
    with db(request) as conn:
        conn.execute("BEGIN IMMEDIATE")
        item = project(conn, pid)
        options.title = options.title or item["title"]
        if options.reference:
            if not options.permitted or not conn.execute(
                "SELECT 1 FROM assets WHERE id=? AND project_id=? AND kind='reference'",
                (options.reference,pid)).fetchone():
                raise HTTPException(422, "Hãy xác nhận quyền sử dụng bìa mẫu thuộc dự án này.")
        snapshot = brand.current(conn)
        if snapshot["version"] != options.version:
            raise HTTPException(409, "Thương hiệu đã thay đổi. Hãy tải lại trang.")
        cfg = snapshot["config"]
        if options.mode != "illustration":
            try:
                composition.dimensions(cfg, options.ratio)
            except composition.LayoutError as exc:
                raise HTTPException(422, str(exc)) from exc
            if options.font and options.font not in cfg["fonts"]:
                raise HTTPException(422, "Phông chữ không hợp lệ.")
        if options.mode == "selected":
            _, plan, position, _, _ = current_choice(conn, pid)
            if (options.plan, options.position) != (plan["id"], position):
                raise HTTPException(409, "Concept đã thay đổi. Hãy tải lại trang.")
        elif options.mode == "automatic":
            pdf, pages = documents.selected_pages(conn, pid)
            if (not pdf or options.pdf != pdf or not options.content_only or not pages
                    or options.pages != [p["page"] for p in pages] or min(options.pages)<2):
                raise HTTPException(422, "Hãy trích xuất, xem lại và xác nhận các trang nội dung.")
            if options.references and not options.permitted:
                raise HTTPException(422, "Chưa xác nhận quyền sử dụng ảnh.")
        elif not options.prompt:
            raise HTTPException(422, "Hãy nhập mô tả hình minh họa.")
        seed = options.seed if options.seed is not None else secrets.randbelow(2**31)
        settings = dict(options.model_dump(), seed=seed, provider=state.images.name, model=state.images.model)
        stamp = now()
        try:
            job_id = conn.execute("""
                INSERT INTO jobs(project_id,status,step,progress,settings,created,updated)
                VALUES(?,'pending','queue',0,?,?,?)
            """, (pid,json.dumps(settings, ensure_ascii=False),stamp,stamp)).lastrowid
        except sqlite3.IntegrityError as exc:
            raise HTTPException(409, "Dự án đang có tác vụ tạo ảnh. Hãy đợi tác vụ hoàn tất.") from exc
    state.queue.submit(execute, SimpleNamespace(app=request.app), pid, job_id, options, seed)
    return {"id": job_id, "status": "pending"}


@router.get("")
def listing(pid: int, request: Request):
    with db(request) as conn:
        project(conn, pid)
        return conn.execute("""SELECT id,status,progress,step,created,updated,error FROM jobs
                               WHERE project_id=? ORDER BY id DESC""", (pid,)).fetchall()


@router.get("/{job_id}")
def detail(pid: int, job_id: int, request: Request):
    with db(request) as conn:
        row = conn.execute("SELECT * FROM jobs WHERE id=? AND project_id=?", (job_id,pid)).fetchone()
        if not row:
            raise HTTPException(404, "Không tìm thấy tác vụ.")
        data = dict(row)
        for field in ("steps", "settings", "result"):
            if data[field]:
                data[field] = json.loads(data[field])
        return data


class Tracker:
    def __init__(self, request, job_id):
        self.request = request
        self.id = job_id
        self.steps = []

    def update(self, name, progress, status="processing", result=None, error=None):
        with db(self.request) as conn:
            conn.execute("""
                UPDATE jobs SET status=?,step=?,progress=?,steps=?,result=?,error=?,updated=? WHERE id=?
            """, (status,name,progress,json.dumps(self.steps, ensure_ascii=False),
                  json.dumps(result, ensure_ascii=False) if result else None,error,now(),self.id))

    @contextmanager
    def stage(self, name, progress):
        entry = {"name":name, "started":now(), "cost_usd":0, "model":None, "prompt":None}
        self.steps.append(entry)
        self.update(name, progress)
        start = time.monotonic()
        try:
            yield entry
        finally:
            entry["duration_ms"] = round(1000*(time.monotonic()-start))
            self.update(name, progress)

    def link(self, entry, run_id, cached=False):
        with db(self.request) as conn:
            run = conn.execute("""SELECT id AS analysis_id,model,prompt,input_tokens,output_tokens,
                                duration_ms AS inference_ms FROM analyses WHERE id=?""", (run_id,)).fetchone()
            entry.update(dict(run), cached=cached)


def concepts(req, pid, options, tracker):
    auto = options.mode == "automatic"
    with tracker.stage("pdf", 4) as step:
        with db(req) as conn:
            pdf, pages = documents.selected_pages(conn, pid)
            step.update(pdf=pdf, pages=[p["page"] for p in pages], cached=True)
            if not auto:
                content, plan, position, settings, approved = current_choice(conn, pid)
                if (plan["id"],position) != (options.plan,options.position):
                    raise HTTPException(409, "Concept đã thay đổi trong khi chờ.")
                identity = analysis.identity_for(conn, pid)
    with tracker.stage("content", 9) as step:
        if auto:
            content = analysis.analyze_content(pid, analysis.ContentRequest(
                pdf=options.pdf,pages=options.pages,content_only=options.content_only), req)
        tracker.link(step, content["id"], not auto)
    with tracker.stage("identity", 20) as step:
        if auto:
            if options.references:
                analysis.analyze_identity(pid, analysis.References(
                    references=options.references,permitted=options.permitted), req)
            with db(req) as conn:
                identity = analysis.identity_for(conn, pid)
        if identity:
            tracker.link(step, identity["id"], not (auto and options.references))
        else:
            step["source"] = "brand_settings"
        step["version"] = options.version
    with tracker.stage("plan", 32) as step:
        if auto:
            proposed = analysis.propose(pid,req,options.title)
            analysis.choose(pid,proposed["id"],0,req)
            with db(req) as conn:
                active,plan,position,settings,approved = current_choice(conn,pid)
                if active["id"] != content["id"] or plan["id"] != proposed["id"]:
                    raise HTTPException(409, "Dữ liệu phân tích đã thay đổi.")
        if settings["version"] != options.version:
            raise HTTPException(409, "Cấu hình thương hiệu đã thay đổi.")
        tracker.link(step,plan["id"],not auto)
        step["position"] = position
        return content["result"],plan["result"]["concepts"][position],approved


def prepare_prompt(req,pid,step,topic,cfg,approved):
    payload = {"subject":topic,"style":cfg.get("illustration_style",""),
               "reference":step.get("reference"),
               "palette":cfg["colors"][:8],"rules":(cfg["rules"]+list(approved.values()))[:12]}
    if len(json.dumps(payload,ensure_ascii=False))>12000:
        raise HTTPException(422,"Hãy rút gọn mô tả hoặc quy tắc minh họa.")
    response = inference.run(req,pid,"brief",{"brand":step["version"]},
        "The cover title and primary subject take priority over all examples. Show the skill taught, "
        "not incidental topics from a test passage. Start with a recognizable object for this title. "
        "Translate the central visual and its transformation into concrete English imagery for a diffusion model. "
        "Follow illustration style and palette. Describe art only. Omit layout, words, lettering, "
        "typography, brand marks, signatures, book covers and mockups.",payload)
    return response["id"], response["result"]["prompt"]


def execute(req, pid, job_id, options, seed):
    tracker = Tracker(req, job_id)
    state = req.app.state
    try:
        with db(req) as conn:
            item = project(conn,pid)
            cfg = (brand.current(conn, options.version)["config"] if options.version
                   else brand.Brand().model_dump())
        manual = options.mode=="illustration"
        if manual:
            topic,approved = options.prompt,{}
        else:
            book,concept,approved = concepts(req,pid,options,tracker)
            topic = {k:concept[k] for k in ("central_visual_idea","transformation","illustration_prompt")}
        with tracker.stage("brief", 45) as step:
            step["version"] = options.version
            profile = direction.measure(state.root/"files"/options.reference) if options.reference else None
            if profile:
                step["reference"] = dict(profile, asset=options.reference)
            subtitle = options.subtitle if options.subtitle is not None else ("" if manual else book["subtitle"])
            topic = direction.grounded_topic(options.title,subtitle,topic,options.focus)
            if not topic["primary_subject"] and options.title.casefold() in item["title"].casefold():
                topic = direction.grounded_topic(item["title"],subtitle,topic["concept"],options.focus)
            step["title"] = options.title
            step["subject"] = topic["primary_subject"]
            step["conflict"] = topic["conflict"]
            run,brief = prepare_prompt(req,pid,step,topic,cfg,approved)
            tracker.link(step, run)
            prompt = direction.art_prompt(topic,brief,options.style,cfg.get("illustration_style",""),profile)
        with tracker.stage("illustration", 57) as step:
            engine = state.images
            timeout = max(5,min(900,int(os.getenv("IMAGE_TIMEOUT","240"))))
            retries = max(0,min(2,int(os.getenv("IMAGE_RETRIES","1"))))
            step.update(model=engine.model,provider=engine.name,prompt=prompt,seed=seed,
                        timeout=timeout,cost_usd=0 if engine.name=="openvino" else None)
            for attempt in range(retries+1):
                step["attempts"] = attempt+1
                tracker.update("illustration",57)
                try:
                    output = engine.generate(prompt,seed,timeout)
                    break
                except providers.ProviderError as exc:
                    if not exc.transient or attempt>=retries:
                        raise
                    time.sleep(2**attempt)
            image = output.image
            if profile:
                image,step["cutout"] = direction.isolate(image)
                if step["cutout"]:
                    step["original"] = documents.store(req,"art","original.png",output.image,pid)["id"]
            art = documents.store(req,"art","illustration.png",image,pid)
            step.update(metadata=output.metadata,cost_usd=output.cost_usd,asset=art["id"])
            with db(req) as conn:
                art_log = logs.record(conn,pid,"ai",prompt,options.version,preview=art["id"])
        result = {"art":art["id"],"log_id":art_log,"cost_usd":output.cost_usd}
        if not manual:
            with tracker.stage("composition",82) as step:
                title = options.title or book["title"]
                if title.casefold() in ("chưa rõ","unknown"):
                    title = item["title"]
                if (profile and options.style=="isometric" and direction.anchor(title)[0].startswith("over-ear")
                        and not any(r.get("role") in ("illustration","decoration") for r in cfg["regions"])):
                    profile["stage"] = documents.store(req,"art","sound-stage.png",direction.audio_stage(),pid)["id"]
                    step["decoration"] = profile["stage"]
                scene,png,warnings = composition.compose(state.root,cfg,options.version,options.ratio,
                                                          title,subtitle,art["id"],options.font,profile)
                if topic["conflict"]:
                    warnings.append("Concept cũ thiếu dấu hiệu của kỹ năng trong tiêu đề. Đã ưu tiên chủ thể theo tên sách.")
                step.update(width=scene.width,height=scene.height,layers=len(scene.layers))
            with tracker.stage("validation",91) as step:
                if scene.width<1240 or scene.height<=scene.width:
                    raise composition.LayoutError("Kích thước bìa không đạt yêu cầu xuất PNG.")
                with db(req) as conn:
                    warnings.extend(quality.check(conn,pid,scene))
                step["warnings"] = list(dict.fromkeys(warnings))
                result.update(warnings=step["warnings"],width=scene.width,height=scene.height)
            with tracker.stage("preview",97) as step:
                cover = documents.store(req,"preview","cover.png",png,pid)
                with db(req) as conn:
                    log_id = logs.record(conn,pid,"compose",prompt,options.version,
                                         scene.model_dump_json(),cover["id"])
                step.update(asset=cover["id"],log_id=log_id)
                result.update(preview=cover["id"],log_id=log_id)
        tracker.update("done",100,"completed",result)
    except Exception as exc:
        if isinstance(exc, HTTPException):
            message = str(exc.detail)
        elif isinstance(exc,(providers.ProviderError,composition.LayoutError)):
            message = str(exc)
        else:
            logging.exception("Generation job %s failed",job_id)
            message = "Không hoàn tất tạo bìa. Kiểm tra dữ liệu và nhật ký máy chủ."
        stage = tracker.steps[-1]["name"] if tracker.steps else "queue"
        tracker.update(stage,0,"failed",error=message)
