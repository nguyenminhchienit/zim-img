from types import SimpleNamespace

import pymupdf
from fastapi.testclient import TestClient

from app.main import create_app
from app.modules import inference


def test_cover_exclusion_permission_and_log(tmp_path, monkeypatch):
    monkeypatch.setenv("OLLAMA_TEXT_MODEL", "qwen3-vl:2b-instruct")
    client = TestClient(create_app(tmp_path, False))
    client.post("/api/projects", json={"title": "Book"})
    base = "/api/projects/1"
    with pymupdf.open() as doc:
        for text in ("COVER_PRIVATE", "Lesson two", "SKIP_THIS_PAGE"):
            doc.new_page().insert_text((40, 80), text)
        pdf = client.post(base+"/files/pdf", files={"file": ("sample.pdf", doc.tobytes())}).json()
    selection = {"pdf": pdf["id"], "pages": [1, 2]}
    assert client.post(base+"/extract", json=selection).status_code == 422
    selection["pages"] = [2]
    assert client.post(base+"/extract", json=selection).json()[0]["text"] == "Lesson two"

    def local_model(url, *, json, **kwargs):
        assert url.startswith("http://127.0.0.1:")
        msg = json["messages"][0]
        assert "images" not in msg
        assert "Lesson two" in msg["content"]
        assert "COVER_PRIVATE" not in msg["content"] and "SKIP_THIS_PAGE" not in msg["content"]
        body = inference.Content(**{k:"lesson" for k in inference.Content.model_fields})
        return SimpleNamespace(text="raw", raise_for_status=lambda:None, json=lambda:{
            "message":{"content":body.model_dump_json()}, "prompt_eval_count":33, "eval_count":55})

    monkeypatch.setattr(inference.httpx, "post", local_model)
    assert client.post(base+"/analysis/identity", json={"references":[pdf["id"]],"permitted":True}).status_code == 422
    assert client.post(base+"/analysis/content", json=selection).status_code == 422
    result = client.post(base+"/analysis/content", json=dict(selection,content_only=True))
    assert result.status_code == 200
    log = client.get(base+"/analysis/runs/1").json()
    assert log["response"] == "raw" and log["input_tokens"] == 33 and log["output_tokens"] == 55
    assert "COVER_PRIVATE" not in log["prompt"]
    assert client.get(base+"/analysis").json()["content"]["id"] == 1
    client.post(base+"/extract", json=dict(selection,pages=[3]))
    assert client.get(base+"/analysis").json()["content"] is None
