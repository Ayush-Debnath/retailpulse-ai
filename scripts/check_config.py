"""Verify RetailPulse AI configuration and runtime paths."""

from retailpulse.core.config import get_config, get_settings
from retailpulse.core.paths import (
    ARTIFACTS_DIR,
    BRONZE_DIR,
    CONFIG_FILE,
    GOLD_DIR,
    LOGS_DIR,
    PROJECT_ROOT,
    SILVER_DIR,
    ensure_directories,
)


def main() -> None:
    """Validate configuration and display non-sensitive settings."""

    config = get_config()
    settings = get_settings()

    ensure_directories()

    print("=" * 60)
    print("RETAILPULSE AI - CONFIGURATION CHECK")
    print("=" * 60)

    print("\n[PROJECT]")
    print(f"Name          : {config.project.name}")
    print(f"Project ID    : {config.project.project_id}")
    print(f"Random seed   : {config.project.random_seed}")

    print("\n[ENVIRONMENT]")
    print(f"Environment   : {settings.environment}")
    print(f"Debug mode    : {settings.debug}")
    print(f"Log level     : {settings.log_level}")

    print("\n[PATHS]")
    print(f"Project root  : {PROJECT_ROOT}")
    print(f"Config file   : {CONFIG_FILE}")
    print(f"Bronze        : {BRONZE_DIR}")
    print(f"Silver        : {SILVER_DIR}")
    print(f"Gold          : {GOLD_DIR}")
    print(f"Artifacts     : {ARTIFACTS_DIR}")
    print(f"Logs          : {LOGS_DIR}")

    print("\n[FORECASTING]")
    print(f"Horizon       : {config.forecasting.horizon_days} days")
    print(f"Validation    : {config.forecasting.validation_days} days")
    print(f"Test          : {config.forecasting.test_days} days")
    print(f"Backtest folds: {config.forecasting.backtest_folds}")

    print("\n[INVENTORY]")
    print(f"Service level : {config.inventory.target_service_level:.0%}")

    print("\n[EXPERIMENTATION]")
    print(f"Alpha         : {config.experimentation.significance_level}")
    print(f"Power         : {config.experimentation.statistical_power:.0%}")
    print(f"Discount      : {config.experimentation.discount_rate:.0%}")

    print("\n[CACHE]")
    print(f"Config cached : {get_config() is config}")
    print(f"Settings cached: {get_settings() is settings}")

    print("\n" + "=" * 60)
    print("CONFIGURATION VALIDATION SUCCESSFUL")
    print("=" * 60)


if __name__ == "__main__":
    main()
