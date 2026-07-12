"""Cross-feature smoke matrix.

End-to-end "does it render without crashing" coverage for every registered
effect, border, built-in template, and theme, through both the object
pipeline (TerminalRenderer/HTMLRenderer) and the Console facade, plus a
corpus of declarative-layer inputs and width invariants.

Known bugs found in the 2026-07-12 review are marked xfail(strict=True)
with the remediation phase that fixes them; strict mode forces the marker
to be removed in the same phase the fix lands.
"""

import io
import os
from unittest import mock

import pytest

from styledconsole import Console
from styledconsole.core.theme import THEMES
from styledconsole.declarative import create
from styledconsole.declarative.templates import get_builtin_registry
from styledconsole.effects import EFFECTS
from styledconsole.model import Frame, Text
from styledconsole.rendering import HTMLRenderer, TerminalRenderer

# The only effect names the object-pipeline terminal renderer resolves today
# (rendering/terminal.py:_resolve_effect_style); every other registry name
# crashes with MissingStyle until phase 1/3.
_TERMINAL_SAFE_EFFECTS = {
    "ocean",
    "fire",
    "forest",
    "sunset",
    "steel",
    "rainbow",
    "neon",
    "aurora",
}

_ALL_EFFECTS = sorted(EFFECTS.keys())
_RENDERER_BORDERS = ["solid", "rounded", "heavy", "double", "simple", "minimal", "none"]
_SCHEMA_BORDERS = [
    "solid",
    "rounded",
    "double",
    "heavy",
    "thick",
    "rounded_thick",
    "ascii",
    "minimal",
    "dots",
]
_ALL_BORDERS = sorted(set(_RENDERER_BORDERS) | set(_SCHEMA_BORDERS))

_SAMPLE_VALUES = {
    "rows": [["key", "value"]],
    "columns": ["A", "B"],
    "items": [{"type": "text", "content": "item"}],
    "gap": 1,
    "padding": 1,
}


def _sample_frame(**kwargs):
    return Frame(content=Text(content="smoke"), **kwargs)


def _render_terminal(obj):
    TerminalRenderer().render(obj, target=io.StringIO())


def _render_html(obj):
    assert HTMLRenderer().render(obj)


@pytest.fixture()
def clean_width_cache():
    from styledconsole.utils.text import visual_width

    visual_width.cache_clear()
    yield
    visual_width.cache_clear()


# ---------------------------------------------------------------- effects


@pytest.mark.parametrize("name", _ALL_EFFECTS)
def test_effect_object_pipeline_terminal(name):
    _render_terminal(_sample_frame(effect=name))


@pytest.mark.parametrize("name", _ALL_EFFECTS)
def test_effect_object_pipeline_html(name):
    _render_html(_sample_frame(effect=name))


@pytest.mark.parametrize("name", _ALL_EFFECTS)
def test_effect_console_facade(name, capsys):
    Console().frame("smoke", effect=name)
    assert capsys.readouterr().out


# ---------------------------------------------------------------- borders


@pytest.mark.parametrize("border", _ALL_BORDERS)
def test_border_object_pipeline_terminal(border):
    _render_terminal(_sample_frame(border=border))


@pytest.mark.parametrize("border", _ALL_BORDERS)
def test_border_object_pipeline_html(border):
    _render_html(_sample_frame(border=border))


# ---------------------------------------------------------------- templates


def _template_params():
    registry = get_builtin_registry()
    for name in registry.list_templates():
        template = registry.get(name)
        kwargs = {
            v.name: _SAMPLE_VALUES.get(v.name, "smoke")
            for v in template.get_variables()
            if v.required
        }
        yield pytest.param(name, kwargs, id=name)


@pytest.mark.parametrize("name,kwargs", _template_params())
def test_builtin_template_renders(name, kwargs, capsys):
    Console().render_template(name, **kwargs)
    assert capsys.readouterr().out


# ---------------------------------------------------------------- themes


@pytest.mark.parametrize("name", sorted(THEMES.keys()))
def test_theme_renders(name, capsys):
    Console(theme=name).frame("smoke", title="t")
    assert capsys.readouterr().out


# ---------------------------------------------------------------- declarative corpus


def test_declarative_inferred_banner():
    create({"text": "HI", "font": "slant"})


def test_declarative_typed_nested_children():
    create({"type": "frame", "content": {"type": "vertical", "children": ["a", "b"]}})


@pytest.mark.parametrize(
    "payload",
    [
        pytest.param({"type": "text", "content": "x"}, id="text"),
        pytest.param(
            {"type": "frame", "content": {"type": "text", "content": "x"}, "title": "t"},
            id="frame",
        ),
        pytest.param({"type": "table", "columns": ["A"], "rows": [["1"]]}, id="table"),
        pytest.param(
            {"type": "layout", "children": [{"type": "text", "content": "x"}]}, id="layout"
        ),
        pytest.param({"type": "group", "children": [{"type": "text", "content": "x"}]}, id="group"),
    ],
)
def test_declarative_round_trip(payload):
    obj = create(payload)
    again = create(obj.to_dict())
    assert type(again) is type(obj)


# ---------------------------------------------------------------- width invariants


def test_regional_indicator_flag_width(clean_width_cache):
    from styledconsole.utils.text import visual_width

    assert visual_width("🇵🇱") == 2
    assert visual_width("🇵🇱🇺🇸") == 4


def test_truncation_never_exceeds_target(clean_width_cache):
    from styledconsole.utils.text import truncate_to_width, visual_width

    with mock.patch.dict(os.environ, {"STYLEDCONSOLE_MODERN_TERMINAL": "1"}):
        truncated = truncate_to_width("❤️" * 10, 10)
        assert visual_width(truncated) <= 10
        assert "‍" not in truncated[-1:]


# ------------------------------------------------------- field parity


def test_frame_align_changes_terminal_output():
    from styledconsole.rendering import RenderContext

    ctx = RenderContext(width=40)
    left = TerminalRenderer().render_to_string(
        Frame(content=Text(content="x"), width=20), context=ctx
    )
    right = TerminalRenderer().render_to_string(
        Frame(content=Text(content="x"), width=20, align="right"), context=ctx
    )
    assert left != right


def test_layout_items_alias_creates_children():
    obj = create({"type": "layout", "items": [{"type": "text", "content": "x"}]})
    assert len(obj.children) == 1


def test_html_frame_subtitle_and_width_render():
    out = HTMLRenderer().render(Frame(content=Text(content="x"), subtitle="sub", width=30))
    assert "sub" in out
    assert "width: 30ch" in out


def test_solid_and_rounded_borders_differ():
    solid = TerminalRenderer().render_to_string(Frame(content=Text(content="x"), border="solid"))
    rounded = TerminalRenderer().render_to_string(
        Frame(content=Text(content="x"), border="rounded")
    )
    assert solid != rounded
