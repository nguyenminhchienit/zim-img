"""Per-run direction, separate from persistent brand rules."""
import io
import math
import re
from pathlib import Path
from statistics import median

from PIL import Image, ImageDraw, ImageFilter, ImageOps, ImageStat

# Visual vocabulary for language skills, independent of publisher or imprint.
SKILLS = (
    (r"\b(listening|luyện nghe|nghe hiểu|kỹ năng nghe)\b",
     "over-ear headphones framing a luminous sound waveform", r"headphones?|headset|sound ?waves?|audio|waveform|tai nghe|sóng âm|âm thanh"),
    (r"\b(speaking|luyện nói|kỹ năng nói)\b",
     "a studio microphone transforming into a speech bubble", r"microphone|speech|speaking|dialogue|conversation|hội thoại"),
    (r"\b(reading|đọc hiểu|luyện đọc)\b",
     "a magnifying lens bringing lines on an open page into focus", r"book|pages?|reading|lens|trang sách|đọc"),
    (r"\b(writing|luyện viết|kỹ năng viết)\b",
     "a fountain pen nib tracing a single ribbon of ink", r"pen|writing|ink|pencil|bút|viết"),
)


def anchor(title):
    matches = [(subject, signs) for pattern,subject,signs in SKILLS if re.search(pattern,title,re.I)]
    return matches[0] if len(matches)==1 else ("","")


def grounded_topic(title, subtitle, topic, focus=""):
    subject, signs = anchor(title)
    text = " ".join(topic.values()) if isinstance(topic, dict) else topic
    mismatch = bool(signs and not re.search(signs,text,re.I))
    return {"book_title":title, "subtitle":subtitle, "primary_subject":focus or subject,
            "concept":None if mismatch or focus else topic, "conflict":mismatch}


def art_prompt(topic, brief, style, brand_style, profile):
    styles = {"isometric":"Isometric vector icon", "flat":"Flat vector illustration",
              "watercolor":"Watercolor illustration", "auto":"Original editorial illustration"}
    subject = topic["primary_subject"]
    # Keep the subject at the start, ahead of the diffusion encoder's token limit.
    if subject and subject.isascii():
        text = subject
        if not topic["conflict"] and topic["concept"] is not None:
            text += ", " + brief[:160]
    else:
        text = brief
    if not brand_style and style=="isometric" and "illustration" not in text.casefold():
        brand_style="3d cartoon illustration, white background, clean minimal design"
    finish = ("isolated on pure white background, bright high key lighting, unlettered" if profile
              else "single focal point, clean edges, unlettered, no text, no logo, no watermark")
    return ", ".join(x for x in (styles[style]+" of "+text,brand_style,finish) if x)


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


def audio_stage():
    """An original editable plinth and waveform behind a listening-themed cutout."""
    canvas = Image.new("RGBA",(2000,1800))
    draw = ImageDraw.Draw(canvas)
    def diamond(y):
        return [(100,y),(1000,y-410),(1900,y),(1000,y+410)]
    draw.polygon(diamond(1360),fill=(0,0,25,57))
    draw.polygon([(100,1250),(1000,1660),(1900,1250),(1900,1310),(1000,1720),(100,1310)],"#94b2e3")
    draw.polygon([(100,1250),(1000,1660),(1000,1720),(100,1310)],"#c7daf5")
    draw.polygon(diamond(1250),"#f7fbff")
    draw.polygon([(220,1250),(1000,892),(1780,1250),(1000,1608)],"#e0edff")
    for i in range(59):
        x=72+32*i
        amp=12+int(118*(.48+.52*math.sin(i*.31))*(1.4+.6*math.cos(i*1.18)))
        draw.rounded_rectangle((x-8,634-amp,x+8,634+amp),8,fill="#5ddfff" if i%7 else "#ffc65c")
    for i in range(11):
        x,y=512+i*39,1320+i*18
        draw.ellipse((x,y,x+22,y+12),fill="#496ac9" if i>2 else "#f19833")
    for i in range(6):
        x,y=1370+i*53,1335-i*24
        draw.line((x,y,x+72,y+35),fill="#708ec8",width=10)
    shadow=Image.new("RGBA",canvas.size)
    ImageDraw.Draw(shadow).ellipse((515,1110,1485,1450),fill=(10,34,108,96))
    canvas.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(42)))
    out=io.BytesIO()
    canvas.resize((1100,990),Image.Resampling.LANCZOS).save(out,format="PNG")
    return out.getvalue()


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
