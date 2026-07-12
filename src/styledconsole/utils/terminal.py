"""Terminal capability detection utilities.

This module provides functions to detect terminal capabilities such as ANSI support,
color depth, emoji safety, and terminal dimensions.

Modern terminal detection (v0.9.6+):
Detects terminals with full Unicode/emoji support including:
- Correct VS16 width handling (no extra spaces needed)
- Proper ZWJ sequence rendering (family emoji, skin tones)
- Full truecolor support

Supported modern terminals: Kitty, WezTerm, iTerm2, Ghostty, Alacritty, Windows Terminal
"""

import os
import sys
from dataclasses import dataclass

# Modern terminals with full emoji/Unicode support
# These terminals correctly handle VS16 width and ZWJ sequences
# NOTE: VS Code is intentionally excluded - its terminal does not render
# ZWJ sequences at the expected width despite being a modern editor
MODERN_TERMINALS: dict[str, tuple[str, ...]] = {
    "kitty": ("KITTY_WINDOW_ID",),
    "wezterm": ("WEZTERM_PANE", "WEZTERM_EXECUTABLE"),
    "iterm": ("ITERM_SESSION_ID",),
    "ghostty": (),  # Uses TERM_PROGRAM detection
    "alacritty": (),  # Uses TERM_PROGRAM detection
    "windows_terminal": ("WT_SESSION",),
}


def _detect_modern_terminal() -> str | None:
    """Detect if running in a modern terminal with full Unicode support.

    Modern terminals correctly handle:
    - VS16 (Variation Selector 16) width
    - ZWJ (Zero Width Joiner) sequences
    - Full Unicode emoji rendering

    Returns:
        Terminal name (lowercase) if detected, None otherwise.

    Example:
        >>> # In Kitty terminal
        >>> _detect_modern_terminal()
        'kitty'
        >>> # In basic xterm
        >>> _detect_modern_terminal()
        None
    """
    term = os.environ.get("TERM", "").lower()
    term_program = os.environ.get("TERM_PROGRAM", "").lower()

    # Check TERM value first (most reliable for some terminals)
    if "kitty" in term:
        return "kitty"
    if "wezterm" in term:
        return "wezterm"

    # Check TERM_PROGRAM
    if term_program == "kitty":
        return "kitty"
    if term_program == "wezterm":
        return "wezterm"
    if "iterm" in term_program:
        return "iterm"
    if term_program == "ghostty":
        return "ghostty"
    if term_program == "alacritty":
        return "alacritty"
    # VS Code excluded - its terminal doesn't render ZWJ sequences correctly
    # Terminal.app (apple_terminal) excluded - it does not render VS16
    # emojis at width 2, so treating it as modern misaligns frames

    # Check environment variables for terminals that set them
    if "KITTY_WINDOW_ID" in os.environ:
        return "kitty"
    if "WEZTERM_PANE" in os.environ or "WEZTERM_EXECUTABLE" in os.environ:
        return "wezterm"
    if "ITERM_SESSION_ID" in os.environ:
        return "iterm"
    if "WT_SESSION" in os.environ:
        return "windows_terminal"

    return None


def is_modern_terminal() -> bool:
    """Check if the current terminal has modern emoji support.

    Returns:
        True if running in a terminal with full VS16/ZWJ support.

    Example:
        >>> if is_modern_terminal():
        ...     print("Full emoji support available!")
    """
    return _detect_modern_terminal() is not None


@dataclass
class TerminalProfile:
    """Represents terminal capabilities and settings.

    Attributes:
        ansi_support: Whether the terminal supports ANSI escape codes
        color_depth: Number of colors supported (8, 256, or 16777216 for truecolor)
        emoji_safe: Whether emoji rendering is likely safe
        width: Terminal width in characters
        height: Terminal height in characters
        term: Value of the TERM environment variable
        colorterm: Value of the COLORTERM environment variable
        terminal_name: Detected terminal name (kitty, wezterm, etc.) or None
        modern_emoji: Whether terminal has full VS16/ZWJ emoji support
    """

    ansi_support: bool
    color_depth: int
    emoji_safe: bool
    width: int
    height: int
    term: str | None
    colorterm: str | None
    terminal_name: str | None = None
    modern_emoji: bool = False


def detect_terminal_capabilities() -> TerminalProfile:
    """Detect current terminal capabilities.

    Detects:
    - ANSI support via isatty() and TERM environment variable
    - Color depth via COLORTERM and TERM variables
    - Emoji safety heuristically (UTF-8 locale + color support)
    - Terminal dimensions via os.get_terminal_size()

    Returns:
        TerminalProfile with detected capabilities

    Example:
        >>> profile = detect_terminal_capabilities()
        >>> if profile.ansi_support:
        ...     print("\\033[32mGreen text\\033[0m")
        >>> if profile.emoji_safe:
        ...     print("🚀 Emoji supported!")
    """
    # Check if stdout is a TTY
    is_tty = sys.stdout.isatty()

    # Get environment variables
    term = os.environ.get("TERM", "")
    colorterm = os.environ.get("COLORTERM", "")

    # Detect ANSI support
    # Supported if:
    # 1. stdout is a TTY
    # 2. TERM is not empty or "dumb"
    # 3. Not explicitly disabled via NO_COLOR or TERM=dumb
    ansi_support = (
        is_tty
        and term not in ("", "dumb")
        and "NO_COLOR" not in os.environ
        and "ANSI_COLORS_DISABLED" not in os.environ
    )

    # Detect color depth
    color_depth = _detect_color_depth(term, colorterm, ansi_support)

    # Detect emoji safety
    # Heuristic: UTF-8 locale + color support + not in CI
    emoji_safe = _detect_emoji_safety(is_tty, color_depth)

    # Get terminal dimensions
    width, height = _get_terminal_size()

    # Detect modern terminal (v0.9.6+)
    terminal_name = _detect_modern_terminal()
    modern_emoji = terminal_name is not None

    # Modern terminals are always emoji-safe — unless TERM explicitly
    # names an emoji-incapable family (a leaked TERM_PROGRAM from the
    # outer terminal must not win over TERM=vt100/linux)
    if modern_emoji and not is_emoji_incapable_terminal(term):
        emoji_safe = True

    return TerminalProfile(
        ansi_support=ansi_support,
        color_depth=color_depth,
        emoji_safe=emoji_safe,
        width=width,
        height=height,
        term=term if term else None,
        colorterm=colorterm if colorterm else None,
        terminal_name=terminal_name,
        modern_emoji=modern_emoji,
    )


def _detect_color_depth(term: str, colorterm: str, ansi_support: bool) -> int:
    """Detect terminal color depth.

    Args:
        term: Value of TERM environment variable
        colorterm: Value of COLORTERM environment variable
        ansi_support: Whether ANSI is supported

    Returns:
        Number of colors: 8, 256, or 16777216 (truecolor), or 0 if no color
    """
    if not ansi_support:
        return 0

    # DEC VT-family terminals are monochrome-safe by default. Checked
    # before COLORTERM: an inherited COLORTERM=truecolor (ssh/tmux leak)
    # must not make a vt100 receive truecolor SGR sequences.
    # FORCE_COLOR / SC_FORCE_COLOR_SYSTEM remain the escape hatches.
    if is_vt_family_terminal(term):
        return 0

    # Check for truecolor support
    if colorterm in ("truecolor", "24bit"):
        return 16777216  # 2^24 colors

    # Check TERM for color hints
    term_lower = term.lower()

    # 256 color terminals
    if "256color" in term_lower or "256" in term_lower:
        return 256

    # Basic color terminals
    if any(hint in term_lower for hint in ["color", "ansi", "xterm", "screen", "tmux", "linux"]):
        return 8

    # Default to basic ANSI colors if supported
    return 8 if ansi_support else 0


def is_vt_family_terminal(term: str | None = None) -> bool:
    """Whether TERM names a DEC VT-family terminal (vt100, vt220, vt52...).

    These predate UTF-8: emoji glyphs don't exist, box drawing uses the
    DEC Special Graphics charset rather than Unicode, and most models are
    monochrome. Requires a digit after "vt" so modern VTE-based terminals
    (TERM=vte-256color) never match.
    """
    if term is None:
        term = os.environ.get("TERM", "")
    base = term.lower().split("-")[0]
    return base.startswith("vt") and len(base) > 2 and base[2].isdigit()


def is_vte_terminal() -> bool:
    """Whether we run inside a VTE-based terminal (Ptyxis, GNOME Terminal...).

    VTE widths characters per-codepoint via wcwidth (GNOME/vte#2909):
    ZWJ sequences render as separate glyphs, VS16 emoji render narrow,
    so grapheme-cluster width models misalign frames there. VTE exports
    VTE_VERSION into child environments, which is the reliable marker.

    Revisit when the upstream fix (wip/egmont/emoji-sequences) ships in a
    released VTE — the workaround can then be gated on VTE_VERSION.
    """
    return bool(os.environ.get("VTE_VERSION"))


def is_emoji_incapable_terminal(term: str | None = None) -> bool:
    """Whether TERM names a terminal whose fonts have no emoji glyphs.

    Covers the DEC VT family and the Linux framebuffer console. Emitting
    emoji there renders tofu/'?' at a different cell width than
    visual_width() predicts, misaligning every frame border after it.
    """
    if term is None:
        term = os.environ.get("TERM", "")
    base = term.lower().split("-")[0]
    return is_vt_family_terminal(term) or base in ("linux", "console")


def _detect_emoji_safety(is_tty: bool, color_depth: int) -> bool:
    """Detect if emoji rendering is likely safe.

    Uses heuristics:
    - Requires TTY output
    - Requires color support (emoji often rely on color)
    - Terminal family must have emoji glyphs at all (not VT/Linux console)
    - UTF-8 locale (check LANG, LC_ALL, LC_CTYPE)
    - Not in CI environment (GitHub Actions, Jenkins, etc.)

    Args:
        is_tty: Whether output is to a TTY
        color_depth: Detected color depth

    Returns:
        True if emoji rendering is likely safe
    """
    if not is_tty or color_depth == 0:
        return False

    # Terminal families without emoji glyphs are unsafe regardless of
    # locale — a UTF-8 Linux console still renders emoji as tofu.
    if is_emoji_incapable_terminal():
        return False

    # Check for CI environments where emoji might not render well
    ci_vars = ["CI", "GITHUB_ACTIONS", "JENKINS_URL", "GITLAB_CI", "CIRCLECI"]
    if any(var in os.environ for var in ci_vars):
        return False

    # Check for UTF-8 locale
    locale_vars = ["LANG", "LC_ALL", "LC_CTYPE"]
    for var in locale_vars:
        value = os.environ.get(var, "")
        if value and "UTF-8" in value.upper():
            return True

    # Default to False if we can't confirm UTF-8
    return False


def _get_terminal_size() -> tuple[int, int]:
    """Get terminal dimensions.

    Returns:
        Tuple of (width, height) in characters. Returns (80, 24) as fallback.
    """
    try:
        size = os.get_terminal_size()
        return size.columns, size.lines
    except (OSError, ValueError):
        # Fallback to standard terminal size
        return 80, 24


__all__ = [
    "MODERN_TERMINALS",
    "TerminalProfile",
    "detect_terminal_capabilities",
    "is_emoji_incapable_terminal",
    "is_modern_terminal",
    "is_vt_family_terminal",
    "is_vte_terminal",
]
