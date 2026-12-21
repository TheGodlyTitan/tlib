"""FRED reference example."""
from .client import FRED
from .errors import FREDError
from .models import FileType, Observation, Observations, Series

__all__ = (
    "Observations",
    "Observation",
    "FREDError",
    "FileType",
    "Series",
    "FRED",
)
