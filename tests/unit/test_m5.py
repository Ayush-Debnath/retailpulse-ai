"""Unit tests for M5 dataset acquisition."""

import hashlib
from pathlib import Path
from zipfile import ZipFile

import pytest

from retailpulse.core.exceptions import DataIngestionError
from retailpulse.ingestion.m5 import (
    EXPECTED_FILES,
    calculate_sha256,
    extract_and_verify,
    verify_archive,
)


@pytest.fixture
def sample_archive(tmp_path: Path) -> Path:
    """Create a small synthetic M5 archive."""

    archive_path = tmp_path / "sample.zip"

    with ZipFile(archive_path, "w") as archive:
        for filename in EXPECTED_FILES:
            archive.writestr(filename, "id,value\n1,100\n")

    return archive_path


def test_sha256_calculation(tmp_path: Path) -> None:
    """Verify checksum calculation against known content."""

    file_path = tmp_path / "sample.csv"

    content = b"id,value\n1,100\n"

    file_path.write_bytes(content)

    expected = hashlib.sha256(content).hexdigest()

    assert calculate_sha256(file_path) == expected


def test_valid_archive_checksum(sample_archive: Path) -> None:
    """Accept an archive matching the expected checksum."""

    expected = calculate_sha256(sample_archive)

    assert verify_archive(sample_archive, expected) == expected


def test_invalid_archive_checksum(sample_archive: Path) -> None:
    """Reject archives whose checksum has changed."""

    with pytest.raises(DataIngestionError, match="checksum mismatch"):
        verify_archive(sample_archive, "0" * 64)


def test_missing_archive(tmp_path: Path) -> None:
    """Reject a missing archive."""

    with pytest.raises(DataIngestionError, match="does not exist"):
        verify_archive(tmp_path / "missing.zip", "0" * 64)


def test_successful_extraction(
    sample_archive: Path,
    tmp_path: Path,
) -> None:
    """Extract all expected CSV files."""

    raw_dir = tmp_path / "raw"

    metadata = extract_and_verify(sample_archive, raw_dir)

    assert set(metadata) == set(EXPECTED_FILES)

    for filename in EXPECTED_FILES:
        assert (raw_dir / filename).is_file()
        assert metadata[filename]["size_bytes"] > 0


def test_repeated_extraction(
    sample_archive: Path,
    tmp_path: Path,
) -> None:
    """Verify repeated acquisition preserves existing data."""

    raw_dir = tmp_path / "raw"

    first = extract_and_verify(sample_archive, raw_dir)

    timestamps = {name: (raw_dir / name).stat().st_mtime_ns for name in EXPECTED_FILES}

    second = extract_and_verify(sample_archive, raw_dir)

    assert first == second

    for name in EXPECTED_FILES:
        assert (raw_dir / name).stat().st_mtime_ns == timestamps[name]


def test_modified_raw_file(
    sample_archive: Path,
    tmp_path: Path,
) -> None:
    """Detect changes to previously extracted source data."""

    raw_dir = tmp_path / "raw"

    extract_and_verify(sample_archive, raw_dir)

    modified = raw_dir / "sell_prices.csv"

    modified.write_text("id,value\n1,999\n", encoding="utf-8")

    with pytest.raises(DataIngestionError, match="checksum mismatch"):
        extract_and_verify(sample_archive, raw_dir)

    assert modified.read_text(encoding="utf-8") == "id,value\n1,999\n"


def test_missing_archive_member(tmp_path: Path) -> None:
    """Reject archives missing mandatory source files."""

    archive_path = tmp_path / "incomplete.zip"

    with ZipFile(archive_path, "w") as archive:
        archive.writestr("calendar.csv", "date\n")

    with pytest.raises(DataIngestionError, match="Missing or duplicate"):
        extract_and_verify(archive_path, tmp_path / "raw")


def test_corrupted_zip(tmp_path: Path) -> None:
    """Reject invalid ZIP content."""

    archive_path = tmp_path / "corrupted.zip"

    archive_path.write_bytes(b"invalid ZIP content")

    with pytest.raises(DataIngestionError, match="corrupted"):
        extract_and_verify(archive_path, tmp_path / "raw")
