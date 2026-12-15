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
