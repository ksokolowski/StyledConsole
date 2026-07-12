"""Representative colors for effects, shared across render backends.

The object-pipeline terminal renderer and the HTML renderer both reduce an
effect to a single representative color (border styling, banner color).
Keeping that reduction in one place guarantees the backends stay
consistent — previously each maintained its own 8-entry map with different
fallback behavior (HTML fell back to grey, terminal crashed).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from styledconsole.effects.spec import EffectSpec


def representative_color(effect: str | EffectSpec | None) -> str | None:
    """Return the first concrete color of an effect, or None.

    None means the effect is procedural (rainbows — no fixed color list),
    unknown, or absent; callers decide whether that warrants a warning
    (use :func:`is_registered_effect` to distinguish unknown from
    procedural).
    """
    if effect is None:
        return None

    from styledconsole.effects.registry import EFFECTS
    from styledconsole.effects.spec import EffectSpec

    if isinstance(effect, EffectSpec):
        return effect.colors[0] if effect.colors else None

    try:
        spec = EFFECTS.get(effect)
    except KeyError:
        return None
    return spec.colors[0] if spec.colors else None


def is_registered_effect(effect: str | EffectSpec | None) -> bool:
    """Whether the effect is an EffectSpec or a registered preset name."""
    if effect is None:
        return False

    from styledconsole.effects.registry import EFFECTS
    from styledconsole.effects.spec import EffectSpec

    if isinstance(effect, EffectSpec):
        return True
    return effect in EFFECTS
