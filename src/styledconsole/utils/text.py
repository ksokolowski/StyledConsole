"""Text width calculation and grapheme handling utilities.

This module provides emoji-safe text width calculation and grapheme manipulation,
including support for ZWJ sequences and skin tone modifiers in modern terminals.

The module supports different render targets (terminal, image, html) via a
context variable that affects character width calculations.
"""

import re
from contextvars import ContextVar
from functools import lru_cache
from typing import Literal

import emoji
import wcwidth
from rich.errors import MarkupError
from rich.text import Text as RichText

from styledconsole.types import AlignType

# Context variable for render target - affects width calculations
# "terminal" = standard terminal width calculations
# "image" = consistent width for image export (emojis always = 2 chars)
# "html" = consistent width for HTML export
_render_target_context: ContextVar[Literal["terminal", "image", "html"]] = ContextVar(
    "render_target", default="terminal"
)

# Emoji Variation Selector-16 (U+FE0F) forces emoji presentation
VARIATION_SELECTOR_16 = "\ufe0f"

# ANSI escape sequence pattern: CSI sequences plus OSC sequences
# (e.g. OSC-8 hyperlinks), whose payload must never count as visible text.
ANSI_PATTERN = re.compile(r"\x1b\[[0-9;?]*[a-zA-Z]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)")


def get_render_target() -> Literal["terminal", "image", "html"]:
    """Get the current render target context.

    Returns:
        The current render target ("terminal", "image", or "html").
    """
    return _render_target_context.get()


def set_render_target(target: Literal["terminal", "image", "html"]) -> None:
    """Set the render target context for width calculations.

    This affects how visual_width() calculates character widths.
    For "image" and "html" modes, emojis are always calculated as
    width 2 for consistent alignment in exported output.

    Args:
        target: The render target ("terminal", "image", or "html").
    """
    _render_target_context.set(target)


def strip_ansi(text: str) -> str:
    """Remove ANSI escape sequences from text.

    Args:
        text: String potentially containing ANSI codes

    Returns:
        Text with ANSI codes removed

    Example:
        >>> strip_ansi("\\033[31mRed\\033[0m")
        'Red'
    """
    return ANSI_PATTERN.sub("", text)


def render_markup_to_ansi(text: str) -> str:
    """Convert Rich markup to ANSI escape codes.

    This function takes a string containing Rich markup tags like [bold], [red],
    [italic], etc. and converts them to actual ANSI escape sequences.

    Args:
        text: String potentially containing Rich markup tags

    Returns:
        Text with markup converted to ANSI codes

    Example:
        >>> render_markup_to_ansi("[bold]Hello[/]")
        '\\x1b[1mHello\\x1b[0m'
    """
    from io import StringIO

    from rich.console import Console as RichConsole

    # Use a temporary console to render the markup
    buffer = StringIO()
    temp_console = RichConsole(file=buffer, force_terminal=True, no_color=False, width=10000)
    temp_console.print(text, end="", highlight=False)
    return buffer.getvalue()


def create_rich_text(text: str, *, no_wrap: bool = True) -> RichText:
    """Create RichText from string, preserving ANSI escape codes.

    Handles both ANSI-escaped strings and Rich markup strings,
    automatically detecting which parser to use based on presence
    of ANSI escape codes.

    Args:
        text: String to convert (may contain ANSI codes or Rich markup).
        no_wrap: Whether to disable line wrapping (default True).

    Returns:
        RichText object with proper parsing applied.

    Example:
        >>> text_obj = create_rich_text("\\x1b[31mRed\\x1b[0m")
        >>> text_obj = create_rich_text("[bold]Bold[/]")
    """
    if "\x1b" in text:
        return RichText.from_ansi(text, no_wrap=no_wrap)
    else:
        text_obj = RichText.from_markup(text)
        text_obj.no_wrap = no_wrap
        return text_obj


def _is_legacy_emoji_mode() -> bool:
    """Check if legacy emoji mode is enabled via environment variable.

    Legacy mode supports terminals that do not correctly render ZWJ sequences
    or skin tone modifiers as single glyphs, but instead display them as
    separate characters (e.g. '👋' + '🏻').
    """
    import os

    val = os.getenv("STYLEDCONSOLE_LEGACY_EMOJI", "").lower()
    return val in ("1", "true", "yes", "on")


def _is_modern_terminal_mode() -> bool:
    """Check if running in a modern terminal with correct emoji width handling.

    Modern terminals (Kitty, WezTerm, iTerm2, Ghostty, Alacritty) correctly
    render VS16 emojis at width 2 and ZWJ sequences as single glyphs.

    Can be forced via environment variable STYLEDCONSOLE_MODERN_TERMINAL=1.
    """
    import os

    # Check for explicit override
    val = os.getenv("STYLEDCONSOLE_MODERN_TERMINAL", "").lower()
    if val in ("1", "true", "yes", "on"):
        return True
    if val in ("0", "false", "no", "off"):
        return False

    # Auto-detect modern terminal
    from styledconsole.utils.terminal import is_modern_terminal

    return is_modern_terminal()


def _is_kitty_terminal() -> bool:
    """Check if running in Kitty terminal.

    Kitty terminal renders ZWJ sequences differently than other modern terminals.
    When fonts don't have specific ligature support, Kitty renders component
    emojis separately, so ZWJ sequences take up the sum of component widths.
    """
    from styledconsole.utils.terminal import _detect_modern_terminal

    return _detect_modern_terminal() == "kitty"


def _is_skin_tone_modifier(char: str) -> bool:
    """Check if character is a skin tone modifier (U+1F3FB to U+1F3FF)."""
    return 0x1F3FB <= ord(char) <= 0x1F3FF


def _is_regional_indicator(char: str) -> bool:
    """Check if character is a regional indicator (U+1F1E6 to U+1F1FF)."""
    return 0x1F1E6 <= ord(char) <= 0x1F1FF


@lru_cache(maxsize=1)
def _current_width_mode() -> str:
    """Resolve the active terminal width mode: legacy/kitty/modern/standard.

    The result depends on env vars and terminal detection, so it is cached
    once per process; runtime env changes require visual_width.cache_clear(),
    which clears this cache together with the width cache.
    """
    if _is_legacy_emoji_mode():
        return "legacy"
    if _is_modern_terminal_mode():
        return "kitty" if _is_kitty_terminal() else "modern"

    # VTE-based terminals (Ptyxis, GNOME Terminal) render emoji
    # per-codepoint (GNOME/vte#2909); the dedicated "vte" mode emulates
    # VTE's exact width algorithm. STYLEDCONSOLE_MODERN_TERMINAL=1
    # overrides once a fixed VTE ships.
    from styledconsole.utils.terminal import is_vte_terminal

    if is_vte_terminal():
        return "vte"

    return "standard"


def _grapheme_width(grapheme: str, mode: str) -> int:
    """Width of one grapheme under a resolved width mode.

    Shared by measurement (visual_width) and truncation so the two can
    never disagree about how wide a cluster is.
    """
    if mode == "export":
        return _grapheme_width_export(grapheme)
    if mode == "vte":
        return _grapheme_width_vte(grapheme)
    if mode == "legacy" and (len(grapheme) > 1 or any(_is_skin_tone_modifier(c) for c in grapheme)):
        return _grapheme_width_legacy(grapheme)
    if mode in ("modern", "kitty"):
        return _grapheme_width_modern(grapheme, kitty=(mode == "kitty"))
    return _grapheme_width_standard(grapheme)


def _grapheme_width_vte(grapheme: str) -> int:
    """Exact emulation of VTE's per-codepoint width algorithm.

    VTE (Ptyxis, GNOME Terminal) advances the cursor per codepoint
    (GNOME/vte#2909): zero for zero-width characters (combining marks,
    format chars like ZWJ/VS16), two for East-Asian Wide/Fullwidth, one
    for everything else. Measuring the same way is the only model that
    keeps frames aligned there — notably regional-indicator flags are
    1+1=2 cells (wcwidth says 2 each) and text-presentation symbols
    like U+26A0 are 1 cell (emoji.is_emoji says 2).
    """
    import unicodedata

    width = 0
    for char in grapheme:
        cp = ord(char)
        category = unicodedata.category(char)
        # g_unichar_iszerowidth: Mn/Me/Cf (except soft hyphen), ZWSP
        if cp != 0x00AD and (category in ("Mn", "Me", "Cf") or cp == 0x200B):
            continue
        if unicodedata.east_asian_width(char) in ("W", "F"):
            width += 2
        else:
            width += 1
    return width


def _grapheme_width_legacy(grapheme: str) -> int:
    """Calculate width in legacy mode (sum of parts)."""
    g_width = 0
    for char in grapheme:
        if _is_skin_tone_modifier(char):
            g_width += 2
        elif char == VARIATION_SELECTOR_16 or char == "\u200d":
            continue
        else:
            w = wcwidth.wcwidth(char)
            g_width += w if w >= 0 else 1
    return g_width


def _count_emoji_codepoints(grapheme: str) -> int:
    """Count emoji codepoints in a grapheme (excluding ZWJ and VS16)."""
    count = 0
    for c in grapheme:
        cp = ord(c)
        # Skip ZWJ (U+200D), VS16 (U+FE0F), and skin tone modifiers
        if cp == 0x200D or cp == 0xFE0F:
            continue
        if 0x1F3FB <= cp <= 0x1F3FF:  # Skin tone modifiers
            continue
        # Count wide emoji characters
        if (
            cp >= 0x1F000 or 0x2600 <= cp <= 0x27BF or 0x2300 <= cp <= 0x23FF
        ):  # Most emoji are above this
            count += 1
    return count


def _zwj_width_kitty(grapheme: str) -> int:
    """Calculate ZWJ sequence width for Kitty terminal.

    Kitty renders ZWJ sequences as separate glyphs when fonts lack ligature support.
    This function sums the widths of component emojis.

    Examples:
    - 👨‍💻 (Man + ZWJ + Laptop) = 2 + 2 = 4 cells
    - 👨‍👩‍👧 (Man + ZWJ + Woman + ZWJ + Girl) = 2 + 2 + 2 = 6 cells
    - 🏳️‍🌈 (Flag + VS16 + ZWJ + Rainbow) = 2 + 2 = 4 cells
    """
    width = 0

    for c in grapheme:
        cp = ord(c)
        # Skip ZWJ (U+200D) and VS16 (U+FE0F) - they're zero-width joiners
        if cp == 0x200D or cp == 0xFE0F:
            continue
        # Skin tone modifiers add 2 width in Kitty (rendered separately)
        if 0x1F3FB <= cp <= 0x1F3FF:
            width += 2
            continue

        # For emoji characters, always use width 2 in ZWJ sequences
        # This is because in Kitty, emojis in ZWJ sequences are rendered
        # as separate full-width glyphs, even if wcwidth reports width 1
        if emoji.is_emoji(c):
            width += 2
        else:
            # Get width of this codepoint for non-emoji characters
            w = wcwidth.wcwidth(c)
            if w > 0:
                width += w
            else:
                # Fallback for unrecognized characters
                width += 1

    return width if width > 0 else 2  # Minimum width 2 for emoji sequences


def _grapheme_width_modern(grapheme: str, *, kitty: bool | None = None) -> int:
    """Calculate width in modern terminal mode.

    Most modern terminals (WezTerm, iTerm2, Ghostty, Alacritty) render
    ZWJ sequences as a single glyph with width 2.

    However, Kitty terminal renders ZWJ sequences differently - it displays
    component emojis separately when fonts lack ligature support, so the width
    is the sum of component widths.

    Examples for non-Kitty modern terminals (all render as width 2):
    - 👨‍💻 (Man + ZWJ + Laptop) = 2
    - 👨‍👩‍👧 (Man + ZWJ + Woman + ZWJ + Girl) = 2

    Examples for Kitty terminal (component widths summed):
    - 👨‍💻 (Man + ZWJ + Laptop) = 4
    - 👨‍👩‍👧 (Man + ZWJ + Woman + ZWJ + Girl) = 6
    """
    # Check if this is a ZWJ sequence or has VS16
    has_zwj = "\u200d" in grapheme
    has_vs16 = VARIATION_SELECTOR_16 in grapheme

    # Kitty terminal renders ZWJ components separately
    if kitty is None:
        kitty = _is_kitty_terminal()
    if has_zwj and kitty:
        return _zwj_width_kitty(grapheme)

    # Other modern terminals render ZWJ and VS16 sequences as single width-2 glyphs
    if has_zwj or has_vs16:
        return 2

    # Check if this is an emoji grapheme using the emoji package
    # This correctly handles complex sequences that wcwidth might fail on
    if emoji.is_emoji(grapheme):
        return 2

    # For single characters, trust wcwidth's width calculation
    # wcwidth correctly handles most Unicode width assignments including
    # symbols, CJK characters, and various Unicode blocks
    if len(grapheme) == 1:
        w = wcwidth.wcwidth(grapheme)
        if w >= 0:
            return w
        # Only fall back to East Asian Width if wcwidth fails (-1)
        import unicodedata

        eaw = unicodedata.east_asian_width(grapheme)
        if eaw in ("W", "F"):
            return 2
        return 1

    # For multi-codepoint graphemes, use wcswidth on clean text
    clean = strip_ansi(grapheme)
    if not clean:
        return 0
    w = wcwidth.wcswidth(clean)
    return w if w >= 0 else 1


def _grapheme_width_standard(grapheme: str) -> int:
    """Calculate width in standard mode (conservative for older terminals)."""
    if "\u200d" in grapheme:
        return 2  # ZWJ sequences are always width 2

    # In standard mode, VS16 emojis often render as width 1
    # regardless of what wcwidth reports.
    if VARIATION_SELECTOR_16 in grapheme:
        return 1

    # Check if this is an emoji grapheme using the emoji package
    if emoji.is_emoji(grapheme):
        return 2

    # For others, trust wcwidth or default to 1
    clean = strip_ansi(grapheme)
    if not clean:
        return 0
    w = wcwidth.wcswidth(clean)
    return w if w >= 0 else 1


def _grapheme_width_export(grapheme: str) -> int:
    """Calculate width in export mode (image/HTML).

    In export mode, we use consistent widths for emojis to ensure
    proper frame alignment in images and HTML output.
    All emojis (including VS16 and ZWJ sequences) are width 2.
    """
    # Check if this is an emoji grapheme
    if emoji.is_emoji(grapheme):
        return 2  # All emojis are consistently width 2 in export mode

    # For ZWJ sequences that might not be recognized as emoji
    if "\u200d" in grapheme:
        return 2

    # For VS16 sequences that might not be recognized
    if VARIATION_SELECTOR_16 in grapheme:
        return 2

    # For regular text, use wcwidth
    w = wcwidth.wcswidth(grapheme)
    return w if w >= 0 else 1


def visual_width(text: str, markup: bool = False) -> int:
    """Calculate the visual display width of text.

    This function:
    1. Strips ANSI escape sequences
    2. Splits text into graphemes using robust logic
    3. Calculates width for each grapheme based on render target and terminal mode:
       - Export mode (image/html): All emojis = 2 (consistent for alignment)
       - Modern mode (Kitty, WezTerm, etc.): VS16 = 2, ZWJ = 2
       - Standard mode: VS16 = 1, ZWJ = 2
       - Legacy mode: Sum of parts for complex sequences

    Terminal mode is auto-detected or can be controlled via:
    - STYLEDCONSOLE_MODERN_TERMINAL=1 (force modern mode)
    - STYLEDCONSOLE_LEGACY_EMOJI=1 (force legacy mode)

    For image/HTML export, use set_render_target("image") or set_render_target("html")
    before calling this function to get consistent emoji widths.

    Note: To clear the internal cache, call visual_width.cache_clear().
    """
    # Export mode (image/html) is context-dependent and not cached; the
    # terminal cache is keyed on the resolved width mode so an env/terminal
    # change can never serve stale widths.
    render_target = get_render_target()
    if render_target in ("image", "html"):
        return _visual_width_impl(text, markup, mode="export")

    return _visual_width_cached(text, markup, _current_width_mode())


@lru_cache(maxsize=1024)
def _visual_width_cached(text: str, markup: bool = False, mode: str = "standard") -> int:
    """Cached version of visual_width, keyed on the resolved width mode."""
    return _visual_width_impl(text, markup, mode=mode)


def _visual_width_impl(text: str, markup: bool, *, mode: str) -> int:
    """Implementation of visual_width calculation."""
    # Strip ANSI codes first
    clean_text = strip_ansi(text)

    if markup:
        import contextlib

        with contextlib.suppress(MarkupError):
            # Parse markup to get plain text for width calculation
            # We use Rich to strip tags and handle entities
            clean_text = RichText.from_markup(clean_text).plain

    return sum(_grapheme_width(g, mode) for g in split_graphemes(clean_text))


# Expose cache_clear on visual_width for backward compatibility. Clears the
# width cache AND the resolved-mode cache — both must reset together when
# the environment or terminal changes at runtime.
def _clear_width_caches() -> None:
    _visual_width_cached.cache_clear()
    _current_width_mode.cache_clear()


visual_width.cache_clear = _clear_width_caches  # type: ignore[attr-defined]


def _parse_ansi_sequence(text: str, start: int) -> tuple[str, int]:
    """Parse an ANSI escape sequence (CSI or OSC) starting at position start.

    Returns:
        Tuple of (ansi_code, end_position)
    """
    n = len(text)

    # OSC sequence (e.g. hyperlinks): ESC ] ... terminated by BEL or ESC \
    if start + 1 < n and text[start + 1] == "]":
        end = start + 2
        while end < n:
            if text[end] == "\x07":
                return text[start : end + 1], end + 1
            if text[end] == "\x1b" and end + 1 < n and text[end + 1] == "\\":
                return text[start : end + 2], end + 2
            end += 1
        return text[start:end], end

    # CSI sequence: ESC [ ... terminated by an alphabetic final byte
    end = start + 2
    while end < n and not text[end].isalpha():
        end += 1
    if end < n:
        end += 1
    return text[start:end], end


def _should_extend_grapheme_v2(
    last_real_char: str | None, char: str, current_grapheme: str = ""
) -> bool:
    """Check if char should extend the current grapheme cluster.

    Args:
        last_real_char: The last non-ANSI character in the current cluster
        char: The character to check for extension
        current_grapheme: The cluster built so far (needed for regional-
            indicator pairing, which joins exactly two RIs into one flag)
    """
    if last_real_char is None:
        return False

    # VS16 (Variation Selector-16) extends previous
    if char == VARIATION_SELECTOR_16:
        return True
    # ZWJ (Zero Width Joiner) extends previous
    if char == "\u200d":
        return True
    # If previous was ZWJ, this char extends it (emoji sequence)
    if last_real_char == "\u200d":
        return True
    # Regional indicator pairs form one flag grapheme (\ud83c\uddf5 + \ud83c\uddf1 \u2192 \ud83c\uddf5\ud83c\uddf1);
    # a third RI starts a new cluster.
    if (
        _is_regional_indicator(char)
        and _is_regional_indicator(last_real_char)
        and sum(1 for c in current_grapheme if _is_regional_indicator(c)) == 1
    ):
        return True
    # Skin tone modifiers extend previous
    return bool(_is_skin_tone_modifier(char))


def split_graphemes(text: str) -> list[str]:
    """Split text into grapheme clusters.

    Handles:
    - Regular ASCII characters
    - ANSI escape sequences (kept with preceding content or standalone)
    - ZWJ sequences (e.g. 👨‍💻)
    - VS16 sequences (e.g. ⚠️)
    - Skin tone modifiers (e.g. 👋🏻)
    """
    graphemes: list[str] = []
    current_grapheme = ""
    last_real_char: str | None = None
    i = 0
    n = len(text)

    while i < n:
        # Check for ANSI escape sequence (CSI or OSC)
        if text[i] == "\x1b" and i + 1 < n and text[i + 1] in "[]":
            ansi_code, i = _parse_ansi_sequence(text, i)
            # Attach ANSI to current grapheme or previous
            if current_grapheme:
                current_grapheme += ansi_code
            elif graphemes:
                graphemes[-1] += ansi_code
            else:
                current_grapheme = ansi_code  # Start with ANSI
            continue

        char = text[i]

        if _should_extend_grapheme_v2(last_real_char, char, current_grapheme):
            current_grapheme += char
            last_real_char = char
        elif not current_grapheme:
            current_grapheme = char
            last_real_char = char
        else:
            graphemes.append(current_grapheme)
            current_grapheme = char
            last_real_char = char
        i += 1

    if current_grapheme:
        graphemes.append(current_grapheme)

    return graphemes


def pad_to_width(
    text: str,
    width: int,
    align: AlignType = "left",
    fill_char: str = " ",
    markup: bool = False,
) -> str:
    """Pad text to a specific visual width.

    Takes into account the actual visual width of text (including emojis)
    and pads accordingly.

    Args:
        text: Text to pad
        width: Target visual width
        align: Alignment ("left", "center", or "right")
        fill_char: Character to use for padding (default: space)
        markup: Whether to handle Rich markup tags (default: False)

    Returns:
        Padded text with exact visual width

    Example:
        >>> pad_to_width("Hi", 5, "left")
        'Hi   '
        >>> pad_to_width("🚀", 4, "left")
        '🚀  '
        >>> pad_to_width("X", 5, "center")
        '  X  '
        >>> pad_to_width("✅", 6, "center")
        '  ✅  '

    Raises:
        ValueError: If text is already wider than target width
    """
    current_width = visual_width(text, markup=markup)

    if current_width > width:
        raise ValueError(f"Text width ({current_width}) exceeds target width ({width})")

    padding_needed = width - current_width

    if align == "left":
        return text + (fill_char * padding_needed)
    elif align == "right":
        return (fill_char * padding_needed) + text
    elif align == "center":
        left_pad = padding_needed // 2
        right_pad = padding_needed - left_pad
        return (fill_char * left_pad) + text + (fill_char * right_pad)
    else:
        raise ValueError(f"Invalid align value: {align}")


def _truncate_graphemes(text: str, target_width: int, suffix: str) -> str:
    """Truncate on grapheme boundaries, measuring like visual_width does.

    Uses the same per-grapheme width function as measurement so truncation
    can never overshoot the target (the old per-codepoint wcwidth loop
    undercounted VS16/ZWJ emojis in modern mode and could slice a ZWJ
    sequence in half). ANSI codes travel with their grapheme (zero width)
    and a reset is appended when styled text gets cut.
    """
    render_target = get_render_target()
    mode = "export" if render_target in ("image", "html") else _current_width_mode()
    has_ansi = "\x1b" in text

    result: list[str] = []
    accumulated = 0
    truncated = False

    for grapheme in split_graphemes(text):
        visible = strip_ansi(grapheme) if has_ansi else grapheme
        grapheme_width = _grapheme_width(visible, mode) if visible else 0

        if accumulated + grapheme_width > target_width:
            truncated = True
            break

        result.append(grapheme)
        accumulated += grapheme_width

    out = "".join(result)
    if truncated and has_ansi:
        return out + suffix + "\x1b[0m"
    return out + suffix


def truncate_to_width(text: str, width: int, suffix: str = "...", markup: bool = False) -> str:
    """Truncate text to fit within a specific visual width.

    ANSI escape codes are preserved in the output.

    Args:
        text: Text to truncate (may contain ANSI codes)
        width: Maximum visual width
        suffix: Suffix to append when truncating (default: "...")
        markup: Whether to handle Rich markup tags (default: False)

    Returns:
        Truncated text with suffix if needed, preserving ANSI codes
    """
    current_width = visual_width(text, markup=markup)
    if current_width <= width:
        return text

    if markup:
        try:
            # Use Rich for markup-aware truncation
            rt = RichText.from_markup(text)

            # Calculate target width for content
            suffix_width = visual_width(suffix, markup=markup)
            target_width = max(0, width - suffix_width)

            # Truncate using Rich (crop to make room for suffix)
            rt.truncate(target_width, overflow="crop", pad=False)
            return rt.markup + suffix
        except MarkupError:
            # Invalid markup syntax - fall through to standard truncation
            pass

    suffix_width = visual_width(suffix, markup=markup)
    target_width = width - suffix_width

    if target_width <= 0:
        return suffix[:width] if len(suffix) > 0 else ""

    return _truncate_graphemes(text, target_width, suffix)


def normalize_content(content: str | list[str]) -> list[str]:
    """Normalize content to list of lines."""
    if isinstance(content, str):
        return content.splitlines() if content else [""]
    else:
        if not content:
            return [""]
        # Flatten list items that contain newlines
        result = []
        for item in content:
            if "\n" in item:
                result.extend(item.splitlines())
            else:
                result.append(item)
        return result


def validate_emoji(emoji_char: str) -> dict:
    """Validate an emoji for safe usage in StyledConsole.

    Checks if emoji is a valid Unicode emoji and returns detailed information
    about its properties and potential rendering issues.

    Args:
        emoji_char: Single emoji character or emoji+variation selector sequence

    Returns:
        Dictionary with keys:
        - 'safe': bool - Whether emoji is considered safe
        - 'name': str - Human-readable name
        - 'width': int - Display width (usually 2)
        - 'category': str - Always "unknown" (category data not available in dynamic mode)
        - 'has_vs16': bool - Whether emoji includes variation selector
        - 'recommendation': str - Any warnings or recommendations
    """
    result: dict[str, str | bool | int | None] = {
        "safe": False,
        "name": None,
        "width": None,
        "category": "unknown",
        "has_vs16": False,
        "terminal_safe": False,
        "recommendation": "Unknown emoji",
    }

    # Early checks for ZWJ sequences and skin tone modifiers even if
    # the emoji package does not recognize the whole sequence as a single emoji.
    from styledconsole.utils.emoji_support import is_zwj_sequence

    is_zwj = is_zwj_sequence(emoji_char)
    # Check for skin tone modifiers
    has_skin_tone = any(_is_skin_tone_modifier(c) for c in emoji_char)

    if is_zwj:
        result["recommendation"] = (
            "⚠️ ZWJ sequence detected. Not supported in all terminals; "
            "treat as Tier 3 emoji. Not recommended for general terminal output."
        )
        result.update({"safe": False, "terminal_safe": _is_modern_terminal_mode()})
        return result

    if has_skin_tone:
        result["recommendation"] = (
            "⚠️ Skin tone modifier detected (Tier 2). Not supported in all terminals; "
            "may render inconsistently. Avoid for widest compatibility."
        )
        result.update({"safe": False, "terminal_safe": _is_modern_terminal_mode()})
        return result

    if not emoji.is_emoji(emoji_char):
        result["recommendation"] = "❓ Unknown/Invalid emoji. Use at your own risk."
        return result

    # Identify metadata using emoji package
    data = emoji.EMOJI_DATA.get(emoji_char, {})
    name = data.get("en", "").strip(":").replace("_", " ")

    has_vs16 = VARIATION_SELECTOR_16 in emoji_char
    is_zwj = "\u200d" in emoji_char
    # Check for skin tone modifiers
    has_skin_tone = any(0x1F3FB <= ord(c) <= 0x1F3FF for c in emoji_char)
    width = 2  # Standard emoji width

    # Determine safety
    terminal_safe = True
    safe = True
    recommendation = "✅ Safe to use"

    if is_zwj:
        terminal_safe = _is_modern_terminal_mode()
        recommendation = (
            "⚠️ ZWJ sequence detected. Not considered safe for all terminals; "
            "supported in modern terminals (Kitty, etc.) but may degrade elsewhere."
        )
        safe = False

    elif has_skin_tone:
        terminal_safe = _is_modern_terminal_mode()
        recommendation = (
            "⚠️ Skin tone modifier detected. Not considered safe for all terminals; "
            "supported in modern terminals but may degrade elsewhere."
        )
        safe = False

    elif has_vs16:
        terminal_safe = False  # VS16 often renders width 1
        result["recommendation"] = (
            "⚠️ Variation selector (U+FE0F) detected. "
            "This emoji may render with width 1 in some terminals. "
            "Automatic adjustment will apply."
        )
        recommendation = str(result["recommendation"])

    # If it passed ZWJ/Skin tone checks, it's generally "safe" in our dict sense
    # but VS16 is a special case of "safe but needs adjustment"
    if safe:
        result.update(
            {
                "safe": True,
                "name": name,
                "width": width,
                "category": "unknown",
                "has_vs16": has_vs16,
                "terminal_safe": terminal_safe,
                "recommendation": recommendation,
            }
        )

    return result


def get_safe_emojis(category: str | None = None, terminal_safe_only: bool = False) -> dict:
    """Get safe emojis, explicitly constructed from emoji package.

    Approximates the old Tier 1 list by filtering for single-codepoint emojis.
    Note: 'category' filtering is not supported in dynamic mode and will return empty if set.
    """
    if category is not None:
        # We don't have category data in dynamic emoji package easily mapped to our old categories
        return {}

    result = {}
    # Iterate all emojis - this might be slow, so we limit to short sequences
    for char, data in emoji.EMOJI_DATA.items():
        if "en" not in data:
            continue

        # Filter for Tier 1 approximation:
        # - No ZWJ
        # - No modifiers/skin tones (checking length of codepoints helps, but isn't perfect)
        # Simple heuristic: len(char) <= 2 (some have VS16 so length 2)
        if len(char) > 2:
            continue

        # Or better check explicit forbidden chars
        if "\u200d" in char:
            continue

        has_skin_tone = any(0x1F3FB <= ord(c) <= 0x1F3FF for c in char)
        if has_skin_tone:
            continue

        has_vs16 = VARIATION_SELECTOR_16 in char
        terminal_safe = not has_vs16

        if terminal_safe_only and not terminal_safe:
            continue

        name = data["en"].strip(":").replace("_", " ")

        result[char] = {
            "name": name,
            "width": 2,
            "category": "unknown",
            "has_vs16": has_vs16,
            "terminal_safe": terminal_safe,
        }

    return result


@lru_cache(maxsize=512)
def _spacing_adjustment_cached(emoji_char: str, mode: str) -> int:
    """Spacing adjustment for one emoji under a resolved width mode."""
    if not emoji.is_emoji(emoji_char):
        raise ValueError(f"Invalid emoji: {emoji_char!r}")

    # In modern terminals (Kitty, etc.), VS16 emojis render correctly at width 2
    # No adjustment needed
    if mode in ("modern", "kitty"):
        return 0

    # VS16 emojis need adjustment in standard terminals: they render as width 1
    # despite wcwidth reporting width 2.
    if VARIATION_SELECTOR_16 in emoji_char:
        return 1

    metadata_width = 2
    actual_visual_width = visual_width(emoji_char)

    if actual_visual_width < metadata_width:
        adjustment = metadata_width - actual_visual_width
        return min(adjustment, 2)

    return 0


def get_emoji_spacing_adjustment(emoji_char: str) -> int:
    """Get the number of extra spaces needed after an emoji for proper alignment.

    Args:
        emoji_char: Single emoji or emoji+modifiers sequence

    Returns:
        Number of extra spaces to add after emoji (0, 1, or 2)
    """
    return _spacing_adjustment_cached(emoji_char, _current_width_mode())


def format_emoji_with_spacing(emoji: str, text: str = "", sep: str = " ") -> str:
    """Format emoji with automatic spacing adjustment."""
    if not text:
        return emoji

    adjustment = get_emoji_spacing_adjustment(emoji)
    total_spaces = len(sep) + adjustment

    return emoji + (" " * total_spaces) + text


@lru_cache(maxsize=128)
def _emoji_adjust_pattern(emojis: frozenset[str], separator: str) -> re.Pattern[str]:
    """Compiled adjustment pattern per unique emoji set (was rebuilt per line)."""
    alt = "|".join(re.escape(e) for e in sorted(emojis, key=len, reverse=True))
    return re.compile(rf"(?P<emo>{alt}){re.escape(separator)}(?=\S)")


def adjust_emoji_spacing_in_text(
    text: str,
    separator: str = " ",
    *,
    gluing_emojis: set[str] | None = None,
) -> str:
    """Adjust spacing after emojis inside arbitrary text.

    Modified to work dynamically without a pre-computed safe list.

    Note: In export mode (render_target="image" or "html"), this function
    returns text unchanged since emoji widths are consistent in export mode.
    """
    if not text or separator == "":
        return text

    # Emojis are never ASCII; the common all-ASCII content line skips the
    # (comparatively expensive) emoji_list scan entirely.
    if text.isascii():
        return text

    # Skip emoji spacing adjustment in export mode - widths are consistent there
    render_target = get_render_target()
    if render_target in ("image", "html"):
        return text

    # New implementation pattern:
    # 1. Detect all emojis in text
    # 2. Iterate and replace if they need adjustment

    # Using emoji package to find locations
    emoji_list = emoji.emoji_list(text)
    if not emoji_list:
        return text

    # Process from end to start to maintain indices
    # Or just use replace? Replace all occurrences of specific emojis found?
    # Text might contain SAME emoji multiple times.

    # Let's use a robust approach: find unique emojis in text, check adjustment, replace.
    unique_emojis = {match["emoji"] for match in emoji_list}

    # Filter for those that need adjustment
    to_adjust = set()
    for char in unique_emojis:
        if gluing_emojis and char not in gluing_emojis:
            continue

        # Check if needs adjustment
        # Warning: get_emoji_spacing_adjustment uses visual_width which calls split_graphemes...
        try:
            adj = get_emoji_spacing_adjustment(char)
            if adj > 0:
                to_adjust.add(char)
        except ValueError:
            pass

    if not to_adjust:
        return text

    pattern = _emoji_adjust_pattern(frozenset(to_adjust), separator)

    def _repl(m: re.Match[str]) -> str:
        emo = m.group("emo")
        # We know adjustment > 0
        try:
            adj = get_emoji_spacing_adjustment(emo)
            return emo + (separator * (1 + adj))
        except ValueError:
            return m.group(0)

    return pattern.sub(_repl, text)


__all__ = [
    "AlignType",
    "adjust_emoji_spacing_in_text",
    "format_emoji_with_spacing",
    "get_emoji_spacing_adjustment",
    "get_render_target",
    "get_safe_emojis",
    "normalize_content",
    "pad_to_width",
    "set_render_target",
    "split_graphemes",
    "strip_ansi",
    "truncate_to_width",
    "validate_emoji",
    "visual_width",
]
