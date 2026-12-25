from lib.versioning import Version


__title__     = "iCollect-API"
__author__    = "DevTommy"
__license__   = "Proprietary"
__copyright__ = "Copyright (c) 2026 DevTommy"
__version__   = "1.4.0"


version_info = Version.from_str(__version__)


del Version
