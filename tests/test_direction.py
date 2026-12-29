from PIL import Image, ImageDraw

from app.modules import direction


def test_reference_styling_keeps_visual_metaphor():
    brief = "a straight path bending into a public park with benches"
    for style in ("auto","isometric","flat","watercolor"):
        prompt = direction.art_prompt(brief,style,"pastel",{"left":.1})
        assert brief in prompt and "pastel" in prompt


def test_reference_layout_is_measured_per_file(tmp_path):
    for color in ("#223388","#990022"):
        source = Image.new("RGB",(200,280),color)
        draw = ImageDraw.Draw(source)
        draw.rectangle((20,40,115,59),fill="white")
        draw.rectangle((20,150,190,250),fill="#ffffff")
        path = tmp_path / "example.png"
        source.save(path)
        profile = direction.measure(path)
        assert profile["background"]==color
        assert profile["left"]==.1
        assert .5<profile["art_top"]<.56
