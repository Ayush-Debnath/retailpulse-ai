"""Execute local and CI quality checks for RetailPulse AI."""

import subprocess
import sys
import tomllib
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter

PROJECT_ROOT = Path(__file__).resolve().parents[1]

PYPROJECT_FILE = PROJECT_ROOT / "pyproject.toml"

PYTHON = sys.executable


class QualityCheckError(Exception):
    """Raised when a repository quality requirement fails."""


@dataclass(frozen=True, slots=True)
class CoverageMetrics:
    """Represent statement and branch coverage statistics."""

    statements_total: int
    statements_covered: int
    branches_total: int
    branches_covered: int

    @property
    def statement_coverage(self) -> float:
        """Return statement coverage as a percentage."""

        if self.statements_total == 0:
            raise QualityCheckError(
                "Coverage report contains no executable statements."
            )

        return self.statements_covered / self.statements_total * 100

    @property
    def branch_coverage(self) -> float:
        """Return branch coverage as a percentage."""

        if self.branches_total == 0:
            raise QualityCheckError("Coverage report contains no branch measurements.")

        return self.branches_covered / self.branches_total * 100


def load_project_configuration() -> dict:
    """Read project configuration from pyproject.toml."""

    with PYPROJECT_FILE.open("rb") as file:
        return tomllib.load(file)


def run_check(name: str, command: list[str]) -> None:
    """Execute a quality check and stop on failure."""

    print(f"\n[RUN] {name}", flush=True)

    started = perf_counter()

    result = subprocess.run(
        command,
        cwd=PROJECT_ROOT,
        check=False,
    )

    duration = perf_counter() - started

    if result.returncode != 0:
        raise QualityCheckError(
            f"{name} failed with exit code "
            f"{result.returncode} after {duration:.2f} seconds."
        )

    print(
        f"[PASS] {name} completed in {duration:.2f} seconds.",
        flush=True,
    )


def read_coverage_metrics(report_path: Path) -> CoverageMetrics:
    """Extract coverage counts from a generated XML report."""

    if not report_path.is_file():
        raise QualityCheckError(f"Coverage report was not generated: {report_path}")

    root = ET.parse(report_path).getroot()

    if root.tag != "coverage":
        raise QualityCheckError("Unexpected coverage XML structure.")

    try:
        metrics = CoverageMetrics(
            statements_total=int(root.attrib["lines-valid"]),
            statements_covered=int(root.attrib["lines-covered"]),
            branches_total=int(root.attrib["branches-valid"]),
            branches_covered=int(root.attrib["branches-covered"]),
        )

    except (KeyError, ValueError) as error:
        raise QualityCheckError(
            "Coverage report contains invalid measurements."
        ) from error

    if not 0 <= metrics.statements_covered <= metrics.statements_total:
        raise QualityCheckError("Invalid statement coverage counts.")

    if not 0 <= metrics.branches_covered <= metrics.branches_total:
        raise QualityCheckError("Invalid branch coverage counts.")

    return metrics


def enforce_coverage(
    metrics: CoverageMetrics,
    minimum_statement: float,
    minimum_branch: float,
) -> None:
    """Enforce independent statement and branch coverage policies."""

    if not 0 <= minimum_statement <= 100:
        raise QualityCheckError(
            "Statement coverage threshold must be between 0 and 100."
        )

    if not 0 <= minimum_branch <= 100:
        raise QualityCheckError("Branch coverage threshold must be between 0 and 100.")

    statement_coverage = metrics.statement_coverage
    branch_coverage = metrics.branch_coverage

    print("\n[INDEPENDENT COVERAGE CHECKS]")

    print(
        f"Statement coverage: {statement_coverage:.2f}% "
        f"(minimum {minimum_statement:.2f}%)"
    )

    print(f"Branch coverage:    {branch_coverage:.2f}% (minimum {minimum_branch:.2f}%)")

    failures = []

    if statement_coverage < minimum_statement:
        failures.append("Statement coverage below required minimum.")

    if branch_coverage < minimum_branch:
        failures.append("Branch coverage below required minimum.")

    if failures:
        raise QualityCheckError(" ".join(failures))

    print("[PASS] Independent coverage requirements satisfied.")


def run_quality_pipeline() -> None:
    """Execute the complete repository quality workflow."""

    configuration = load_project_configuration()

    tools = configuration["tool"]

    quality = tools["retailpulse"]["quality"]

    coverage_report = (PROJECT_ROOT / tools["coverage"]["xml"]["output"]).resolve()

    coverage_directory = (PROJECT_ROOT / "artifacts" / "coverage").resolve()

    if not coverage_report.is_relative_to(coverage_directory):
        raise QualityCheckError(
            "Coverage XML must be stored inside artifacts/coverage."
        )

    minimum_statement = float(quality["minimum_statement_coverage"])

    minimum_branch = float(quality["minimum_branch_coverage"])

    run_check(
        "Dependency lock verification",
        ["uv", "lock", "--check"],
    )

    run_check(
        "Ruff linting",
        [PYTHON, "-m", "ruff", "check", "."],
    )

    run_check(
        "Ruff formatting verification",
        [PYTHON, "-m", "ruff", "format", "--check", "."],
    )

    coverage_report.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    coverage_report.unlink(missing_ok=True)

    run_check(
        "Automated tests and combined coverage",
        [
            PYTHON,
            "-m",
            "pytest",
            "--cov",
            "--cov-report=term-missing",
            "--cov-report=html",
            "--cov-report=xml",
        ],
    )

    metrics = read_coverage_metrics(coverage_report)

    enforce_coverage(
        metrics,
        minimum_statement,
        minimum_branch,
    )

    run_check(
        "Unstaged Git whitespace verification",
        ["git", "diff", "--check"],
    )

    run_check(
        "Staged Git whitespace verification",
        ["git", "diff", "--cached", "--check"],
    )


def main() -> int:
    """Run quality verification and return an operating system exit code."""

    started = perf_counter()

    print("=" * 65)
    print("RETAILPULSE AI - QUALITY VERIFICATION")
    print("=" * 65)
    print(f"Project root: {PROJECT_ROOT}")
    print(f"Python: {sys.version.split()[0]}")

    try:
        run_quality_pipeline()

    except (
        QualityCheckError,
        OSError,
        KeyError,
        ValueError,
        TypeError,
        ET.ParseError,
    ) as error:
        duration = perf_counter() - started

        print("\n" + "=" * 65)
        print("QUALITY VERIFICATION FAILED")
        print("=" * 65)
        print(f"Reason: {error}")
        print(f"Duration: {duration:.2f} seconds")

        return 1

    duration = perf_counter() - started

    print("\n" + "=" * 65)
    print("ALL QUALITY CHECKS PASSED")
    print("=" * 65)
    print(f"Duration: {duration:.2f} seconds")
    print("Exit code: 0")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
