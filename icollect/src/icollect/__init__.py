from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent))

del Path, sys


__title__     = 'iCollect'
__author__    = 'DevTommy'
__license__   = "Proprietary"
__copyright__ = "Copyright (c) 2026 DevTommy"
__version__   = "0.30.3"


# Imported here rather than at the top of the module: `lib` is only
# importable by its bare name once the path insert above has run.
from lib.versioning import Version


version_info = Version.from_str(__version__)


del Version


