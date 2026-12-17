"""Unit tests for RetailPulse AI filesystem paths."""

from pathlib import Path

import pytest

from retailpulse.core import paths


def test_default_project_root(monkeypatch):
    """Resolve the project root without an environment override."""

    monkeypatch.delenv("RETAILPULSE_ROOT", raising=False)

    expected_root = Path(paths.__file__).resolve().parents[3]

    assert paths.get_project_root() == expected_root


def test_custom_project_root(tmp_path, monkeypatch):
    """Accept an absolute project root override."""

    custom_root = tmp_path / "custom_project"

    monkeypatch.setenv("RETAILPULSE_ROOT", str(custom_root))

    assert paths.get_project_root() == custom_root.resolve()


def test_relative_project_root_rejected(monkeypatch):
    """Reject relative project root overrides."""

    monkeypatch.setenv("RETAILPULSE_ROOT", "relative/project")

    with pytest.raises(ValueError):
        paths.get_project_root()


def test_ensure_directories(tmp_path, monkeypatch):
    """Create runtime directories safely and repeatedly."""

    directories = {
        "BRONZE_DIR": tmp_path / "data" / "bronze",
        "SILVER_DIR": tmp_path / "data" / "silver",
        "GOLD_DIR": tmp_path / "data" / "gold",
        "EXTERNAL_DIR": tmp_path / "data" / "external",
        "ARTIFACTS_DIR": tmp_path / "artifacts",
        "LOGS_DIR": tmp_path / "logs",
        "REPORTS_DIR": tmp_path / "reports",
        "FIGURES_DIR": tmp_path / "reports" / "figures",
    }

    for name, directory in directories.items():
        monkeypatch.setattr(paths, name, directory)

    paths.ensure_directories()

    for directory in directories.values():
        assert directory.is_dir()

    marker = directories["BRONZE_DIR"] / "existing.csv"

    marker.write_text("product_id\nP001\n", encoding="utf-8")

    paths.ensure_directories()

    assert marker.read_text(encoding="utf-8") == "product_id\nP001\n"

    for directory in directories.values():
        assert directory.is_dir()
