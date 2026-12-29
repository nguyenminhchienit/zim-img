from PIL import Image, ImageDraw

from app.modules import direction


def test_skill_takes_precedence_over_example_passage():
    topic = direction.grounded_topic("IELTS LISTENING", "", {"central_visual_idea":"urban development"})
    assert topic["conflict"] and topic["concept"] is None
    prompt = direction.art_prompt(topic,"a city park","isometric","",{"left":.1})
    assert "headphones" in prompt and "city park" not in prompt
    reading = direction.grounded_topic("IELTS Reading", "", "exploring an open book")
    assert not reading["conflict"] and "book" in reading["concept"]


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
