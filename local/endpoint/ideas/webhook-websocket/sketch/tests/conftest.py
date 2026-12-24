"""Makes the sketch importable as `endpoint.ext`."""
from __future__ import annotations
from pathlib import Path

import endpoint


endpoint.__path__.append(str(Path(__file__).parents[1]))
