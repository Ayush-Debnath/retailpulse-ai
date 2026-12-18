"""Evaluate the M5 profiling report against data quality rules."""

import json
import subprocess
import sys
from dataclasses import asdict
from datetime import UTC, datetime

from retailpulse.core.exceptions import (
    DataQualityError,
    RetailPulseError,
)
from retailpulse.core.logger import get_logger
from retailpulse.core.paths import PROJECT_ROOT
from retailpulse.validation.quality import (
    enforce_quality,
    evaluate_quality,
    load_quality_config,
    resolve_metric,
    summarize_quality,
)

logger = get_logger("validation.quality")

PROFILE_FILE = PROJECT_ROOT / "artifacts" / "profiling" / "m5_overview.json"

REPORT_FILE = PROJECT_ROOT / "artifacts" / "quality" / "m5_quality.json"


def refresh_profile() -> None:
    """Generate fresh profiling metrics before quality assessment."""

    profiling_script = PROJECT_ROOT / "scripts" / "profile_m5.py"

    PROFILE_FILE.unlink(missing_ok=True)

    logger.info("Generating fresh M5 profiling report.")

    try:
        subprocess.run(
            [
                sys.executable,
                str(profiling_script),
            ],
            cwd=PROJECT_ROOT,
            check=True,
            timeout=1800,
        )

    except (
        subprocess.CalledProcessError,
        subprocess.TimeoutExpired,
        OSError,
    ) as error:
        raise DataQualityError(
            "Unable to generate a fresh profiling report."
        ) from error

    if not PROFILE_FILE.is_file():
        raise DataQualityError("Profiling completed without producing a report.")

    logger.info("Fresh profiling report generated.")


def main() -> int:
    """Generate and enforce the M5 quality assessment."""

    print("=" * 80)
    print("RETAILPULSE AI - DATA QUALITY ASSESSMENT")
    print("=" * 80)

    try:
        REPORT_FILE.unlink(missing_ok=True)

        config = load_quality_config()

        refresh_profile()

        report = json.loads(PROFILE_FILE.read_text(encoding="utf-8"))

        if report["dataset"] != config.dataset:
            raise DataQualityError(
                "Profiling report dataset does not match quality configuration."
            )

        profiles = report["profiles"]

        observations = resolve_metric(
            profiles,
            "daily_sales.observations",
        )

        missing_prices = resolve_metric(
            profiles,
            "daily_sales.missing_price_days",
        )

        if observations <= 0:
            raise DataQualityError("Daily observation count must be positive.")

        if not 0 <= missing_prices <= observations:
            raise DataQualityError("Invalid missing price observation count.")

        profiles["daily_sales"]["missing_price_pct"] = (
            missing_prices / observations * 100
        )

        results = evaluate_quality(config, profiles)

        summary = summarize_quality(results)

        print(f"\nDataset: {config.dataset}")
        print(f"Rule configuration: {config.version}")
        print(f"Profile generated: {report['generated_at_utc']}")

        print("\n[QUALITY RULES]\n")

        for result in results:
            print(f"[{result.status:<7}] {result.rule_id} | {result.description}")

            print(
                f"          Actual: {result.actual:,.4f} | "
                f"Expected: {result.operator} "
                f"{result.threshold}"
            )

        print("\n[SUMMARY]\n")

        for name, value in summary.items():
            print(f"{name:<20} {value}")

        quality_report = {
            "dataset": config.dataset,
            "configuration_version": config.version,
            "generated_at_utc": datetime.now(UTC).isoformat(),
            "source_profile_timestamp": report["generated_at_utc"],
            "summary": summary,
            "results": [asdict(result) for result in results],
        }

        REPORT_FILE.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        REPORT_FILE.write_text(
            json.dumps(
                quality_report,
                indent=4,
                allow_nan=False,
            )
            + "\n",
            encoding="utf-8",
        )

        print(f"\nReport: {REPORT_FILE}")

        enforce_quality(results)

        if summary["overall_status"] == "WARNING":
            logger.warning("Data quality assessment completed with warnings.")

        print("\nDOWNSTREAM PROCESSING PERMITTED")

        return 0

    except (
        RetailPulseError,
        OSError,
        ValueError,
        KeyError,
        TypeError,
    ):
        logger.exception("Data quality assessment failed.")

        print("\nDOWNSTREAM PROCESSING BLOCKED")

        return 1


if __name__ == "__main__":
    sys.exit(main())
