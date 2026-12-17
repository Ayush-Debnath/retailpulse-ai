"""Centralised filesystem paths for RetailPulse AI."""

import os
from pathlib import Path


def get_project_root() -> Path:
    """Resolve the project root for local or deployed environments."""

    root_override = os.getenv("RETAILPULSE_ROOT")

    if root_override:
        root = Path(root_override).expanduser()

        if not root.is_absolute():
            raise ValueError("RETAILPULSE_ROOT must be an absolute path.")

        return root.resolve()

    return Path(__file__).resolve().parents[3]


# Project root
PROJECT_ROOT = get_project_root()

# Configuration
CONFIG_DIR = PROJECT_ROOT / "configs"
CONFIG_FILE = CONFIG_DIR / "config.yaml"
ENV_FILE = PROJECT_ROOT / ".env"

# Data storage
DATA_DIR = PROJECT_ROOT / "data"

BRONZE_DIR = DATA_DIR / "bronze"
SILVER_DIR = DATA_DIR / "silver"
GOLD_DIR = DATA_DIR / "gold"
EXTERNAL_DIR = DATA_DIR / "external"

# Application outputs
ARTIFACTS_DIR = PROJECT_ROOT / "artifacts"
LOGS_DIR = PROJECT_ROOT / "logs"
REPORTS_DIR = PROJECT_ROOT / "reports"
FIGURES_DIR = REPORTS_DIR / "figures"

# Other project directories
SQL_DIR = PROJECT_ROOT / "sql"
NOTEBOOKS_DIR = PROJECT_ROOT / "notebooks"


def ensure_directories() -> None:
    """Create required runtime directories if they do not exist."""

    directories = (
        BRONZE_DIR,
        SILVER_DIR,
        GOLD_DIR,
        EXTERNAL_DIR,
        ARTIFACTS_DIR,
        LOGS_DIR,
        REPORTS_DIR,
        FIGURES_DIR,
    )

    for directory in directories:
        directory.mkdir(
            parents=True,
            exist_ok=True,
        )
