"""Exceptions `fmriqa_web` raises."""

from fmriqa.exceptions import FmriqaError

__all__ = ["NameCollisionError"]


class NameCollisionError(FmriqaError, ValueError):
    """Two files would be filed under one name.

    The browser has no filesystem to refuse the second write, so naming refuses
    up front. `collisions` maps each contested filed name to the input names
    that would have received it.
    """

    def __init__(self, collisions: dict[str, tuple[str, ...]]) -> None:
        self.collisions = collisions
        detail = "; ".join(
            f"{filed!r} <- {', '.join(sources)}"
            for filed, sources in sorted(collisions.items())
        )
        super().__init__(f"files would be filed under the same name: {detail}")
