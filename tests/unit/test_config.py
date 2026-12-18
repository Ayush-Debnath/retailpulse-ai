"""Unit tests for RetailPulse AI configuration management."""

import os
from functools import partial
from pathlib import Path
from unittest.mock import patch

import pytest
import yaml
from pydantic import ValidationError

from retailpulse.core import config
from retailpulse.core.config import (
    EnvironmentSettings,
    get_config,
    get_settings,
    load_yaml_config,
)
from retailpulse.core.exceptions import ConfigurationError
from retailpulse.core.paths import CONFIG_FILE


@pytest.fixture(autouse=True)
def isolate_rp_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Remove host RP_ environment variables to isolate configuration tests."""
    for key in list(os.environ):
        if key.upper().startswith("RP_"):
            monkeypatch.delenv(key, raising=False)


@pytest.mark.parametrize(
    "port",
    [1, 2, 5432, 65534, 65535],
)
def test_valid_database_ports(port: int) -> None:
    """Verify valid database port boundaries."""

    settings = EnvironmentSettings(
        _env_file=None,
        db_port=port,
    )

    assert settings.db_port == port


@pytest.mark.parametrize(
    "port",
    [-1, 0, 65536, 99999],
)
def test_invalid_database_ports(port: int) -> None:
    """Reject database ports outside the permitted range."""
    with pytest.raises(ValidationError) as captured:
        EnvironmentSettings(
            _env_file=None,
            db_port=port,
        )

    errors = captured.value.errors()
    assert any(error["loc"] == ("db_port",) for error in errors)


@pytest.fixture
def isolated_config_cache(monkeypatch):
    """Isolate cached configuration and disable local dotenv loading."""

    get_config.cache_clear()
    get_settings.cache_clear()

    monkeypatch.setattr(
        config,
        "EnvironmentSettings",
        partial(EnvironmentSettings, _env_file=None),
    )

    try:
        yield
    finally:
        get_config.cache_clear()
        get_settings.cache_clear()


def test_production_rejects_debug_mode():
    """Production must reject enabled debugging."""

    with pytest.raises(ValidationError) as captured:
        EnvironmentSettings(
            _env_file=None,
            environment="production",
            debug=True,
            db_password="test-only-password",
        )

    assert captured.value.errors()[0]["loc"] == ()


@pytest.mark.parametrize("password", [None, "", "   "])
def test_production_requires_password(password):
    """Production must reject missing or blank database passwords."""

    with pytest.raises(ValidationError) as captured:
        EnvironmentSettings(
            _env_file=None,
            environment="production",
            debug=False,
            db_password=password,
        )

    assert captured.value.errors()[0]["loc"] == ()


def test_valid_production_settings():
    """Accept a correctly configured production environment."""

    settings = EnvironmentSettings(
        _env_file=None,
        environment="production",
        debug=False,
        db_password="test-only-password",
    )

    assert settings.environment == "production"
    assert settings.debug is False
    assert settings.db_password is not None


def test_password_masked_in_representation():
    """Prevent accidental password exposure in settings representations."""

    password = "dummy-sensitive-test-value"

    settings = EnvironmentSettings(
        _env_file=None,
        db_password=password,
    )

    assert password not in repr(settings)
    assert password not in str(settings)


def test_load_valid_yaml_configuration():
    """Verify the committed application configuration is valid."""

    settings = load_yaml_config(CONFIG_FILE)

    assert settings.project.project_id == "NSR-2026-047"
    assert settings.forecasting.horizon_days > 0
    assert 0 < settings.inventory.target_service_level < 1


def test_missing_configuration_file(tmp_path):
    """Preserve the native cause when configuration is missing."""

    missing_file = tmp_path / "missing.yaml"

    with pytest.raises(ConfigurationError) as captured:
        load_yaml_config(missing_file)

    assert isinstance(captured.value.__cause__, FileNotFoundError)


@pytest.mark.parametrize(
    "content",
    [
        "",
        "[]",
        "- sales\n- inventory",
        "42",
        "true",
        "RetailPulse",
    ],
)
def test_invalid_yaml_root(tmp_path, content):
    """Reject YAML documents without a mapping root."""

    file = tmp_path / "config.yaml"
    file.write_text(content, encoding="utf-8")

    with pytest.raises(ConfigurationError):
        load_yaml_config(file)


def test_configuration_invalid_encoding(tmp_path):
    """Reject configuration files containing invalid UTF-8."""

    file = tmp_path / "config.yaml"
    file.write_bytes(b"\xff\xfe\x80\x81")

    with pytest.raises(ConfigurationError) as captured:
        load_yaml_config(file)

    assert isinstance(captured.value.__cause__, UnicodeDecodeError)


@pytest.mark.parametrize(
    "error_type",
    [PermissionError, OSError],
)
def test_configuration_filesystem_errors(tmp_path, error_type):
    """Translate filesystem failures into configuration errors."""

    file = tmp_path / "config.yaml"
    native_error = error_type("Simulated filesystem failure.")

    with (
        patch.object(Path, "open", side_effect=native_error),
        pytest.raises(ConfigurationError) as captured,
    ):
        load_yaml_config(file)

    assert captured.value.__cause__ is native_error


@pytest.mark.parametrize(
    "service_level",
    [-0.5, 0.0, 1.0, 1.5],
)
def test_invalid_inventory_service_level(tmp_path, service_level):
    """Reject inventory service levels outside the permitted range."""

    raw_config = yaml.safe_load(CONFIG_FILE.read_text(encoding="utf-8"))

    raw_config["inventory"]["target_service_level"] = service_level

    file = tmp_path / "config.yaml"

    file.write_text(
        yaml.safe_dump(raw_config),
        encoding="utf-8",
    )

    with pytest.raises(ConfigurationError) as captured:
        load_yaml_config(file)

    cause = captured.value.__cause__

    assert isinstance(cause, ValidationError)

    assert any(
        error["loc"] == ("inventory", "target_service_level")
        for error in cause.errors()
    )


def test_missing_forecasting_section(tmp_path):
    """Reject configuration missing the forecasting section."""

    raw_config = yaml.safe_load(CONFIG_FILE.read_text(encoding="utf-8"))

    del raw_config["forecasting"]

    file = tmp_path / "config.yaml"

    file.write_text(
        yaml.safe_dump(raw_config),
        encoding="utf-8",
    )

    with pytest.raises(ConfigurationError) as captured:
        load_yaml_config(file)

    cause = captured.value.__cause__

    assert isinstance(cause, ValidationError)

    assert any(error["loc"] == ("forecasting",) for error in cause.errors())


def test_configuration_is_cached(isolated_config_cache):
    """Repeated configuration requests should reuse the cached object."""

    first = get_config()
    second = get_config()

    assert first is second
    assert get_config.cache_info().hits == 1


def test_settings_cache_invalidation(
    isolated_config_cache,
    monkeypatch,
):
    """Verify settings remain cached until explicitly invalidated."""

    monkeypatch.setenv("RP_DB_PORT", "5432")

    first = get_settings()

    monkeypatch.setenv("RP_DB_PORT", "6543")

    second = get_settings()

    assert first is second
    assert second.db_port == 5432

    get_settings.cache_clear()

    third = get_settings()

    assert third is not first
    assert third.db_port == 6543


def test_invalid_environment_settings_wrapped(
    isolated_config_cache,
    monkeypatch,
):
    """Translate environment validation errors into application errors."""

    monkeypatch.setenv("RP_DB_PORT", "99999")

    with pytest.raises(ConfigurationError) as captured:
        get_settings()

    assert isinstance(captured.value.__cause__, ValidationError)
