"""URI normalize.

Copyright (c) 2020 Nikolay Panov
SPDX-License-Identifier: MIT

"""

from .url_humanize import url_humanize
from .url_normalize import try_normalize, url_normalize

__license__ = "MIT"
__version__ = "4.1.0"

__all__ = ["try_normalize", "url_humanize", "url_normalize"]
