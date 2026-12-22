"""Contract tests: the deployed API against the OpenAPI document (plan T-038, test level "Contract").

``getHealth`` is fuzzed with valid and invalid requests. ``extractInvoice`` is fuzzed with
invalid requests only: they must be rejected (401/413/415/422) before any model call, so the
suite can run on every deployment without spending tokens.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import schemathesis
from schemathesis import GenerationMode

from common_testkit import repo_root

USE_CASE = "invoice-extraction-service"
SPEC = repo_root(Path(__file__)) / "docs/use-cases" / USE_CASE / "api" / f"{USE_CASE}-openapi.yaml"

health_schema = schemathesis.openapi.from_path(SPEC).include(operation_id="getHealth")
health_schema.config.generation.update(max_examples=25)

extract_schema = schemathesis.openapi.from_path(SPEC).include(operation_id="extractInvoice")
extract_schema.config.generation.update(modes=[GenerationMode.NEGATIVE], max_examples=25)


@pytest.mark.needs_task("T-034")
@pytest.mark.covers("getHealth", "T-038")
@health_schema.parametrize()
def test_health_conforms_to_the_contract(case, target):
    case.call_and_validate(base_url=target)


@pytest.mark.needs_task("T-035", "T-037")
@pytest.mark.covers("extractInvoice", "T-038", "FR-API-02", "FR-API-03")
@extract_schema.parametrize()
def test_invalid_extract_requests_are_rejected_per_contract(case, target, api_key):
    case.call_and_validate(base_url=target, headers={"X-API-Key": api_key})
