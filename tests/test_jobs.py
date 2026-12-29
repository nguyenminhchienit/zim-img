from io import BytesIO
import json
import time
from types import SimpleNamespace

from fastapi.testclient import TestClient
from PIL import Image

from app.main import create_app
from app.modules import providers, jobs
from app.db import db


def test_job_retries_and_layer_export(tmp_path, monkeypatch):
    monkeypatch.setenv("IMAGE_PROVIDER","openvino")
    monkeypatch.setenv("IMAGE_RETRIES","1")
    app=create_app(tmp_path,False)
    calls=[]

    def generate(prompt, seed, timeout):
        calls.append((prompt,seed))
        if len(calls)==1:
            raise providers.ProviderError("temporary", True)
        raw=BytesIO()
        Image.new("RGB",(256,256),"#102030").save(raw,format="PNG")
        return providers.Artwork(raw.getvalue(),{"seed":seed},0)

    def brief(request,pid,step,topic,cfg,approved):
        assert topic == dict(central_visual_idea="wave",transformation="spiral",
                             visual_metaphor="motion",illustration_prompt="wave",excerpt_topic="sea")
        with db(request) as conn:
            key=conn.execute("""INSERT INTO analyses(project_id,kind,inputs,model,prompt,
                duration_ms,created) VALUES(1,'brief','{}','test','brief',1,'now')""").lastrowid
        return key,"a single spiral"

    monkeypatch.setattr(app.state.images,"generate",generate)
    monkeypatch.setattr(jobs,"prepare_prompt",brief)
    monkeypatch.setattr(jobs,"concepts",lambda *args: (
        {"title":"Title","subtitle":"Subtitle","topic":"sea"},
        dict(central_visual_idea="wave",transformation="spiral",visual_metaphor="motion",illustration_prompt="wave"),{}))
    with TestClient(app) as c:
        c.post("/api/projects",json={"title":"IELTS LISTENING"})
        c.post("/api/projects",json={"title":"Another"})
        c.post("/api/brand",json={"base":0,"config":{"ratios":[{"name":"A","width":3,"height":4}]}})
        with jobs.connect(tmp_path) as conn:
            conn.execute("INSERT INTO assets VALUES('pdf',1,'pdf','test','application/pdf',12,2,'now')")
            conn.execute("""INSERT INTO extracts VALUES('pdf','[{"page":2,"text":"Text"}]','now')""")
        path="/api/projects/1/jobs"
        data=dict(mode="automatic",pdf="pdf",pages=[2],version=1,ratio=0)
        assert c.post(path,json=data).status_code==422
        data["content_only"]=True
        job=c.post(path,json=data)
        assert job.status_code==202
        assert c.post(path,json=data).status_code==409
        assert c.get("/api/projects/2/jobs/1").status_code==404
        for _ in range(100):
            status=c.get(path+"/1").json()
            if status["status"] in ("failed","completed"):
                break
            time.sleep(.05)
        assert status["status"]=="completed",status
        assert len(calls)==2 and calls[0]==calls[1]
        assert "a single spiral" in calls[0][0] and "headphones" not in calls[0][0]
        result=status["result"]
        assert result["cost_usd"]==0
        img=Image.open(BytesIO(c.get("/api/files/"+result["preview"]).content))
        assert img.format=="PNG" and img.size==(1240,1653)
        layers=c.get("/api/logs/"+str(result["log_id"])).json()["scene"]["layers"]
        assert [l["type"] for l in layers]==["background","illustration","title","subtitle","decoration"]
        assert [l["z_index"] for l in layers]==list(range(len(layers)))
        assert len({l["id"] for l in layers})==len(layers)
        assert all({"rotation","opacity","content","locked","color"}<=l.keys() for l in layers)
        assert json.loads(json.dumps(layers))==layers


def test_selected_concept_survives_conflicting_title(tmp_path, monkeypatch):
    monkeypatch.setenv("IMAGE_PROVIDER", "openvino")
    app = create_app(tmp_path, False)
    base = "/api/projects/1"
    concept = dict(central_visual_idea="a curved line", transformation="line becomes a path",
                   visual_metaphor="growing public space", illustration_prompt="path with benches",
                   basis="highlights", rationale="outdoor meeting spaces", layout_proposal="below title")
    prompts = []

    def translate(url, *, json, **kwargs):
        prompts.append(json["messages"][0]["content"])
        scene = jobs.inference.Brief(specific_place_or_object="public garden",
                                    physical_feature_and_shape="curved path", visible_details="benches")
        return SimpleNamespace(text="raw", raise_for_status=lambda: None,
                               json=lambda: {"message": {"content": scene.model_dump_json()}})

    def draw(prompt, seed, timeout):
        prompts.append(prompt)
        raw = BytesIO()
        Image.new("RGB", (256, 256), "green").save(raw, format="PNG")
        return providers.Artwork(raw.getvalue(), {}, 0)

    monkeypatch.setattr(jobs.inference.httpx, "post", translate)
    monkeypatch.setattr(app.state.images, "generate", draw)
    with TestClient(app) as client:
        client.post("/api/projects", json={"title": "IELTS LISTENING"})
        with jobs.connect(tmp_path) as conn:
            conn.execute("INSERT INTO assets VALUES('p',1,'pdf','a','application/pdf',12,2,'now')")
            conn.execute("""INSERT INTO extracts VALUES('p','[{"page":2,"text":"outdoor"}]','now')""")
            for kind, inputs, result in [
                ("content", {"pdf":"p","pages":[2]}, {"topic":"urban parks","highlights":"outdoor"}),
                ("plan", {"content":1,"brand":0,"identity":None,"approved":[]},
                 {"concepts":[dict(concept, central_visual_idea="unused"), concept]}),
            ]:
                conn.execute("""INSERT INTO analyses(project_id,kind,inputs,model,prompt,result,duration_ms,created)
                             VALUES(1,?,?,'test','test',?,1,'now')""", (kind,json.dumps(inputs),json.dumps(result)))
        assert client.put(base+"/analysis/choice/2/1").status_code == 200
        data = dict(mode="selected", version=0, plan=2, position=1, subtitle="Test subtitle",
                    style="isometric", focus="soft sunlight")
        assert client.post(base+"/jobs", json=data).status_code == 202
        for _ in range(100):
            job = client.get(base+"/jobs/1").json()
            if job["status"] in ("completed","failed"):
                break
            time.sleep(.05)
        assert job["status"] == "completed", job["error"]
        assert all(word in prompts[0] for word in ("a curved line","line becomes a path","urban parks",
                                                   "growing public space","path with benches","soft sunlight"))
        assert all(word not in " ".join(prompts) for word in ("unused","LISTENING","Test subtitle","headphones"))
        assert "public garden, curved path, benches" in prompts[1]
        step = next(s for s in job["steps"] if s["name"]=="plan")
        assert step["concept"] == concept and step["evidence"] == "outdoor"
