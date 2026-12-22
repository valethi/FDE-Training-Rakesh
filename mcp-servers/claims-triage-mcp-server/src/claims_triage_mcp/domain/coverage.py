"""Coverage Checker (FR-007 – FR-010, BR-001, BR-002)."""

from __future__ import annotations

from claims_triage_mcp.adapters.ports import ClaimRecord, PolicyRecord
from claims_triage_mcp.models import CoverageCheck, CoverageResult, Source


def _date_check(claim: ClaimRecord, policy: PolicyRecord) -> CoverageCheck:
    fields = ["effective_from", "effective_to"]
    if not claim.loss_date:
        return CoverageCheck(check="loss_date_in_period", passed=None,
                             reason="The claim has no loss date, so the cover period cannot be checked.",
                             policy_fields_used=fields)
    if claim.loss_date < policy.effective_from:
        return CoverageCheck(check="loss_date_in_period", passed=False,
                             reason=f"Loss date {claim.loss_date} is before the policy start date {policy.effective_from}.",
                             policy_fields_used=fields)
    if claim.loss_date > policy.effective_to:
        return CoverageCheck(check="loss_date_in_period", passed=False,
                             reason=f"Loss date {claim.loss_date} is after the policy end date {policy.effective_to}.",
                             policy_fields_used=fields)
    return CoverageCheck(check="loss_date_in_period", passed=True,
                         reason=f"Loss date {claim.loss_date} is within {policy.effective_from} to {policy.effective_to}.",
                         policy_fields_used=fields)


def _peril_check(claim: ClaimRecord, policy: PolicyRecord) -> CoverageCheck:
    fields = ["coverages", "exclusions"]
    peril = claim.loss_type
    if not peril:
        return CoverageCheck(check="peril_covered", passed=None,
                             reason="The claim has no loss type, so the peril cannot be checked.",
                             policy_fields_used=fields)
    if peril in policy.exclusions:
        return CoverageCheck(check="peril_covered", passed=False,
                             reason=f"Peril {peril} is excluded under the policy.", policy_fields_used=fields)
    if peril not in {c.peril for c in policy.coverages}:
        return CoverageCheck(check="peril_covered", passed=False,
                             reason=f"Peril {peril} is not a covered peril under the policy.", policy_fields_used=fields)
    return CoverageCheck(check="peril_covered", passed=True,
                         reason=f"Peril {peril} is a covered peril.", policy_fields_used=fields)


def check_coverage(claim: ClaimRecord, policy: PolicyRecord) -> CoverageResult:
    checks = [_date_check(claim, policy), _peril_check(claim, policy)]
    if any(c.passed is False for c in checks):
        verdict = "not_covered"
    elif all(c.passed is True for c in checks):
        verdict = "covered"  # BR-001: only when both checks pass
    else:
        verdict = "needs_review"  # BR-002: undecidable is never covered
    return CoverageResult(
        claim_id=claim.claim_id, policy_number=policy.policy_number, verdict=verdict, checks=checks,
        sources=[Source(tool="get_claim", record_id=claim.claim_id),
                 Source(tool="get_policy", record_id=policy.policy_number)],
    )
