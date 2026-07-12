"""Regression tests for HTML attribute-context injection (2026-07-12 review).

Element content was always html.escape()d, but style=""/class="" attribute
interpolation accepted raw user strings from Style.color/background and
Frame.effect/border — reachable from untrusted declarative JSON/YAML.
"""

from styledconsole.model import Frame, Style, Text
from styledconsole.rendering import HTMLRenderer


def test_style_color_attribute_breakout_neutralized():
    payload = 'red" onmouseover="alert(1)'
    out = HTMLRenderer().render(Text(content="hi", style=Style(color=payload)))
    assert "onmouseover" not in out


def test_style_background_attribute_breakout_neutralized():
    payload = 'blue" autofocus onfocus="alert(1)'
    out = HTMLRenderer().render(Text(content="hi", style=Style(background=payload)))
    assert "onfocus" not in out


def test_effect_class_attribute_breakout_neutralized():
    payload = '"><script>alert(1)</script>'
    renderer = HTMLRenderer(style_mode="classes")
    out = renderer.render(Frame(content=Text(content="x"), effect=payload))
    assert "<script>" not in out
    assert 'class="styled-frame' in out


def test_border_class_attribute_breakout_neutralized():
    payload = 'x" onclick="alert(1)'
    renderer = HTMLRenderer(style_mode="classes")
    out = renderer.render(Frame(content=Text(content="x"), border=payload))
    # The dangerous part is escaping the attribute; the squashed token may
    # keep harmless letters, but no quote from the payload may survive.
    assert payload not in out
    assert 'onclick="' not in out


def test_legitimate_styles_still_render():
    out = HTMLRenderer().render(
        Text(content="hi", style=Style(color="red", background="#00ff00"))
    )
    assert "color: red" in out
    assert "background-color: #00ff00" in out


def test_legitimate_effect_class_still_renders():
    out = HTMLRenderer(style_mode="classes").render(
        Frame(content=Text(content="x"), effect="fire")
    )
    assert 'effect-fire' in out
