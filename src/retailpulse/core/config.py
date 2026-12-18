"""Application configuration and environment settings."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    SecretStr,
    ValidationError,
    model_validator,
)
from pydantic_settings import BaseSettings, SettingsConfigDict

from retailpulse.core.exceptions import ConfigurationError
from retailpulse.core.paths import CONFIG_FILE, ENV_FILE


class ConfigModel(BaseModel):
    """Base model for application configuration."""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        strict=True,
    )


class ProjectConfig(ConfigModel):
    """Project metadata and reproducibility settings."""

    name: str = Field(min_length=1)
    project_id: str = Field(min_length=1)
    random_seed: int = Field(ge=0, le=4294967295)


class DataConfig(ConfigModel):
    """Data storage configuration."""

    file_format: Literal["parquet", "csv"]
    compression: Literal["snappy", "gzip", "zstd", "none"]


class ForecastingConfig(ConfigModel):
    """Time-series forecasting configuration."""

    horizon_days: int = Field(gt=0)
    validation_days: int = Field(gt=0)
    test_days: int = Field(gt=0)
    backtest_folds: int = Field(gt=0)


class InventoryConfig(ConfigModel):
    """Inventory planning configuration."""

    target_service_level: float = Field(gt=0.0, lt=1.0)


class ExperimentationConfig(ConfigModel):
    """Statistical experimentation configuration."""

    significance_level: float = Field(gt=0.0, lt=1.0)
    statistical_power: float = Field(gt=0.0, lt=1.0)
    discount_rate: float = Field(ge=0.0, lt=1.0)


class LoggingConfig(ConfigModel):
    """Application logging configuration."""

    max_file_size_mb: int = Field(gt=0, le=1024)
    backup_count: int = Field(ge=1, le=100)
    file_enabled: bool


class RetryConfig(ConfigModel):
    """Retry and recovery policy configuration."""

    max_attempts: int = Field(ge=1, le=10)

    initial_delay_seconds: float = Field(
        gt=0.0,
        le=300.0,
    )

    max_delay_seconds: float = Field(
        gt=0.0,
        le=3600.0,
    )

    backoff_multiplier: float = Field(
        ge=1.0,
        le=10.0,
    )

    jitter_enabled: bool

    @model_validator(mode="after")
    def validate_delays(self) -> "RetryConfig":
        """Verify consistency between retry delay settings."""

        if self.initial_delay_seconds > self.max_delay_seconds:
            raise ValueError("Initial delay cannot exceed maximum delay.")

        return self


class AppConfig(ConfigModel):
    """Complete application configuration."""

    project: ProjectConfig
    retry: RetryConfig
    data: DataConfig
    forecasting: ForecastingConfig
    inventory: InventoryConfig
    experimentation: ExperimentationConfig
    logging: LoggingConfig


class EnvironmentSettings(BaseSettings):
    """Environment-specific application settings."""

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        env_prefix="RP_",
        case_sensitive=False,
        extra="forbid",
        frozen=True,
        hide_input_in_errors=True,
    )

    environment: Literal[
        "development",
        "testing",
        "production",
    ] = "development"

    debug: bool = False

    log_level: Literal[
        "DEBUG",
        "INFO",
        "WARNING",
        "ERROR",
        "CRITICAL",
    ] = "INFO"

    db_host: str = Field(default="localhost", min_length=1)
    db_port: int = Field(default=5432, ge=1, le=65535)
    db_name: str = Field(default="retailpulse", min_length=1)
    db_user: str = Field(default="retailpulse_user", min_length=1)
    db_password: SecretStr | None = None

    @model_validator(mode="after")
    def validate_production_settings(self) -> "EnvironmentSettings":
        """Reject unsafe production configuration."""

        if self.environment == "production":
            if self.debug:
                raise ValueError("Debug mode must be disabled in production.")

            if (
                self.db_password is None
                or not self.db_password.get_secret_value().strip()
            ):
                raise ValueError("Database password is required in production.")

        return self


def load_yaml_config(
    config_path: Path = CONFIG_FILE,
) -> AppConfig:
    """Load and validate application configuration."""

    try:
        with config_path.open(
            "r",
            encoding="utf-8",
        ) as file:
            raw_config = yaml.safe_load(file)

    except FileNotFoundError as error:
        raise ConfigurationError(
            "The application configuration file was not found."
        ) from error

    except PermissionError as error:
        raise ConfigurationError(
            "Permission denied while reading configuration."
        ) from error

    except yaml.YAMLError as error:
        raise ConfigurationError(
            "The configuration file contains invalid YAML."
        ) from error

    except UnicodeDecodeError as error:
        raise ConfigurationError(
            "The configuration file encoding is invalid."
        ) from error

    except OSError as error:
        raise ConfigurationError(
            "Unable to read the application configuration."
        ) from error

    if not isinstance(raw_config, dict):
        raise ConfigurationError("The configuration must contain a YAML mapping.")

    try:
        return AppConfig.model_validate(raw_config)

    except ValidationError as error:
        raise ConfigurationError(
            "Application configuration validation failed."
        ) from error


@lru_cache(maxsize=1)
def get_config() -> AppConfig:
    """Return cached application configuration."""

    return load_yaml_config()


@lru_cache(maxsize=1)
def get_settings() -> EnvironmentSettings:
    """Return cached and validated environment settings."""

    try:
        return EnvironmentSettings()

    except ValidationError as error:
        raise ConfigurationError(
            "Environment configuration validation failed."
        ) from error
