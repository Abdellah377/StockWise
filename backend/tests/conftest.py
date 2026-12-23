"""Set an isolated test environment before application modules are imported."""

import os
from pathlib import Path
import tempfile
import uuid


if os.getenv("RUN_MYSQL_INTEGRATION") != "1":
    database_path = Path(tempfile.gettempdir()) / f"stockwise-tests-{uuid.uuid4().hex}.db"
    os.environ["APP_ENV"] = "testing"
    os.environ["AUTH_ENABLED"] = "false"
    os.environ["DATABASE_URL"] = f"sqlite:///{database_path.as_posix()}"

# Tests exercise V6 against the synthetic SIM001 dataset unless a test
# explicitly switches to operational validation.
os.environ.setdefault("FORECAST_DATA_SOURCE", "simulation")
os.environ.setdefault("FORECAST_STORE_ID", "")
