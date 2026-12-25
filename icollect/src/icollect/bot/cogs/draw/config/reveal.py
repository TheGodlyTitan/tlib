from __future__ import annotations
from pathlib import Path

from pydantic import (
    field_validator,
    BaseModel,
    Field,
)


class RevealConfig(BaseModel):
    """
    Configuration for the mystery reveal (hide/reveal) feature.

    A draw rarer than `1 / threshold_denominator` arrives face-down: the
    card's details are spoilered and its art replaced by a placeholder
    until the player presses Reveal.

    Eligibility is the roll odds, not per-print data
    -----------------------------------------------
    The previous version's docstring claimed eligibility came from a
    `MYSTERY_REVEAL` bit on `Print.flags`, authored per card in
    YAML. No such flag exists in `PrintFlags` and no code ever read one —
    the implementation has always compared the roll's odds against this
    threshold, which is what is documented here. Odds are the better
    trigger anyway: they already account for how filtered the pool was,
    so the same card is a mystery in a pool where it is genuinely rare
    and ordinary in one built around it.

    Attributes
    ----------
    enabled : `bool`
        Whether the mystery reveal feature is active.
    image_url : `str`
        Path or URL to the image shown before the player reveals their
        card. A local file path is checked to exist at load; a URL
        (http/https) is accepted as-is.
    threshold_denominator : `int`
        The "1 in N" cutoff for what counts as reveal-worthy, expressed
        as N for readability in YAML. Use `threshold` for the converted
        probability.
    """

    enabled:               bool
    image_url:             str
    threshold_denominator: int = Field(alias="threshold", gt=1)

    # ── Threshold ─────────────────────────────────────────────────────────────

    @property
    def threshold(self) -> float:
        """The reveal cutoff as a probability (1 / threshold_denominator)."""
        return 1 / self.threshold_denominator

    def covers(self, odds: float) -> bool:
        """
        Whether a roll at these odds should arrive hidden.

        Parameters
        ----------
        odds : `float`
            The rolled print's odds in its pool.

        Returns
        -------
        `bool`
            True if the feature is on and the odds are at or below the
            threshold. A disabled feature covers nothing, so callers need
            no separate `enabled` check.
        """
        if not self.enabled:
            return False
        return odds <= self.threshold

    # ── Image ─────────────────────────────────────────────────────────────────

    @property
    def is_remote(self) -> bool:
        """Whether `image_url` points to an offsite image, not a local file."""
        return self.image_url.startswith(("http://", "https://"))

    @property
    def local_path(self) -> Path | None:
        """
        The placeholder as a filesystem path, or None when it is remote.

        Exists because a local placeholder has to be *uploaded* with the
        message and referenced as `attachment://<filename>`, while a
        remote one is just a URL. The previous version stored only the
        raw string and then called `.name` on it in two places — a `str`
        has no `.name`, so every hidden draw with a local placeholder
        raised `AttributeError` before it could send.
        """
        if self.is_remote:
            return None
        return Path(self.image_url)

    @property
    def filename(self) -> str | None:
        """
        The placeholder's bare filename, for an `attachment://` reference.

        None when the image is remote. Discord resolves
        `attachment://<filename>` against the files uploaded with the same
        message, so this must be the basename — the previous version
        embedded the whole relative path, which never resolved.
        """
        path = self.local_path
        return path.name if path is not None else None

    @property
    def attachment_url(self) -> str:
        """
        The URL an embed should point its image at.

        A remote placeholder is used directly; a local one is referenced
        through the attachment that accompanies it.
        """
        if self.is_remote:
            return self.image_url
        return f"attachment://{self.filename}"

    # ── Validation ────────────────────────────────────────────────────────────

    @field_validator("image_url")
    @classmethod
    def validate_image(cls, value: str) -> str:
        """
        Check that a local placeholder exists, at load rather than at use.

        A missing file would otherwise surface on the first rare pull —
        the least convenient moment, and one that may be days after the
        config changed.
        """
        if value.startswith(("http://", "https://")):
            return value

        if not Path(value).is_file():
            raise ValueError(f"Reveal image not found: {value}")

        return value
