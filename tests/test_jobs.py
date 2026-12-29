from io import BytesIO
import json
import time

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
        with db(request) as conn:
            key=conn.execute("""INSERT INTO analyses(project_id,kind,inputs,model,prompt,
                duration_ms,created) VALUES(1,'brief','{}','test','brief',1,'now')""").lastrowid
        return key,"a single spiral"

    monkeypatch.setattr(app.state.images,"generate",generate)
    monkeypatch.setattr(jobs,"prepare_prompt",brief)
    monkeypatch.setattr(jobs,"concepts",lambda *args: (
        {"title":"Title","subtitle":"Subtitle"},
        dict(central_visual_idea="wave",transformation="spiral",illustration_prompt="wave"),{}))
    with TestClient(app) as c:
        c.post("/api/projects",json={"title":"Book"})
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
