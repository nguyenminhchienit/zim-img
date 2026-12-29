from io import BytesIO
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from pypdf import PdfWriter

from app.main import create_app
from app.modules import composition, generation

FONT = Path(__file__).parents[1] / "app/static/vendor/inter-latin-wght-normal.woff2"


def picture():
    buf = BytesIO()
    Image.new("RGB", (80, 120), "yellow").save(buf, "PNG")
    return buf.getvalue()


def pdf():
    buf = BytesIO()
    doc = PdfWriter()
    doc.add_blank_page(width=210, height=290)
    doc.write(buf)
    return buf.getvalue()


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "")
    with TestClient(create_app(tmp_path, False)) as http:
        yield http


def create(client):
    response = client.post("/api/projects", json={"title": "Sách đọc thử", "author": "Tác giả"})
    assert response.status_code == 201
    return "/api/projects/" + str(response.json()["id"])


def upload(client, path, name, data):
    result = client.post("/api" + path, files={"file": (name, data)})
    assert result.status_code == 201, result.text
    return result.json()["id"]


def test_project_files_and_restart(client, tmp_path):
    path = create(client)
    assert client.post("/api/projects", json={"title": "  "}).status_code == 422
    original = client.get(path).json()
    original.update(title="Tên mới", status="done", favorite=True, archived=True)
    assert client.put(path, json=original).status_code == 200
    upload(client, "/projects/1/files/pdf", "đọc thử.pdf", pdf())
    for i in range(2):
        upload(client, "/projects/1/files/reference", f"ref-{i}.png", picture())
    with TestClient(create_app(tmp_path, True)) as reopened:
        projects = reopened.get("/api/projects").json()
        assert len(projects) == 1
        assert projects[0]["refs"] == 2 and projects[0]["pdf"] == "đọc thử.pdf"
        item = reopened.get(path).json()
        assert item["title"] == "Tên mới" and item["archived"] and item["favorite"]
        assert item["status"] == "done"
        files = item["files"]
        document = next(x for x in files if x["kind"] == "pdf")
        assert document["pages"] == 1
        assert reopened.get("/api/files/" + document["id"]).content == pdf()
        assert reopened.get("/api/files/" + files[0]["id"]).content == picture()
        assert reopened.delete(path + "/files/" + files[0]["id"]).status_code == 200
        upload(reopened, "/projects/1/files/pdf", "new.pdf", pdf())
        assert len(reopened.get(path).json()["files"]) == 2


def test_fixed_logo_text(client, tmp_path):
    path = create(client)
    name = "Nhà xuất bản Ánh Sáng"
    for invalid in ("   ", "hai\ndòng", "a"*61):
        assert client.post("/api/brand", json={"base":0,"config":{
            "logo_mode":"text", "logo_text":invalid}}).status_code == 422
    cfg = {"logo_mode":"text", "logo_text":name,
           "regions":[dict(role="logo", name="Logo", x=8, y=2, width=32, height=5)]}
    assert client.post("/api/brand", json={"base":0,"config":cfg}).status_code == 201
    with TestClient(create_app(tmp_path, False)) as other:
        saved = other.get("/api/brand").json()["config"]
        assert saved["logo"] is None and saved["logo_text"] == name
        art = upload(other, "/projects/1/files/reference", "art.png", picture())
        scene,png,warnings = composition.compose(tmp_path,saved,1,None,"Title","",art,None)
        assert not any("logo" in w.lower() for w in warnings)
        logo, = [l for l in scene.layers if l.type == "logo"]
        assert logo.locked and not logo.key and logo.content == logo.text == name
        assert logo.x == round(scene.width*.08) and logo.width <= round(scene.width*.32)
        crop = Image.open(BytesIO(png)).crop((logo.x,logo.y,logo.x+logo.width,logo.y+logo.height))
        assert len(crop.getcolors(10000)) > 1
        assert other.post(path+"/validate",json=scene.model_dump()).status_code == 200


def test_brand_snapshots(client, tmp_path):
    assert client.get("/api/brand").json()["version"] == 0
    logo = upload(client, "/brand/files/logo", "logo.png", picture())
    font = upload(client, "/brand/files/font", FONT.name, FONT.read_bytes())
    cfg = dict(logo=logo, fonts=[font], colors=[dict(name="Đỏ", value="#ee1122")],
               ratios=[dict(name="Dọc", width=2, height=3)],
               regions=[dict(name="Đầu", x=0, y=0, width=100, height=20)],
               rules=["Quy tắc thử nghiệm"])
    assert client.post("/api/brand", json=dict(base=0, config=cfg)).status_code == 201
    assert client.post("/api/brand", json=dict(base=0, config={})).status_code == 409
    assert client.post("/api/brand", json=dict(base=1, config={})).status_code == 201
    with TestClient(create_app(tmp_path, False)) as other:
        assert len(other.get("/api/brand/versions").json()) == 2
        assert other.get("/api/brand").json()["config"]["logo"] is None
        old = other.get("/api/brand?version=1").json()
        assert old["config"] == cfg
        assert len(old["assets"]) == 2
        assert other.get("/api/files/" + font).content == FONT.read_bytes()
        cfg["regions"][0]["x"] = 15
        assert other.post("/api/brand", json=dict(base=2, config=cfg)).status_code == 422
        assert other.post("/api/brand", json=dict(base=2, config={"logo": font})).status_code == 422


def test_reject_invalid_files(client):
    path = create(client)
    for endpoint in (path + "/files/pdf", path + "/files/reference", "/api/brand/files/font",
                     "/api/brand/files/logo"):
        res = client.post(endpoint, files={"file": ("bad.png", b"<script>wrong</script>")})
        assert res.status_code == 422
    assert not client.get(path).json()["files"]
    assert client.get("/api/projects/100").status_code == 404
    assert client.post(path + "/files/reference", files={"file": ("big.jpg", b"x"*13000000)}).status_code == 413


def test_generation_history_quality_and_editor(client, monkeypatch, tmp_path):
    import json
    path = create(client)
    assert client.post(path+"/generate", json={"prompt": "forest"}).status_code == 503
    client.app.state.key = "mock"
    monkeypatch.setattr(generation, "generate_image", lambda key, model, prompt: picture())
    key = client.post(path+"/generate", json={"prompt": "forest"}).json()["id"]
    scene = dict(width=800, height=1200, version=0, background="#ffffff", layers=[
        dict(type="image", key=key, x=-10, y=0, width=80, height=120, sx=10, sy=10)])
    assert client.post(path+"/validate", json=scene).json()["warnings"]
    assert client.post(create(client)+"/validate", json=scene).status_code == 422
    saved = client.post(path+"/covers", files={"file": ("cover.png", picture())},
                        data={"scene": json.dumps(scene)})
    assert saved.status_code == 201
    with TestClient(create_app(tmp_path, False)) as other:
        logs = other.get("/api/logs?pid=1").json()
        assert [log["action"] for log in logs] == ["save", "ai", "ai"]
        assert logs[-1]["error"] and logs[1]["preview"] == key
        assert other.get(f"/api/logs/{logs[0]['id']}").json()["scene"]["layers"][0]["key"] == key


def test_examples_do_not_define_brand(tmp_path):
    for _ in range(2):
        with TestClient(create_app(tmp_path, True)) as http:
            assert len(http.get("/api/projects").json()) == 6
            assert http.get("/api/brand").json()["config"]["colors"] == []
            assert http.get("/api/logs").json() == []
            assert http.get("/").status_code == 200
