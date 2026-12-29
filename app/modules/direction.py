"""Per-run direction, separate from persistent brand rules."""
import io
from pathlib import Path
from statistics import median

from PIL import Image, ImageDraw, ImageFilter, ImageOps, ImageStat


def art_prompt(brief, style, brand_style, profile):
    """Style the translated concept without introducing a new subject."""
    styles = {"isometric":"Isometric 3D miniature diorama", "flat":"Flat vector illustration",
              "watercolor":"Watercolor illustration", "auto":"Original editorial illustration"}
    finish = ("isolated on pure white background, clean edges, unlettered" if profile
              else "single focal point, clean edges, unlettered, no text, no logo, no watermark")
    return ", ".join(x for x in (styles[style]+" of "+brief.rstrip(". ,"), brand_style, finish) if x)


def hex_rgb(values):
    return "#%02x%02x%02x" % tuple(int(c) for c in values)


def measure(path):
    """Sample the margins, text bands and artwork extent, without reusing source pixels."""
    with Image.open(path) as source:
        image = ImageOps.exif_transpose(source).convert("RGB").resize((200,280))
    w,h=image.size
    pixels=image.load()
    def sample(box):
        return ImageStat.Stat(image.crop(box)).median
    start=sample((5,6,19,22))
    end=sample((176,260,195,274))
    lines=[]
    for y in range(8, int(.48*h)):
        line_bg=sample((2,y,10,y+1))
        xs=[x for x in range(10,160) if sum(abs(a-b) for a,b in zip(pixels[x,y],line_bg))>330]
        if len(xs)<6:
            continue
        if not lines or y>lines[-1][-1][0]+2:
            lines.append([])
        lines[-1].append((y,xs))
    bands=[b for b in lines if len(b)>=3]
    primary=max(bands,key=len,default=[])
    left,top,size=.08,.12,.13
    if primary and len(primary)<.14*h:
        left=max(.045,min(.24,median(xs[0] for _,xs in primary)/w))
        top=min(.23,max(.05,primary[0][0]/h))
        size=max(.09,min(.18,len(primary)/w*1.35))
    # Measure lower-page visual mass independently of the typographic block.
    counts=[]
    for y in range(h//3,h):
        bg=sample((1,y,6,y+1))
        count=sum(sum(abs(a-b) for a,b in zip(pixels[x,y],bg))>210 for x in range(8,w-8))
        if count>w*.22:
            counts.append(y/h)
    bottom=min(.98,max(.87,max(counts,default=.94)))
    return {"background":hex_rgb(start), "end":hex_rgb(end), "left":round(left,3),
            "top":round(top,3), "size":round(size,3), "bottom":round(bottom,3),
            "art_top":round(min(.58,max(.36,min(counts,default=.42))),3)}


def foreground(image, model):
    """U²-NetP outputs a saliency map. Only infer on the newly generated artwork."""
    import numpy as np
    import onnxruntime as ort

    settings = ort.SessionOptions()
    settings.intra_op_num_threads = 2
    session = ort.InferenceSession(str(model), settings, providers=["CPUExecutionProvider"])
    rgb = np.asarray(image.convert("RGB").resize((320,320)),dtype=np.float32)
    normalized = (rgb/max(float(rgb.max()),1)-[.485,.456,.406])/[.229,.224,.225]
    batch = normalized.transpose(2,0,1)[None].astype(np.float32)
    prediction = session.run([session.get_outputs()[0].name], {session.get_inputs()[0].name:batch})[0][0,0]
    matte = np.clip((prediction-.12)/.76,0,1)
    return Image.fromarray((255*matte).astype(np.uint8)).resize(image.size,Image.Resampling.LANCZOS)


def isolate(data):
    """Make a light, border-connected studio backdrop transparent. Preserve white interior details."""
    with Image.open(io.BytesIO(data)) as source:
        image=source.convert("RGBA")
    model = Path(__file__).resolve().parents[2]/"models"/"u2netp.onnx"
    if model.is_file():
        alpha = foreground(image,model)
        if 25 < ImageStat.Stat(alpha).mean[0] < 225:
            image.putalpha(alpha)
            output=io.BytesIO()
            image.crop(alpha.point(lambda x:255 if x>64 else 0).getbbox()).save(output,format="PNG")
            return output.getvalue(),True
    w,h=image.size
    low=ImageOps.grayscale(image.convert("RGB"))
    mask=low.point(lambda v: 255 if v>222 else 0)
    # Do not cut into photographs or images with a busy background.
    edges=[mask.getpixel((x,y)) for x in range(0,w,8) for y in (0,h-1)]
    edges += [mask.getpixel((x,y)) for y in range(0,h,8) for x in (0,w-1)]
    if sum(edges)/len(edges)<170:
        return data,False
    padded=ImageOps.expand(mask,border=1,fill=255)
    ImageDraw.floodfill(padded,(0,0),125)
    alpha=padded.crop((1,1,w+1,h+1)).point(lambda v:0 if v==125 else 255)
    if not 30<ImageStat.Stat(alpha).mean[0]<225:
        return data,False
    alpha=alpha.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(.7))
    image.putalpha(alpha)
    image=image.crop(alpha.getbbox())
    output=io.BytesIO()
    image.save(output,format="PNG")
    return output.getvalue(),True
