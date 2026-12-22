"""Contract tests: the deployed API against its OpenAPI document. Operations that would spend
money or change data are fuzzed with negative (invalid) requests only."""

from __future__ import annotations

from pathlib import Path

import pytest
import schemathesis
from schemathesis import GenerationMode

from common_testkit import repo_root

USE_CASE = "{{use_case}}"
SPEC = repo_root(Path(__file__)) / "docs/use-cases" / USE_CASE / "api" / f"{USE_CASE}-openapi.yaml"

read_only = schemathesis.openapi.from_path(SPEC).include(method="GET")
read_only.config.generation.update(max_examples=25)

writes = schemathesis.openapi.from_path(SPEC).include(method=["POST", "PUT", "PATCH", "DELETE"])
writes.config.generation.update(modes=[GenerationMode.NEGATIVE], max_examples=25)


@pytest.mark.covers({{operation_ids}})
@read_only.parametrize()
def test_read_operations_conform(case, target):
    case.call_and_validate(base_url=target)


@pytest.mark.covers({{operation_ids}})
@writes.parametrize()
def test_invalid_writes_are_rejected_per_contract(case, target, api_key):
    case.call_and_validate(base_url=target, headers={"X-API-Key": api_key})
