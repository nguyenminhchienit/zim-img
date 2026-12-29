"""Compose the initial portrait scene. Camera coordinates are in exported pixels."""
import io
import math
import unicodedata
from pathlib import Path

from fontTools.ttLib import TTFont
from PIL import Image, ImageColor, ImageDraw, ImageFont, ImageOps

from .quality import Layer, Scene


class LayoutError(Exception):
    pass


def dimensions(config, index):
    ratios = config["ratios"]
    if index is None:
        index = next((i for i, r in enumerate(ratios) if r["width"] < r["height"]), None)
    if index is None:
        if ratios:
            raise LayoutError("Hãy thêm một tỷ lệ dọc trong Thương hiệu.")
        return 1240, 1860
    if index < 0 or index >= len(ratios):
        raise LayoutError("Không tìm thấy tỷ lệ đã chọn.")
    ratio = ratios[index]
    if ratio["width"] >= ratio["height"]:
        raise LayoutError("Cần chọn một tỷ lệ bìa dọc.")
    return 1240, max(1241, round(1240*ratio["height"]/ratio["width"]))


def font_loader(root, key, text, bold):
    if not key:
        file = "arialbd.ttf" if bold else "arial.ttf"
        if not Path("C:/Windows/Fonts", file).exists():
            file = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
        return lambda size: ImageFont.truetype(file, size)
    try:
        with TTFont(root / "files" / key) as font:
            cmap = font.getBestCmap()
            missing = sorted({ch for ch in text if not ch.isspace() and ord(ch) not in cmap})
            if missing:
                raise LayoutError("Phông đã chọn thiếu ký tự " + " ".join(missing[:12]) + ". Hãy đổi phông.")
            font.flavor = None  # Expand WOFF/WOFF2 before handing the font to FreeType.
            data = io.BytesIO()
            font.save(data)
        return lambda size: ImageFont.truetype(io.BytesIO(data.getvalue()), size)
    except LayoutError:
        raise
    except Exception as exc:
        raise LayoutError("Không thể đọc phông chữ. Hãy thử tệp TTF hoặc OTF.") from exc


def typeset(loader, value, width, height, max_size):
    for size in range(max_size, 21, -2):
        font = loader(size)
        lines = []
        for word in value.split():
            if lines and font.getlength(lines[-1]+" "+word) <= width-5:
                lines[-1] += " "+word
            else:
                lines.append(word)
        line_height = math.ceil(size*1.31)
        if (lines and max(font.getlength(s) for s in lines) <= width-5
                and len(lines)*line_height <= height):
            return font, lines, line_height
    raise LayoutError("Văn bản không vừa vùng bố cục. Hãy rút ngắn chữ hoặc tăng kích thước vùng.")


def luminance(color):
    channels = [x/255 for x in ImageColor.getrgb(color)]
    linear = [x/12.92 if x <= .04045 else ((x+.055)/1.055)**2.4 for x in channels]
    return sum(x*c for x, c in zip(linear, (.2126, .7152, .0722)))


def compose(root, cfg, version, ratio, title, subtitle, key, font_key, profile=None):
    w, h = dimensions(cfg, ratio)
    if font_key and font_key not in cfg["fonts"]:
        raise LayoutError("Phông không thuộc phiên bản thương hiệu này.")
    font_key = font_key or next(iter(cfg["fonts"]), None)
    colors = [c["value"] for c in cfg["colors"]]
    bg = colors[0] if colors else profile["background"] if profile else "#f6f4ef"
    gradient_end = profile["end"] if profile and not colors else None
    light = luminance(bg)
    ink = max(colors[1:] or ["#121d2a", "#ffffff"], key=lambda c: abs(luminance(c)-light))
    accent = colors[2] if len(colors)>2 else ink
    warnings = []
    if not font_key:
        warnings.append("Chưa có phông thương hiệu. Đã dùng phông hệ thống.")
    logo_text = cfg["logo_text"] if cfg.get("logo_mode") == "text" else ""
    if not (logo_text or cfg["logo"]):
        warnings.append("Chưa có logo trong cấu hình nên bìa không có logo.")
    if (max(light, luminance(ink))+.05)/(min(light, luminance(ink))+.05) < 3:
        warnings.append("Chữ và nền ít tương phản. Hãy kiểm tra bảng màu.")
    regions = {v["role"]:v for v in cfg["regions"] if v.get("role")}

    def box(role, default):
        if role not in regions:
            return tuple(round(t) for t in default)
        r = regions[role]
        return tuple(round(r[k]*edge/100) for k,edge in zip(("x","y","width","height"),(w,h,w,h)))

    if gradient_end:
        gradient = Image.new("L",(256,256))
        gradient.putdata([round((x+y)/2) for y in range(256) for x in range(256)])
        sheet = ImageOps.colorize(gradient.resize((w,h)),bg,gradient_end)
    else:
        sheet = Image.new("RGB", (w,h), bg)
    draw = ImageDraw.Draw(sheet)
    layers = []
    def add(role, x, y, width, height, color=bg, **kw):
        layers.append(Layer(id=kw.pop("id",role), type=role, z_index=len(layers), x=x, y=y, width=width,
                            height=height, color=color, **kw))
    add("background",0,0,w,h,locked=True)
    # The square artwork retains its aspect ratio even on very tall or narrow books.
    margin = round(w*(profile["left"] if profile else .075))
    side = min(w-2*margin, round(h*.56))
    default_art = ((w-side)/2,h-side-margin,side,side)
    if profile:
        default_art = (.04*w,profile["art_top"]*h,.92*w,(profile["bottom"]-profile["art_top"])*h)
    left, top, aw, ah = box("illustration",default_art)
    if min(aw,ah) < 1:
        raise LayoutError("Vùng minh họa quá nhỏ.")
    with Image.open(root/"files"/key) as image:
        artwork = ImageOps.contain(image.convert("RGBA"),(aw,ah),Image.Resampling.LANCZOS)
    ax,ay = left+(aw-artwork.width)//2,top+(ah-artwork.height)//2
    sheet.paste(artwork, (ax,ay), artwork)
    add("illustration",ax,ay,*artwork.size,key=key)

    header = min(h-side-margin, round(w*.8))
    logo_h = round(header*.13) if logo_text or cfg["logo"] else 0
    start = round(header*.11)+logo_h
    if profile:
        start = round(h*profile["top"])
        header = round(max(start+120,top))
    sub_h = round(header*.2) if subtitle else 0
    title_h = round(header*.9)-sub_h-start
    def words(role, text, default, maximum):
        if not text:
            return
        text = unicodedata.normalize("NFC", text)
        x,y,bw,bh = box(role, default)
        bold = role=="title" and not font_key
        loader = font_loader(root,font_key,text,bold)
        font,lines,advance = typeset(loader,text,bw,bh,maximum)
        for i,line in enumerate(lines):
            draw.text((x,y+i*advance+round(.12*font.size)),line,fill=ink,font=font,anchor="lt")
        add(role,x,y,bw,len(lines)*advance,ink,text="\n".join(lines),font=font_key or "Arial",
            size=font.size,bold=bold)
    maximum = round(w*profile["size"]) if profile else round(w*.113)
    parts = title.split(maxsplit=1)
    if profile and "title" not in regions and len(parts)==2 and parts[0].isupper() and len(parts[0])<=10:
        first_h=min(round(maximum*1.32),int(title_h*.56))
        words("title",parts[0],(margin,start,w-2*margin,first_h),maximum)
        words("text",parts[1],(margin,start+first_h,w-2*margin,title_h-first_h),round(maximum*.65))
    else:
        words("title",title,(margin,start,w-2*margin,title_h),maximum)
    words("subtitle",subtitle,(margin,start+title_h,w-2*margin,sub_h),round(w*.046))
    if logo_text:
        text = unicodedata.normalize("NFC", logo_text)
        default_y = min(round(h*.06), round(start*.45)) if profile else round(header*.055)
        x,y,lw,lh = box("logo",(margin,default_y,w*.60,min(logo_h,start-default_y)))
        loader = font_loader(root,font_key,text,not font_key)
        for size in range(min(round(w*.038),lh), 7, -1):
            font = loader(size)
            width = math.ceil(font.getlength(text))
            height = math.ceil(size*1.16)
            if width <= lw and height <= lh:
                draw.text((x,y+round(.12*size)),text,fill=ink,font=font,anchor="lt")
                add("logo",x,y,width,height,ink,text=text,font=font_key or "Arial",
                    size=size,bold=not font_key,locked=True)
                break
        else:
            raise LayoutError("Logo chữ không vừa một dòng. Hãy rút ngắn nội dung hoặc mở rộng vùng Logo.")
    elif cfg["logo"]:
        default_logo=(margin,round(h*.06),w*.30,h*.065) if profile else (margin,round(header*.055),w*.24,logo_h)
        x,y,lw,lh = box("logo",default_logo)
        if min(lw,lh)<1:
            raise LayoutError("Vùng logo quá nhỏ.")
        with Image.open(root/"files"/cfg["logo"]) as img:
            logo = ImageOps.contain(img.convert("RGBA"),(lw,lh),Image.Resampling.LANCZOS)
        if profile and "logo" not in regions:
            pixels=[v for v in logo.getdata() if v[3]>160]
            if pixels:
                dark=sum(max(v[:3])<105 for v in pixels)/len(pixels)
                if dark>.25 and light<.25:
                    pad=round(w*.009)
                    plate=(x-pad,y-pad,x+logo.width+pad-1,y+logo.height+pad-1)
                    draw.rectangle(plate,fill="#ffffff")
                    add("decoration",x-pad,y-pad,logo.width+pad*2,logo.height+pad*2,
                        "#ffffff",id="logo-plate",locked=True)
        sheet.paste(logo,(x,y),logo)
        add("logo",x,y,*logo.size,key=cfg["logo"],locked=True)
    x,y,dw,dh = box("decoration",(w-margin-w*.12,header*.07,w*.12,w*.008))
    if min(dw,dh)<1:
        raise LayoutError("Vùng trang trí quá nhỏ.")
    if not profile or "decoration" in regions:
        draw.rectangle((x,y,x+dw-1,y+dh-1),fill=accent)
        add("decoration",x,y,dw,dh,accent)
    scene = Scene(width=w,height=h,background=bg,gradient_end=gradient_end,layers=layers,version=version)
    for i,a in enumerate(layers[1:],1):
        for b in layers[i+1:]:
            if (a.id,b.id) in (("logo-plate","logo"),("image","illustration")):
                continue
            if (max(a.x,b.x)<min(a.x+a.width,b.x+b.width) and
                    max(a.y,b.y)<min(a.y+a.height,b.y+b.height)):
                warnings.append("Một số lớp chồng nhau. Hãy kiểm tra các vùng bố cục đã gán.")
    output = io.BytesIO()
    sheet.save(output,format="PNG")
    return scene,output.getvalue(),list(dict.fromkeys(warnings))
