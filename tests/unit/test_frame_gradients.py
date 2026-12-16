"""Frame content-gradient rendering through the public API."""

import io
import warnings

from styledconsole import Console
from styledconsole.policy import RenderPolicy


def test_frame_gradient_rendering():
    """start_color/end_color apply a gradient to frame content."""
    buffer = io.StringIO()
    console = Console(file=buffer, width=80)

    content = ["Line 1", "Line 2", "Line 3"]
    # Legacy gradient params emit an expected DeprecationWarning
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        console.frame(content, start_color="#ff0000", end_color="#0000ff", border="solid")

    output = buffer.getvalue()
    assert "Line 1" in output
    assert "Line 3" in output


def test_frame_gradient_emits_endpoint_colors():
    """The gradient's endpoint colors appear in the rendered ANSI output."""
    buffer = io.StringIO()
    console = Console(file=buffer, width=80, policy=RenderPolicy.full())

    # Legacy gradient params emit an expected DeprecationWarning
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        console.frame(
            "Line 1\nLine 2\nLine 3",
            start_color="#ff0000",
            end_color="#0000ff",
            border="solid",
        )
    output = buffer.getvalue()

    # Truecolor codes present, and the gradient actually varies per line
    import re

    colors = re.findall(r"\x1b\[38;2;(\d+);0;(\d+)m", output)
    assert len(colors) >= 3
    reds = [int(r) for r, _ in colors]
    blues = [int(b) for _, b in colors]
    # Red component decreases toward the end, blue increases
    assert reds[0] > reds[-1]
    assert blues[0] < blues[-1]
