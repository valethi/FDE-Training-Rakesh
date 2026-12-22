"""Load tests: run Locust headless against BASE_URL and compare the results with thresholds.yaml.

Sizing comes from the environment so CI can run a short smoke profile on every deploy to
pre-prod and the full profile before release: ``NFT_USERS`` (default 10), ``NFT_SPAWN_RATE``
(default 5/s) and ``NFT_DURATION`` (default 30s). Results are kept in ``build/nft/`` as CSV and
HTML for the CI artefacts.
"""

from __future__ import annotations

import csv
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from common_testkit import base_url, check_thresholds, load_thresholds, require_env

SUITE = Path(__file__).resolve().parents[1]
THRESHOLDS = load_thresholds(SUITE / "thresholds.yaml")


def run_locust(scenario: str) -> dict[str, dict[str, str]]:
    """Run one tagged scenario; returns the Locust stats rows keyed by request name."""
    locust = shutil.which("locust")
    assert locust, "locust is not installed in this environment"
    out = SUITE / "build" / "nft"
    out.mkdir(parents=True, exist_ok=True)
    prefix = out / scenario
    command = [
        locust, "-f", str(SUITE / "tests" / "locustfile.py"), "--headless", "--only-summary",
        "--host", base_url(), "--tags", scenario,
        "-u", os.environ.get("NFT_USERS", "10"), "-r", os.environ.get("NFT_SPAWN_RATE", "5"),
        "-t", os.environ.get("NFT_DURATION", "30s"),
        "--csv", str(prefix), "--html", f"{prefix}.html", "--exit-code-on-error", "0",
    ]  # fmt: skip
    subprocess.run(command, check=True, timeout=3600)  # noqa: S603 - fixed command line
    with open(f"{prefix}_stats.csv", newline="", encoding="utf-8") as f:
        return {row["Name"]: row for row in csv.DictReader(f)}


def measurements(name: str, row: dict[str, str]) -> dict[str, float]:
    requests = int(row["Request Count"])
    assert requests > 0, f"no {name} requests were made"
    return {f"{name}_p95_ms": float(row["95%"]), f"{name}_error_rate": int(row["Failure Count"]) / requests}


def _assert_within(scenario: str, stats: dict[str, dict[str, str]]) -> None:
    measured = measurements(scenario, stats[scenario])
    relevant = [t for t in THRESHOLDS if t.metric.startswith(f"{scenario}_")]
    violations = check_thresholds(relevant, measured)
    assert not violations, "; ".join(str(v) for v in violations)


@pytest.mark.needs_task("T-034")
@pytest.mark.covers("NFR-12", "getHealth")
def test_health_stays_fast_and_available_under_load():
    _assert_within("health", run_locust("health"))


@pytest.mark.live
@pytest.mark.needs_task("T-035", "T-053")
@pytest.mark.covers("NFR-03", "NFR-12", "extractInvoice", "T-053")
def test_extract_latency_and_availability_under_load():
    """Plan T-053: load and availability test of the pilot API. Spends tokens: pre-prod only."""
    os.environ["NFT_API_KEY"] = require_env("NFT_API_KEY")
    _assert_within("extract", run_locust("extract"))


@pytest.mark.covers("NFR-03", "NFR-12")
def test_every_threshold_is_traced_to_an_nfr():
    assert THRESHOLDS
    assert all(t.source.startswith("NFR-") for t in THRESHOLDS)
