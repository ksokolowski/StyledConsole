"""Width model for VTE-based terminals (Ptyxis, GNOME Terminal).

VTE widths characters per-codepoint via wcwidth (GNOME/vte#2909): ZWJ
sequences render as separate glyphs and VS16 emoji render narrow. The
library must therefore measure with the legacy sum-of-parts model there,
or frame borders drift after every affected emoji.
"""

import os
from unittest import mock

import pytest

from styledconsole.utils.text import visual_width


@pytest.fixture()
def vte_env():
    """Ptyxis-like environment: xterm TERM plus VTE_VERSION marker."""
    env = {"TERM": "xterm-256color", "VTE_VERSION": "7802"}
    with mock.patch.dict(os.environ, env, clear=True):
        visual_width.cache_clear()
        yield
        visual_width.cache_clear()


@pytest.fixture()
def plain_xterm_env():
    """Same TERM without the VTE marker — must stay in standard mode."""
    with mock.patch.dict(os.environ, {"TERM": "xterm-256color"}, clear=True):
        visual_width.cache_clear()
        yield
        visual_width.cache_clear()


class TestVteWidthModel:
    def test_zwj_sequence_is_sum_of_parts(self, vte_env):
        # VTE draws man (2) + laptop (2) as separate glyphs
        assert visual_width("👨‍💻") == 4

    def test_zwj_family_is_sum_of_parts(self, vte_env):
        assert visual_width("👨‍👩‍👧") == 6

    def test_vs16_emoji_renders_narrow(self, vte_env):
        # VTE draws the text-presentation base glyph: 1 cell
        assert visual_width("❤️") == 1

    def test_plain_wide_emoji_still_two_cells(self, vte_env):
        assert visual_width("🚀") == 2

    def test_skin_tone_is_sum_of_parts(self, vte_env):
        # wave (2) + modifier drawn separately (2)
        assert visual_width("👋🏻") == 4

    def test_frame_lines_align_in_vte_mode(self, vte_env):
        from styledconsole import Console
        from styledconsole.policy import RenderPolicy

        console = Console(policy=RenderPolicy(color=False), width=60)
        rendered = console.render_frame("Dev: 👨‍💻 done ❤️", width=40)
        widths = {visual_width(line) for line in rendered.splitlines() if line.strip()}
        assert widths == {40}

    def test_xterm_without_vte_marker_stays_standard(self, plain_xterm_env):
        # Standard mode: ZWJ sequences are single width-2 glyphs
        assert visual_width("👨‍💻") == 2

    def test_modern_override_beats_vte_detection(self):
        env = {
            "TERM": "xterm-256color",
            "VTE_VERSION": "7802",
            "STYLEDCONSOLE_MODERN_TERMINAL": "1",
        }
        with mock.patch.dict(os.environ, env, clear=True):
            visual_width.cache_clear()
            try:
                assert visual_width("👨‍💻") == 2
            finally:
                visual_width.cache_clear()
