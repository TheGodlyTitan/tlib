from __future__ import annotations


__all__ = (
    "Declaration",
)


class Declaration:
    """Something declared on a component that may name path parameters."""

    def placeholders(self, seen: frozenset[type]) -> frozenset[str]:
        """Return every path parameter reachable through this one.

        Parameters
        ----------
        seen
            Component classes already being read, so one that mounts
            itself does not recurse.
        """
        raise NotImplementedError
