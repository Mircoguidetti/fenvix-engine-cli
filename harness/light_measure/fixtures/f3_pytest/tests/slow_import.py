"""F3/F4: sleeps LM_DELAY_MS at import (once per process that collects the suite)."""
import os
import time

_ms = int(os.environ.get("LM_DELAY_MS", "0") or 0)
if _ms > 0:
    time.sleep(_ms / 1000.0)
VALUE = 42
