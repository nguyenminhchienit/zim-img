"""Isolated inference process. Read one job from stdin, emit a PNG on stdout."""
import json
import sys

from PIL import Image
import openvino_genai as ov


def main():
    job = json.load(sys.stdin)
    pipeline = ov.Text2ImagePipeline(job["path"])
    pipeline.reshape(1, 512, 512, 8.0)
    pipeline.compile(job["device"])
    result = pipeline.generate(job["prompt"], width=512, height=512,
                               num_inference_steps=job["steps"], guidance_scale=8.0,
                               rng_seed=job["seed"])
    Image.fromarray(result.data[0]).save(sys.stdout.buffer, format="PNG")


if __name__ == "__main__":
    main()
