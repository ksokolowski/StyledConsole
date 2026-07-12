"""Unit tests for border styles and rendering."""

import pytest

from styledconsole.core.styles import (
    ASCII,
    BORDERS,
    DOTS,
    DOUBLE,
    HEAVY,
    MINIMAL,
    ROUNDED,
    SOLID,
    THICK,
    BorderStyle,
    get_border_style,
    list_border_styles,
)


class TestBorderStyle:
    """Test BorderStyle dataclass."""

    def test_create_border_style(self):
        """Test creating a BorderStyle."""
        style = BorderStyle(
            name="test",
            top_left="A",
            top_right="B",
            bottom_left="C",
            bottom_right="D",
            horizontal="-",
            vertical="|",
            left_joint="E",
            right_joint="F",
            top_joint="G",
            bottom_joint="H",
            cross="X",
        )

        assert style.name == "test"
        assert style.top_left == "A"
        assert style.top_right == "B"
        assert style.bottom_left == "C"
        assert style.bottom_right == "D"
        assert style.horizontal == "-"
        assert style.vertical == "|"
        assert style.left_joint == "E"
        assert style.right_joint == "F"
        assert style.top_joint == "G"
        assert style.bottom_joint == "H"
        assert style.cross == "X"

    def test_border_style_is_frozen(self):
        """Test that BorderStyle is immutable (frozen)."""
        style = SOLID
        # Since we use frozen dataclass (or similar checks), it raises FrozenInstanceError
        from dataclasses import FrozenInstanceError

        with pytest.raises(FrozenInstanceError):
            style.name = "modified"  # type: ignore


class TestPredefinedStyles:
    """Test all predefined border styles."""

    def test_solid_style(self):
        """Test SOLID border style characters."""
        assert SOLID.name == "solid"
        assert SOLID.top_left == "┌"
        assert SOLID.top_right == "┐"
        assert SOLID.bottom_left == "└"
        assert SOLID.bottom_right == "┘"
        assert SOLID.horizontal == "─"
        assert SOLID.vertical == "│"

    def test_double_style(self):
        """Test DOUBLE border style characters."""
        assert DOUBLE.name == "double"
        assert DOUBLE.top_left == "╔"
        assert DOUBLE.horizontal == "═"
        assert DOUBLE.vertical == "║"

    def test_rounded_style(self):
        """Test ROUNDED border style characters."""
        assert ROUNDED.name == "rounded"
        assert ROUNDED.top_left == "╭"
        assert ROUNDED.top_right == "╮"
        assert ROUNDED.bottom_left == "╰"
        assert ROUNDED.bottom_right == "╯"

    def test_heavy_style(self):
        """Test HEAVY border style characters."""
        assert HEAVY.name == "heavy"
        assert HEAVY.top_left == "┏"
        assert HEAVY.horizontal == "━"
        assert HEAVY.vertical == "┃"

    def test_thick_style(self):
        """Test THICK border style characters."""
        assert THICK.name == "thick"
        assert THICK.horizontal == "▀"
        assert THICK.vertical == "█"

    def test_ascii_style(self):
        """Test ASCII border style characters."""
        assert ASCII.name == "ascii"
        assert ASCII.top_left == "+"
        assert ASCII.horizontal == "-"
        assert ASCII.vertical == "|"
        assert ASCII.cross == "+"

    def test_minimal_style(self):
        """Test MINIMAL border style characters."""
        assert MINIMAL.name == "minimal"
        assert MINIMAL.top_left == " "
        assert MINIMAL.horizontal == "─"
        assert MINIMAL.vertical == " "

    def test_dots_style(self):
        """Test DOTS border style characters."""
        assert DOTS.name == "dots"
        assert DOTS.top_left == "·"
        assert DOTS.horizontal == "·"
        assert DOTS.vertical == "·"


class TestBordersDictionary:
    """Test BORDERS dictionary."""

    def test_borders_contains_all_styles(self):
        """Test that BORDERS dict contains all predefined styles."""
        assert "solid" in BORDERS
        assert "double" in BORDERS
        assert "rounded" in BORDERS
        assert "heavy" in BORDERS
        assert "thick" in BORDERS
        assert "ascii" in BORDERS
        assert "minimal" in BORDERS
        assert "dots" in BORDERS

    def test_borders_access(self):
        """Test accessing styles via BORDERS dictionary."""
        assert BORDERS["solid"] is SOLID
        assert BORDERS["double"] is DOUBLE
        assert BORDERS["rounded"] is ROUNDED
        assert BORDERS["heavy"] is HEAVY
        assert BORDERS["ascii"] is ASCII

    def test_borders_count(self):
        """Test number of predefined border styles."""
        assert len(BORDERS) == 9


class TestGetBorderStyle:
    """Test get_border_style function."""

    def test_get_border_style_lowercase(self):
        """Test getting border style with lowercase name."""
        style = get_border_style("solid")
        assert style is SOLID

    def test_get_border_style_uppercase(self):
        """Test getting border style with uppercase name."""
        style = get_border_style("DOUBLE")
        assert style is DOUBLE

    def test_get_border_style_mixed_case(self):
        """Test getting border style with mixed case name."""
        style = get_border_style("RoUnDeD")
        assert style is ROUNDED

    def test_get_border_style_invalid(self):
        """Test getting invalid border style raises ValueError."""
        with pytest.raises(ValueError) as exc_info:
            get_border_style("invalid")
        assert "Unknown border style: 'invalid'" in str(exc_info.value)
        assert "Available:" in str(exc_info.value)

    def test_get_border_style_error_message_lists_styles(self):
        """Test that error message lists available styles."""
        with pytest.raises(ValueError) as exc_info:
            get_border_style("nonexistent")
        error_msg = str(exc_info.value)
        assert "solid" in error_msg
        assert "double" in error_msg
        assert "ascii" in error_msg


class TestListBorderStyles:
    """Test list_border_styles function."""

    def test_list_border_styles_returns_all(self):
        """Test that list_border_styles returns all style names."""
        styles = list_border_styles()
        assert len(styles) == 9
        assert "solid" in styles
        assert "double" in styles
        assert "rounded" in styles
        assert "heavy" in styles
        assert "thick" in styles
        assert "rounded_thick" in styles
        assert "ascii" in styles
        assert "minimal" in styles
        assert "dots" in styles

    def test_list_border_styles_is_sorted(self):
        """Test that list_border_styles returns sorted list."""
        styles = list_border_styles()
        assert styles == sorted(styles)

    def test_list_border_styles_returns_copy(self):
        """Test that list_border_styles returns a new list."""
        styles1 = list_border_styles()
        styles2 = list_border_styles()
        assert styles1 == styles2
        assert styles1 is not styles2  # Different list objects


class TestEdgeCases:
    """Test edge cases and boundary conditions."""

    def test_unicode_characters_present(self):
        """Test that Unicode styles use actual Unicode characters."""
        # SOLID uses Unicode box drawing
        assert ord(SOLID.horizontal) > 127  # Non-ASCII
        assert ord(SOLID.vertical) > 127

        # ASCII uses only ASCII characters
        assert ord(ASCII.horizontal) < 128
        assert ord(ASCII.vertical) < 128

    def test_all_styles_have_complete_character_set(self):
        """Test that all predefined styles have all required characters."""
        for name, style in BORDERS.items():
            assert style.name == name
            assert len(style.top_left) == 1
            assert len(style.top_right) == 1
            assert len(style.bottom_left) == 1
            assert len(style.bottom_right) == 1
            assert len(style.horizontal) == 1
            assert len(style.vertical) == 1
            assert len(style.left_joint) == 1
            assert len(style.right_joint) == 1
            assert len(style.top_joint) == 1
            assert len(style.bottom_joint) == 1
            assert len(style.cross) == 1
