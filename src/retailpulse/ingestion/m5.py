"""Acquire and verify the M5 Forecasting dataset."""

import hashlib
import json
import shutil
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile

from retailpulse.core.exceptions import DataIngestionError
from retailpulse.core.logger import get_logger
from retailpulse.core.paths import BRONZE_DIR

logger = get_logger("ingestion.m5")

COMPETITION = "m5-forecasting-accuracy"

SOURCE_URL = "https://www.kaggle.com/competitions/m5-forecasting-accuracy/data"

M5_DIR = BRONZE_DIR / "m5"

ARCHIVE_NAME = f"{COMPETITION}.zip"

EXPECTED_ARCHIVE_SHA256 = (
    "0349ba38a2efd30d0f5acc6394c1110e140e1a990c650d7b5ca44c5b25dd12f5"
)

EXPECTED_FILES = (
    "calendar.csv",
    "sales_train_evaluation.csv",
    "sales_train_validation.csv",
    "sample_submission.csv",
    "sell_prices.csv",
)

CHUNK_SIZE = 1024 * 1024


def calculate_sha256(file_path: Path) -> str:
    """Calculate SHA-256 without loading the entire file into memory."""

    digest = hashlib.sha256()

    with file_path.open("rb") as source:
        while chunk := source.read(CHUNK_SIZE):
            digest.update(chunk)

    return digest.hexdigest()


def verify_archive(
    archive_path: Path,
    expected_hash: str,
) -> str:
    """Verify the archive against the recorded dataset fingerprint."""

    if not archive_path.is_file():
        raise DataIngestionError(f"Archive does not exist: {archive_path.name}")

    actual_hash = calculate_sha256(archive_path)

    if actual_hash != expected_hash.lower():
        raise DataIngestionError(
            f"Archive checksum mismatch for {archive_path.name}. "
            "Source data may have changed or become corrupted."
        )

    return actual_hash


def download_archive(
    archive_dir: Path,
    expected_hash: str,
) -> Path:
    """Download and verify the archive when it is unavailable locally."""

    archive_dir.mkdir(parents=True, exist_ok=True)

    archive_path = archive_dir / ARCHIVE_NAME

    if archive_path.exists():
        logger.info("Reusing existing M5 archive.")
        verify_archive(archive_path, expected_hash)
        return archive_path

    kaggle = shutil.which("kaggle")

    if kaggle is None:
        raise DataIngestionError(
            "Kaggle CLI is unavailable. Install and authenticate it first."
        )

    logger.info("Downloading M5 competition archive.")

    with TemporaryDirectory(dir=archive_dir) as temporary_directory:
        temporary_path = Path(temporary_directory)

        try:
            subprocess.run(
                [
                    kaggle,
                    "competitions",
                    "download",
                    COMPETITION,
                    "-p",
                    str(temporary_path),
                ],
                check=True,
                timeout=600,
            )
        except (
            subprocess.CalledProcessError,
            subprocess.TimeoutExpired,
            OSError,
        ) as error:
            raise DataIngestionError("M5 archive download failed.") from error

        downloaded_archive = temporary_path / ARCHIVE_NAME

        verify_archive(downloaded_archive, expected_hash)

        downloaded_archive.rename(archive_path)

    logger.info("M5 archive downloaded and verified.")

    return archive_path


def extract_and_verify(
    archive_path: Path,
    raw_dir: Path,
) -> dict[str, dict[str, int | str]]:
    """Extract expected CSV files and verify existing raw files."""

    raw_dir.mkdir(parents=True, exist_ok=True)

    file_metadata: dict[str, dict[str, int | str]] = {}

    try:
        with ZipFile(archive_path) as archive:
            members = archive.namelist()

            for filename in EXPECTED_FILES:
                if members.count(filename) != 1:
                    raise DataIngestionError(
                        f"Missing or duplicate archive member: {filename}"
                    )

            with TemporaryDirectory(dir=raw_dir) as temporary_directory:
                staging_dir = Path(temporary_directory)

                for filename in EXPECTED_FILES:
                    destination = raw_dir / filename
                    staged_file = staging_dir / filename

                    digest = hashlib.sha256()

                    with (
                        archive.open(filename) as source,
                        staged_file.open("wb") as output,
                    ):
                        while chunk := source.read(CHUNK_SIZE):
                            digest.update(chunk)
                            output.write(chunk)

                    expected_hash = digest.hexdigest()

                    if destination.exists():
                        if calculate_sha256(destination) != expected_hash:
                            raise DataIngestionError(
                                f"Raw file checksum mismatch: {filename}"
                            )

                        logger.info("Verified existing file: %s", filename)
                    else:
                        staged_file.rename(destination)

                        logger.info("Extracted file: %s", filename)

                    file_metadata[filename] = {
                        "size_bytes": destination.stat().st_size,
                        "sha256": expected_hash,
                    }

    except BadZipFile as error:
        raise DataIngestionError("M5 ZIP archive is invalid or corrupted.") from error

    return file_metadata


def acquire_m5(base_dir: Path = M5_DIR) -> Path:
    """Execute the complete M5 acquisition workflow."""

    archive_dir = base_dir / "archive"
    raw_dir = base_dir / "raw"
    metadata_dir = base_dir / "metadata"

    metadata_dir.mkdir(parents=True, exist_ok=True)

    logger.info("Starting M5 dataset acquisition.")

    archive_path = download_archive(
        archive_dir,
        EXPECTED_ARCHIVE_SHA256,
    )

    files = extract_and_verify(
        archive_path,
        raw_dir,
    )

    manifest = {
        "dataset": COMPETITION,
        "source": SOURCE_URL,
        "verified_at_utc": datetime.now(UTC).isoformat(),
        "archive": {
            "filename": archive_path.name,
            "size_bytes": archive_path.stat().st_size,
            "sha256": EXPECTED_ARCHIVE_SHA256,
        },
        "file_count": len(files),
        "total_size_bytes": sum(
            int(metadata["size_bytes"]) for metadata in files.values()
        ),
        "files": files,
    }

    manifest_path = metadata_dir / "manifest.json"

    with TemporaryDirectory(dir=metadata_dir) as temporary_directory:
        temporary_manifest = Path(temporary_directory) / "manifest.json"

        temporary_manifest.write_text(
            json.dumps(manifest, indent=4) + "\n",
            encoding="utf-8",
        )

        temporary_manifest.replace(manifest_path)

    logger.info(
        "M5 acquisition completed successfully. Verified %d files.",
        len(files),
    )

    return manifest_path
