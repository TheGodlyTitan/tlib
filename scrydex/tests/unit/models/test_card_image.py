"""`CardImage.get_url`, which is where a size is chosen.

The three sizes are three URLs the API already serves, so the model
answers which one rather than the image client taking a size. Offline,
no key: one model, three reads.
"""
from __future__ import annotations

import pytest

from scrydex.lib import ImageSize
from scrydex.models import CardImage


IMAGE = CardImage(
    small  = "https://images.scrydex.com/pokemon/me1-1/small",
    medium = "https://images.scrydex.com/pokemon/me1-1/medium",
    large  = "https://images.scrydex.com/pokemon/me1-1/large",
)


@pytest.mark.parametrize("size", tuple(ImageSize))
def test_get_url_answers_the_url_the_size_names(size):
    """Return the URL whose path matches each requested image size."""
    assert str(IMAGE.get_url(size)) == str(getattr(IMAGE, size.value))
    assert size.value in str(IMAGE.get_url(size))


def test_the_default_size_is_large():
    """Use the large URL when no image size is supplied."""
    assert IMAGE.get_url() == IMAGE.large
