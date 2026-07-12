"""Width model for VTE-based terminals (Ptyxis, GNOME Terminal).

VTE advances the cursor per codepoint (GNOME/vte#2909): zero-width for
combining marks/ZWJ/VS16, two cells for East-Asian Wide, one otherwise.
The "vte" width mode emulates that algorithm exactly; these tests verify
the emulation and, property-style, that every icon and a rich emoji
corpus measure identically to what VTE will render — which is precisely
the condition for frame borders to stay aligned.
"""

import os
import unicodedata
from typing import ClassVar
from unittest import mock

import pytest

from styledconsole.utils.text import visual_width


def vte_render_width(text: str) -> int:
    """Reference emulation of VTE's cursor advance for a string.

    Independent reimplementation (kept deliberately separate from the
    library's _grapheme_width_vte) of VTE's per-codepoint algorithm:
    g_unichar_iszerowidth -> 0, g_unichar_iswide (EAW W/F) -> 2, else 1.
    """
    width = 0
    for char in text:
        cp = ord(char)
        if cp != 0x00AD and (unicodedata.category(char) in ("Mn", "Me", "Cf") or cp == 0x200B):
            continue
        width += 2 if unicodedata.east_asian_width(char) in ("W", "F") else 1
    return width


@pytest.fixture()
def vte_env():
    """Ptyxis-like environment: xterm TERM plus VTE_VERSION marker."""
    env = {"TERM": "xterm-256color", "VTE_VERSION": "7802"}
    with mock.patch.dict(os.environ, env, clear=True):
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
        assert visual_width("❤️") == 1

    def test_flag_is_two_narrow_regional_indicators(self, vte_env):
        # EAW=Neutral in GLib/VTE: 1 cell per RI (wcwidth wrongly says 2)
        assert visual_width("🇵🇱") == 2

    def test_text_presentation_symbols_are_narrow(self, vte_env):
        # EAW=Neutral symbols render 1 cell even though emoji.is_emoji
        # classifies them as emoji
        for symbol in ("⚠", "☀", "✔", "★", "♻"):
            assert visual_width(symbol) == vte_render_width(symbol), symbol

    def test_plain_wide_emoji_still_two_cells(self, vte_env):
        assert visual_width("🚀") == 2

    def test_skin_tone_is_sum_of_parts(self, vte_env):
        assert visual_width("👋🏻") == 4

    def test_keycap_sequence(self, vte_env):
        # digit(1) + VS16(0) + combining keycap(0)
        assert visual_width("1️⃣") == vte_render_width("1️⃣") == 1


class TestVteCorpusAlignment:
    """Property tests: our measurement must equal VTE's rendering."""

    CORPUS: ClassVar[list[str]] = [
        "👨‍💻",
        "👩‍🎨",
        "🧑‍🔬",
        "👨‍🚀",
        "🏳️‍🌈",
        "👨‍👩‍👧",
        "👨‍👩‍👧‍👦",
        "❤️",
        "⚠️",
        "☀️",
        "✔️",
        "1️⃣",
        "#️⃣",
        "🇵🇱",
        "🇺🇸",
        "🇯🇵",
        "🇪🇺",
        "👋🏻",
        "👍🏿",
        "🤝🏽",
        "🚀",
        "🎨",
        "✅",
        "❌",
        "⚠",
        "☀",
        "✔",
        "★",
        "♻",
        "☰",
        "Status: ✅ done 🚀",
        "Mixed ⚠️ text 🇵🇱 here",
    ]

    def test_every_corpus_entry_measures_like_vte_renders(self, vte_env):
        mismatches = [
            (entry, visual_width(entry), vte_render_width(entry))
            for entry in self.CORPUS
            if visual_width(entry) != vte_render_width(entry)
        ]
        assert not mismatches, f"width model diverges from VTE: {mismatches}"

    def test_every_registered_icon_measures_like_vte_renders(self, vte_env):
        from styledconsole import icons

        mismatches = []
        for name in icons.list_icons():
            emoji_char = getattr(icons, name).emoji
            ours, vtes = visual_width(emoji_char), vte_render_width(emoji_char)
            if ours != vtes:
                mismatches.append((name, emoji_char, ours, vtes))
        assert not mismatches, f"icons diverge from VTE rendering: {mismatches[:10]}"

    def test_emoji_frames_align_under_vte(self, vte_env):
        from styledconsole import Console
        from styledconsole.policy import RenderPolicy
        from styledconsole.utils.text import strip_ansi

        console = Console(policy=RenderPolicy(color=False), width=80)
        for entry in self.CORPUS:
            rendered = console.render_frame(f"x {entry} y", title="t", width=44)
            widths = {
                vte_render_width(strip_ansi(line)) for line in rendered.splitlines() if line.strip()
            }
            assert widths == {44}, f"frame misaligned in VTE for {entry!r}: {widths}"


class TestVteDetectionBoundaries:
    def test_xterm_without_vte_marker_stays_standard(self):
        with mock.patch.dict(os.environ, {"TERM": "xterm-256color"}, clear=True):
            visual_width.cache_clear()
            try:
                assert visual_width("👨‍💻") == 2
            finally:
                visual_width.cache_clear()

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


class TestRawRichAlignmentUnderVte:
    """Raw Rich renderables printed through Console must align in VTE."""

    def test_raw_rich_table_with_emoji_aligns(self, monkeypatch):
        import io

        monkeypatch.setenv("VTE_VERSION", "7802")
        monkeypatch.setenv("TERM", "xterm-256color")
        monkeypatch.delenv("TERM_PROGRAM", raising=False)
        visual_width.cache_clear()
        try:
            from rich.table import Table

            from styledconsole import Console
            from styledconsole.policy import RenderPolicy
            from styledconsole.utils.text import strip_ansi

            buffer = io.StringIO()
            console = Console(file=buffer, policy=RenderPolicy(color=False), width=80)

            table = Table(title="raw rich")
            table.add_column("Service")
            table.add_column("Status")
            table.add_row("☁️ API Gateway", "🟢 Online")
            table.add_row("⚡ Cache", "⚠️ Degraded")
            table.add_row("Flag 🇵🇱", "✔ ok")
            console.print(table)

            lines = [
                strip_ansi(line)
                for line in buffer.getvalue().splitlines()
                if "│" in line or "┼" in line
            ]
            widths = {vte_render_width(line) for line in lines}
            assert len(widths) == 1, f"raw Rich table misaligned in VTE: {sorted(widths)}"
        finally:
            visual_width.cache_clear()


class TestStyledTableTitleSanitization:
    def test_title_and_caption_obey_emoji_policy(self):
        from styledconsole.policy import RenderPolicy
        from styledconsole.table import StyledTable

        table = StyledTable(
            title="🌐 Cluster",
            caption="🚀 fast",
            policy=RenderPolicy(emoji=False),
        )
        assert "🌐" not in str(table.title)
        assert "🚀" not in str(table.caption)

    def test_title_kept_when_emoji_allowed(self):
        from styledconsole.policy import RenderPolicy
        from styledconsole.table import StyledTable

        table = StyledTable(title="🌐 Cluster", policy=RenderPolicy(emoji=True))
        assert "🌐" in str(table.title)
