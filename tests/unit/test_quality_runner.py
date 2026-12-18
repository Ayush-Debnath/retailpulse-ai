"""Tests for profiling freshness and quality orchestration."""

import subprocess

import pytest
from scripts import check_data_quality as runner

from retailpulse.core.exceptions import DataQualityError


def test_stale_profile_replaced(tmp_path, monkeypatch) -> None:
    """Verify that a previous profile is removed before execution."""

    profile = tmp_path / "profile.json"

    profile.write_text("stale", encoding="utf-8")

    monkeypatch.setattr(runner, "PROFILE_FILE", profile)

    def fake_run(*args, **kwargs):
        assert not profile.exists()

        profile.write_text("fresh", encoding="utf-8")

        return subprocess.CompletedProcess(
            args=[],
            returncode=0,
        )

    monkeypatch.setattr(runner.subprocess, "run", fake_run)

    runner.refresh_profile()

    assert profile.read_text(encoding="utf-8") == "fresh"


def test_missing_generated_profile(tmp_path, monkeypatch) -> None:
    """Reject successful processes that produce no report."""

    profile = tmp_path / "profile.json"

    monkeypatch.setattr(runner, "PROFILE_FILE", profile)

    monkeypatch.setattr(
        runner.subprocess,
        "run",
        lambda *args, **kwargs: subprocess.CompletedProcess([], 0),
    )

    with pytest.raises(DataQualityError, match="without producing"):
        runner.refresh_profile()


def test_failed_profiling_blocks_processing(
    tmp_path,
    monkeypatch,
) -> None:
    """Block processing when profiling exits unsuccessfully."""

    profile = tmp_path / "profile.json"

    profile.write_text("stale", encoding="utf-8")

    monkeypatch.setattr(runner, "PROFILE_FILE", profile)

    def fake_run(*args, **kwargs):
        raise subprocess.CalledProcessError(
            returncode=1,
            cmd=["profile_m5.py"],
        )

    monkeypatch.setattr(runner.subprocess, "run", fake_run)

    with pytest.raises(DataQualityError) as captured:
        runner.refresh_profile()

    assert isinstance(
        captured.value.__cause__,
        subprocess.CalledProcessError,
    )

    assert not profile.exists()


def test_profiling_timeout(tmp_path, monkeypatch) -> None:
    """Block processing when profiling exceeds its time budget."""

    monkeypatch.setattr(
        runner,
        "PROFILE_FILE",
        tmp_path / "profile.json",
    )

    def fake_run(*args, **kwargs):
        raise subprocess.TimeoutExpired(
            cmd=["profile_m5.py"],
            timeout=1800,
        )

    monkeypatch.setattr(runner.subprocess, "run", fake_run)

    with pytest.raises(DataQualityError) as captured:
        runner.refresh_profile()

    assert isinstance(
        captured.value.__cause__,
        subprocess.TimeoutExpired,
    )
