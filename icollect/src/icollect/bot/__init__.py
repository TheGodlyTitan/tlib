from lib.versioning import Version

from .config import BotConfig
from .errors import *
from .client import BotClient
from .icons  import IconRegistry


__title__     = "iCollect-Bot"
__author__    = "DevTommy"
__license__   = "Proprietary"
__copyright__ = "Copyright (c) 2026 DevTommy"
__version__   = "2.2.0"


version_info = Version.from_str(__version__)


del Version
