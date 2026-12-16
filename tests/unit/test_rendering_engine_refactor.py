"""Regression test for refactored RenderingEngine.print_frame helpers.

Ensures frame rendering still succeeds with gradients, colors, title after
the print_frame helper refactors.
"""

import warnings

from styledconsole.console import Console


def test_frame_gradient_renders_without_error():
    console = Console(record=True)
    # Legacy gradient params emit an expected DeprecationWarning
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        console.frame(
            ["Line A", "Line B", "Line C"],
            title="Refactor Test 🚀",
            border="rounded",
            start_color="red",
            end_color="blue",
            content_color=None,
        )
    exported = console.export_text()
    # Basic regression assertions: all lines appear in plain text export
    assert "Line A" in exported
    assert "Line B" in exported
    assert "Line C" in exported
