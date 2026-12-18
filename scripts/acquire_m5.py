"""Run the M5 dataset acquisition workflow."""

import json
import sys

from retailpulse.core.exceptions import RetailPulseError
from retailpulse.core.logger import get_logger
from retailpulse.ingestion.m5 import acquire_m5

logger = get_logger("acquire_m5")


def main() -> int:
    """Acquire the M5 dataset and display verification results."""

    print("=" * 65)
    print("RETAILPULSE AI - M5 DATASET ACQUISITION")
    print("=" * 65)

    try:
        manifest_path = acquire_m5()

        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    except (RetailPulseError, OSError, ValueError):
        logger.exception("M5 dataset acquisition failed.")
        return 1

    print("\n[DATASET SUMMARY]\n")

    print(f"Dataset: {manifest['dataset']}")
    print(f"Verified files: {manifest['file_count']}")

    total_mib = manifest["total_size_bytes"] / (1024**2)

    print(f"Total size: {total_mib:.2f} MiB")
    print(f"Manifest: {manifest_path}")

    print("\n[VERIFIED FILES]\n")

    for filename, metadata in manifest["files"].items():
        size_mib = metadata["size_bytes"] / (1024**2)

        print(f"{filename:<35} {size_mib:>10.2f} MiB")

    print()
    print("=" * 65)
    print("M5 DATASET ACQUISITION SUCCESSFUL")
    print("=" * 65)

    return 0


if __name__ == "__main__":
    sys.exit(main())
