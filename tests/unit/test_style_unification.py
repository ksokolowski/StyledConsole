"""Regression tests for effect/style unification (2026-07-12 review, phase 3)."""

import io
import sys

import pytest

from styledconsole import Console
from styledconsole.core.context import StyleContext
from styledconsole.core.rendering_engine import RenderingEngine
from styledconsole.policy import RenderPolicy


@pytest.fixture()
def captured_console(monkeypatch):
    """A Console whose Rich backend writes to a StringIO we can inspect."""
    buffer = io.StringIO()
    monkeypatch.setattr(sys, "stdout", buffer)
    console = Console(policy=RenderPolicy.full())
    return console, buffer


def _ansi_truecolor(s: str) -> bool:
    return "\x1b[38;2" in s


class TestEffectThroughGroups:
    def test_effect_is_not_dropped_inside_group(self, captured_console):
        console, buffer = captured_console
        with console.group():
            console.frame("Hello", effect="fire")
        assert _ansi_truecolor(buffer.getvalue())

    def test_inherit_style_border(self, captured_console):
        console, buffer = captured_console
        with console.group(border="heavy", inherit_style=True):
            console.frame("X")
        assert "┏" in buffer.getvalue()

    def test_explicit_border_beats_inheritance(self, captured_console):
        console, buffer = captured_console
        with console.group(border="heavy", inherit_style=True):
            console.frame("X", border="double")
        assert "╔" in buffer.getvalue()


class TestTextMarkup:
    def test_markup_parsed_without_style_kwargs(self, captured_console):
        console, buffer = captured_console
        console.text("[bold]Hi[/]")
        assert "[bold]" not in buffer.getvalue()

    def test_markup_parsed_with_style_kwargs(self, captured_console):
        console, buffer = captured_console
        console.text("[bold]Hi[/]", color="red")
        out = buffer.getvalue()
        assert "[bold]" not in out
        assert "Hi" in out


class TestRenderingEngine:
    def test_long_title_truncated_not_dropped(self):
        from rich.console import Console as RichConsole

        engine = RenderingEngine(RichConsole(file=io.StringIO(), force_terminal=True))
        ctx = StyleContext(title="AVeryLongTitleIndeed", width=12)
        out = engine.render_frame_to_string("x", context=ctx)
        top = out.split("\n")[0]
        # Some prefix of the title must survive in the top border
        assert "AVe" in top

    def test_content_gradient_respects_color_policy(self):
        from rich.console import Console as RichConsole

        engine = RenderingEngine(
            RichConsole(file=io.StringIO(), force_terminal=True),
            policy=RenderPolicy(color=False),
        )
        ctx = StyleContext(start_color="red", end_color="blue")
        out = engine.render_frame_to_string("hello", context=ctx)
        assert "\x1b[38;2" not in out
