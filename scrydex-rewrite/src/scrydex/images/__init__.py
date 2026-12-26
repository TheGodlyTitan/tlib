"""Image downloads and the folder they are cached in.

Images come from their own host, cost no credits and are sent no
credentials. The cache path is the URL's path after the host, so the folder
is the whole index, and deleting it is a complete flush.
"""
from .url import *
from .cache import *
from .transport import *
from .session import *
from .client import *


__all__ = (
    "IMAGE_HOST",
    "IMAGE_SCHEME",
    "URL_SEGMENTS",
    "check_origin",
    "check_url",
    "PART_SUFFIX",
    "PART_MAX_AGE",
    "FILE_LOCK",
    "write_atomic",
    "prune_folder",
    "ImageCache",
    "run_file_work",
    "ImageTransport",
    "MAX_IMAGE_BYTES",
    "MAX_REDIRECTS",
    "ImageSession",
    "ImageClient",
)
