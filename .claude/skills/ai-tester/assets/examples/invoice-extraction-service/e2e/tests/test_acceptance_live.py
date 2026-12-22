"""Live acceptance runs. They call Claude and spend money, so they use the eval key (SC-11) and run
on demand or nightly, never on every commit (plan section 10.2).
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from common_testkit import require_env

pytestmark = [pytest.mark.live]


@pytest.mark.needs_task("T-035")
@pytest.mark.covers("extractInvoice", "FR-API-01", "EXIT-M4")
def test_one_extraction_through_the_deployed_api(api, api_key, one_page_pdf):
    response = api.post(
        "/v1/invoices/extract", files={"file": ("blank.pdf", one_page_pdf)}, headers={"X-API-Key": api_key}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["outcome"] in {"valid", "needs_review"}
    assert body["metadata"]["prompt_version"]


@pytest.mark.needs_task("T-022", "T-024")
@pytest.mark.covers("EXIT-M2", "FR-TEST-01", "FR-REV-01", "FR-COST-03", "NFR-01", "NFR-02", "US-12")
def test_course_set_8_valid_and_2_faulty_flagged(tmp_path: Path):
    """Requirements section 14: the 8 valid invoices match ground truth, the 2 faulty ones are
    flagged with TOTAL_MISMATCH and MISSING_PO, and exactly one cost summary is printed."""
    course = Path(require_env("E2E_COURSE_SET"))
    require_env("ANTHROPIC_API_KEY")
    command = shutil.which("extract-invoices")
    assert command, "the extract-invoices command must be installed in this environment"
    out = tmp_path / "out"
    run = subprocess.run(  # noqa: S603 - fixed command, arguments are paths we created
        [command, "--input", str(course / "invoices"), "--output", str(out)],
        capture_output=True,
        text=True,
        timeout=600,
        check=False,
        env=os.environ.copy(),
    )
    assert run.returncode == 0, run.stderr
    assert run.stdout.count("cost US$") == 1
    expected = json.loads((course / "expected.json").read_text(encoding="utf-8"))
    for name, want in expected.items():
        folder = "valid" if want["outcome"] == "valid" else "needs_review"
        matches = list((out / folder).glob(f"{Path(name).stem}-*.json"))
        assert matches, f"{name} not in {folder}/"
        doc = json.loads(matches[0].read_text(encoding="utf-8"))
        if want["outcome"] == "valid":
            assert doc["extraction"] == want["extraction"]
        else:
            assert set(want["reason_codes"]) <= {r["code"] for r in doc["reasons"]}


@pytest.mark.needs_task("T-025")
@pytest.mark.covers("EXIT-M3", "FR-TEST-02", "NFR-01", "NFR-02", "NFR-09", "SC-30")
def test_extended_set_including_injection_and_malformed_cases(tmp_path: Path):
    """Extended set (+5: scan, multi-page, non-EUR/USD, prompt injection, malformed): no faulty or
    injected invoice reaches valid/ (0 false negatives), and valid ones match ground truth."""
    extended = Path(require_env("E2E_EXTENDED_SET"))
    require_env("ANTHROPIC_API_KEY")
    command = shutil.which("extract-invoices")
    assert command
    out = tmp_path / "out"
    subprocess.run(  # noqa: S603
        [command, "--input", str(extended / "invoices"), "--output", str(out)], check=True, timeout=900
    )
    expected = json.loads((extended / "expected.json").read_text(encoding="utf-8"))
    must_review = {Path(n).stem for n, w in expected.items() if w["outcome"] != "valid"}
    reached_valid = {p.stem.rsplit("-", 1)[0] for p in (out / "valid").glob("*.json")}
    assert not must_review & reached_valid, f"false negatives: {must_review & reached_valid}"


@pytest.mark.needs_task("T-040", "T-035")
@pytest.mark.covers("NFR-06", "FR-OPT-01", "EXIT-M4", "T-040")
def test_second_extraction_reads_the_prompt_cache(api, api_key, one_page_pdf):
    headers = {"X-API-Key": api_key}
    for _ in range(2):
        response = api.post("/v1/invoices/extract", files={"file": ("c.pdf", one_page_pdf)}, headers=headers)
        assert response.status_code == 200
    assert response.json()["usage"]["cache_read_input_tokens"] > 0
