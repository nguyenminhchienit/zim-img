"""Illustration providers accept only a text prompt and a seed, never reference images."""
import base64
import json
import logging
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import httpx

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MODEL = "LCM_Dreamshaper_v7-int8-ov"


class ProviderError(Exception):
    def __init__(self, message, transient=False):
        super().__init__(message)
        self.transient = transient


@dataclass
class Artwork:
    image: bytes
    metadata: dict
    cost_usd: float | None


class ImageProvider(Protocol):
    name: str
    model: str
    def generate(self, prompt: str, seed: int, timeout: int) -> Artwork: ...


class OpenVINO:
    name = "openvino"

    def __init__(self):
        self.model = os.getenv("IMAGE_MODEL", DEFAULT_MODEL)
        self.path = ROOT / "models" / self.model
        self.device = os.getenv("IMAGE_DEVICE", "CPU")
        self.steps = min(30, max(1, int(os.getenv("IMAGE_STEPS", "5"))))

    def generate(self, prompt, seed, timeout):
        if not (self.path / "model_index.json").is_file():
            raise ProviderError("Chưa có mô hình ảnh. Chạy python download_model.py trên máy chủ.")
        options = {"seed": seed, "device": self.device, "steps": self.steps}
        payload = json.dumps(dict(options, path=str(self.path), prompt=prompt)).encode()
        try:
            proc = subprocess.run([sys.executable, "-m", "app.image_worker"], cwd=ROOT,
                                  input=payload, capture_output=True, timeout=timeout,
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except subprocess.TimeoutExpired as exc:
            raise ProviderError("Quá thời gian tạo ảnh. Kiểm tra IMAGE_TIMEOUT.", True) from exc
        if proc.returncode or not proc.stdout.startswith(b"\x89PNG"):
            logging.error("OpenVINO: %s", proc.stderr[-1600:].decode(errors="replace"))
            raise ProviderError("Không chạy được OpenVINO. Kiểm tra mô hình, thiết bị và thư viện trong .venv.")
        return Artwork(proc.stdout, options, 0.0)


class OpenAI:
    name = "openai"

    def __init__(self, state):
        self.model = state.model
        self.key = state.key

    def generate(self, prompt, seed, timeout):
        if not self.key:
            raise ProviderError("Thiếu khóa API. Chọn IMAGE_PROVIDER=openvino để chạy cục bộ.")
        try:
            reply = httpx.post("https://api.openai.com/v1/images/generations",
                               headers={"Authorization": f"Bearer {self.key}"},
                               json={"model": self.model, "prompt": prompt, "size": "1024x1024", "n": 1},
                               timeout=timeout)
            reply.raise_for_status()
            body = reply.json()
            raw = base64.b64decode(body["data"][0]["b64_json"], validate=True)
            return Artwork(raw, {"usage": body.get("usage")}, None)
        except httpx.HTTPStatusError as exc:
            code = exc.response.status_code
            raise ProviderError(f"Dịch vụ ảnh báo lỗi HTTP {code}.", code == 429) from exc
        except (httpx.HTTPError, ValueError, LookupError, TypeError) as exc:
            raise ProviderError("Không nhận được ảnh hợp lệ từ dịch vụ.") from exc


def provider(state) -> ImageProvider:
    name = os.getenv("IMAGE_PROVIDER", "openvino").lower()
    if name == "openvino":
        return OpenVINO()
    if name == "openai":
        return OpenAI(state)
    raise ValueError("IMAGE_PROVIDER must be openvino or openai")
