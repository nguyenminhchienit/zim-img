"""Fetch only the OpenVINO text-to-image pipeline, never executable repository code."""
import hashlib
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

REPO = "OpenVINO/LCM_Dreamshaper_v7-int8-ov"
REVISION = "340a03e5488f36f7f222e6efa29819850ad7e4be"
OUTPUT = Path(__file__).resolve().parent / "models" / REPO.split("/")[-1]
PREFIXES = ("text_encoder/", "tokenizer/", "unet/", "vae_decoder/", "scheduler/")


def fetch(entry):
    name = entry["path"]
    if name != "model_index.json" and not name.startswith(PREFIXES):
        return
    if ".." in name or "\\" in name or entry["type"] != "file":
        return
    destination = OUTPUT / name
    destination.parent.mkdir(parents=True, exist_ok=True)
    tmp = destination.with_suffix(destination.suffix + ".part")
    expected = entry.get("lfs", {}).get("oid")

    def valid(path):
        if not path.exists() or path.stat().st_size != entry["size"]:
            return False
        with path.open("rb") as f:
            return not expected or hashlib.file_digest(f, "sha256").hexdigest() == expected

    if valid(destination):
        return
    for attempt in range(3):
        try:
            url = f"https://huggingface.co/{REPO}/resolve/{REVISION}/{name}"
            with httpx.stream("GET", url, follow_redirects=True, timeout=120) as stream:
                stream.raise_for_status()
                with tmp.open("wb") as f:
                    for block in stream.iter_bytes(1024 * 1024):
                        f.write(block)
            if not valid(tmp):
                raise OSError(f"Incomplete download: {name}")
            tmp.replace(destination)
            print("OK", name, entry["size"], flush=True)
            return
        except (httpx.HTTPError, OSError):
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)


if __name__ == "__main__":
    response = httpx.get(f"https://huggingface.co/api/models/{REPO}/tree/{REVISION}",
                         params={"recursive": "true"}, timeout=60)
    response.raise_for_status()
    with ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(fetch, response.json()))
    mask = OUTPUT.parent / "u2netp.onnx"
    digest = "309c8469258dda742793dce0ebea8e6dd393174f89934733ecc8b14c76f4ddd8"
    if not mask.exists() or hashlib.sha256(mask.read_bytes()).hexdigest()!=digest:
        model = httpx.get("https://github.com/danielgatis/rembg/releases/download/v0.0.0/u2netp.onnx",
                          follow_redirects=True, timeout=90)
        model.raise_for_status()
        if hashlib.sha256(model.content).hexdigest()!=digest:
            raise OSError("Invalid U2NetP model")
        mask.write_bytes(model.content)
    print(OUTPUT)
