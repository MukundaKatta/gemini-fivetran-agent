"""Pytest config: force stub mode for every test.

The test modules themselves also set GEMINI_FIVETRAN_STUB at import time,
so the suite runs identically under the standard-library runner
(``python -m unittest discover -s tests``) where this file is ignored.
"""

import os

os.environ.setdefault("GEMINI_FIVETRAN_STUB", "1")
