"""Border style definitions for frames and dividers.

This module defines box-drawing characters for various border styles.
"""

from dataclasses import dataclass

from styledconsole.core.registry import Registry


@dataclass(frozen=True)
class BorderStyle:
    """Represents a border style with Unicode box-drawing characters.

    Attributes:
        name: Human-readable name of the border style
        top_left: Top-left corner character
        top_right: Top-right corner character
        bottom_left: Bottom-left corner character
        bottom_right: Bottom-right corner character
        horizontal: Horizontal line character
        vertical: Vertical line character
        left_joint: Left T-junction character (for titles/dividers)
        right_joint: Right T-junction character (for titles/dividers)
        top_joint: Top T-junction character
        bottom_joint: Bottom T-junction character
        cross: Cross/plus junction character (intersection)
    """

    name: str
    top_left: str
    top_right: str
    bottom_left: str
    bottom_right: str
    horizontal: str
    vertical: str
    left_joint: str
    right_joint: str
    top_joint: str
    bottom_joint: str
    cross: str


class BorderRegistry(Registry[BorderStyle]):
    """Registry for border styles."""

    def __init__(self) -> None:
        super().__init__("border style")


# Predefined border styles
SOLID = BorderStyle(
    name="solid",
    top_left="┌",
    top_right="┐",
    bottom_left="└",
    bottom_right="┘",
    horizontal="─",
    vertical="│",
    left_joint="├",
    right_joint="┤",
    top_joint="┬",
    bottom_joint="┴",
    cross="┼",
)

DOUBLE = BorderStyle(
    name="double",
    top_left="╔",
    top_right="╗",
    bottom_left="╚",
    bottom_right="╝",
    horizontal="═",
    vertical="║",
    left_joint="╠",
    right_joint="╣",
    top_joint="╦",
    bottom_joint="╩",
    cross="╬",
)

ROUNDED = BorderStyle(
    name="rounded",
    top_left="╭",
    top_right="╮",
    bottom_left="╰",
    bottom_right="╯",
    horizontal="─",
    vertical="│",
    left_joint="├",
    right_joint="┤",
    top_joint="┬",
    bottom_joint="┴",
    cross="┼",
)

HEAVY = BorderStyle(
    name="heavy",
    top_left="┏",
    top_right="┓",
    bottom_left="┗",
    bottom_right="┛",
    horizontal="━",
    vertical="┃",
    left_joint="┣",
    right_joint="┫",
    top_joint="┳",
    bottom_joint="┻",
    cross="╋",
)

THICK = BorderStyle(
    name="thick",
    top_left="█",
    top_right="█",
    bottom_left="█",
    bottom_right="█",
    horizontal="▀",
    vertical="█",
    left_joint="█",
    right_joint="█",
    top_joint="█",
    bottom_joint="█",
    cross="█",
)

ROUNDED_THICK = BorderStyle(
    name="rounded_thick",
    top_left="╭",
    top_right="╮",
    bottom_left="╰",
    bottom_right="╯",
    horizontal="▀",
    vertical="█",
    left_joint="█",
    right_joint="█",
    top_joint="█",
    bottom_joint="█",
    cross="█",
)

ASCII = BorderStyle(
    name="ascii",
    top_left="+",
    top_right="+",
    bottom_left="+",
    bottom_right="+",
    horizontal="-",
    vertical="|",
    left_joint="+",
    right_joint="+",
    top_joint="+",
    bottom_joint="+",
    cross="+",
)

MINIMAL = BorderStyle(
    name="minimal",
    top_left=" ",
    top_right=" ",
    bottom_left=" ",
    bottom_right=" ",
    horizontal="─",
    vertical=" ",
    left_joint=" ",
    right_joint=" ",
    top_joint=" ",
    bottom_joint=" ",
    cross=" ",
)

DOTS = BorderStyle(
    name="dots",
    top_left="·",
    top_right="·",
    bottom_left="·",
    bottom_right="·",
    horizontal="·",
    vertical="·",
    left_joint="·",
    right_joint="·",
    top_joint="·",
    bottom_joint="·",
    cross="·",
)

# Registry instance for all predefined border styles
BORDERS = BorderRegistry()

# Register predefined styles
BORDERS.register("solid", SOLID)
BORDERS.register("double", DOUBLE)
BORDERS.register("rounded", ROUNDED)
BORDERS.register("heavy", HEAVY)
BORDERS.register("thick", THICK)
BORDERS.register("rounded_thick", ROUNDED_THICK)
BORDERS.register("ascii", ASCII)
BORDERS.register("minimal", MINIMAL)
BORDERS.register("dots", DOTS)


def get_border_style(name: str) -> BorderStyle:
    """Get a border style by name.

    Args:
        name: Name of the border style (case-insensitive)

    Returns:
        BorderStyle object

    Raises:
        ValueError: If the border style name is not found

    Example:
        >>> style = get_border_style("solid")
        >>> style.name
        'solid'
        >>> style = get_border_style("DOUBLE")
        >>> style.name
        'double'
    """
    try:
        return BORDERS.get(name)
    except KeyError as e:
        raise ValueError(str(e)) from e


def list_border_styles() -> list[str]:
    """Get list of all available border style names.

    Returns:
        Sorted list of border style names

    Example:
        >>> styles = list_border_styles()
        >>> print(styles)
        ['ascii', 'dots', 'double', 'heavy', 'minimal', 'rounded', 'solid', 'thick']
    """
    return BORDERS.list_all()


def get_border_chars(style: BorderStyle) -> set[str]:
    """Extract all border characters from a style for efficient lookup.

    Args:
        style: BorderStyle instance to extract characters from

    Returns:
        Set of all border characters used by the style
    """
    chars = {
        style.top_left,
        style.top_right,
        style.bottom_left,
        style.bottom_right,
        style.horizontal,
        style.vertical,
        style.left_joint,
        style.right_joint,
        style.top_joint,
        style.bottom_joint,
        style.cross,
    }
    # Special case for THICK style which uses lower half block for bottom border
    if style.horizontal == "▀":
        chars.add("▄")
    return chars


__all__ = [
    "ASCII",
    "BORDERS",
    "DOTS",
    "DOUBLE",
    "HEAVY",
    "MINIMAL",
    "ROUNDED",
    "SOLID",
    "THICK",
    "BorderStyle",
    "get_border_chars",
    "get_border_style",
    "list_border_styles",
]
