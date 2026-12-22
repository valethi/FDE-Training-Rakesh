/**
 * Approval-gated writes (FR-012 – FR-016, BR-001, BR-006).
 *
 * The model can only *propose* a booking or referral. A proposal does nothing until a human with
 * the care.approve scope approves it through the approval API (which is not an MCP tool, so the
 * model cannot approve its own proposals). On approval the executor performs the write with the
 * proposing user's own delegated credential and the proposal's idempotency key, so a retry after
 * a lost response can never create a second booking or referral.
 *
 * Storage is in-memory here; a production deployment puts this behind a database with a unique
 * index on (proposed_by, idempotency_key) and a status-transition check (compare-and-set).
 */
import { createHash, randomUUID } from "node:crypto";
import type { AuditLog } from "../shared/audit.js";
import { describeSourceFailure, SourceSystemError, ToolError } from "../shared/errors.js";
import { attemptsOf, callSourceSystem, DEFAULT_RETRY_POLICY } from "../shared/resilience.js";
import type { Deps } from "./patients.js";
import type { EhrId, ReferralService, SchedulingId, Slot } from "./types.js";

export const PROPOSAL_STATUSES = ["pending", "approved", "rejected", "executed", "failed"] as const;
export type ProposalStatus = (typeof PROPOSAL_STATUSES)[number];

interface ProposalBase {
  proposal_id: string;
  status: ProposalStatus;
  patient_id: string;
  source_ehr: EhrId;
  rationale: string;
  proposed_by: string;
  proposed_at: string;
  idempotency_key: string;
  approver?: string;
  decided_at?: string;
  decision_reason?: string;
  executed_at?: string;
  failure_reason?: string;
}

export interface BookingProposal extends ProposalBase {
  kind: "booking";
  slot: Slot;
  confirmation_id?: string;
}

export interface ReferralProposal extends ProposalBase {
  kind: "referral";
  service: ReferralService;
  urgency: "routine" | "urgent";
  referral_id?: string;
}

export type Proposal = BookingProposal | ReferralProposal;

type NewProposal = Omit<BookingProposal, keyof ProposalBase> | Omit<ReferralProposal, keyof ProposalBase>;

function fingerprint(p: NewProposal & { patient_id: string }): string {
  const material = p.kind === "booking" ? [p.kind, p.patient_id, p.slot.slot_id] : [p.kind, p.patient_id, p.service, p.urgency];
  return createHash("sha256").update(material.join("|")).digest("hex");
}

export class ProposalStore {
  readonly #byId = new Map<string, Proposal>();
  readonly #byKey = new Map<string, { id: string; fingerprint: string }>();

  /** Creates a pending proposal, or returns the existing one for a repeated idempotency key. */
  create(input: NewProposal & { patient_id: string; source_ehr: EhrId; rationale: string; proposed_by: string; idempotency_key: string }): { proposal: Proposal; replayed: boolean } {
    const keyIndex = `${input.proposed_by}|${input.idempotency_key}`;
    const fp = fingerprint(input);
    const existing = this.#byKey.get(keyIndex);
    if (existing) {
      if (existing.fingerprint !== fp) {
        throw new ToolError("conflict", "This idempotency_key was already used for a different proposal. Generate a new UUID for a new proposal; reuse a key only to retry the exact same request.");
      }
      return { proposal: structuredClone(this.#byId.get(existing.id)!), replayed: true };
    }
    if (input.kind === "booking") {
      const clash = [...this.#byId.values()].find(p => p.kind === "booking" && p.slot.slot_id === input.slot.slot_id && (p.status === "pending" || p.status === "approved"));
      if (clash) throw new ToolError("conflict", `Slot ${input.slot.slot_id} is already held by proposal ${clash.proposal_id}. Pick another slot from scheduling_find_slots.`);
    }
    const proposal = { ...input, proposal_id: `PR-${randomUUID().slice(0, 8).toUpperCase()}`, status: "pending", proposed_at: new Date().toISOString() } as Proposal;
    this.#byId.set(proposal.proposal_id, proposal);
    this.#byKey.set(keyIndex, { id: proposal.proposal_id, fingerprint: fp });
    return { proposal: structuredClone(proposal), replayed: false };
  }

  get(id: string): Proposal | undefined {
    const p = this.#byId.get(id);
    return p ? structuredClone(p) : undefined;
  }

  list(filter: { proposed_by?: string; patient_id?: string; status?: ProposalStatus }): Proposal[] {
    return [...this.#byId.values()]
      .filter(p => (!filter.proposed_by || p.proposed_by === filter.proposed_by) && (!filter.patient_id || p.patient_id === filter.patient_id) && (!filter.status || p.status === filter.status))
      .sort((a, b) => b.proposed_at.localeCompare(a.proposed_at))
      .map(p => structuredClone(p));
  }

  /** Atomic status transition; returns false if the proposal was not in `from` (e.g. a concurrent decision). */
  transition(id: string, from: ProposalStatus, patch: Partial<Proposal> & { status: ProposalStatus }): boolean {
    const p = this.#byId.get(id);
    if (!p || p.status !== from) return false;
    Object.assign(p, patch);
    return true;
  }
}

export interface DecisionInput {
  proposalId: string;
  approver: string;
  decision: "approve" | "reject";
  reason?: string;
}

/** Applies a human decision, and on approval executes the write. Called only from the approval API. */
export async function decideProposal(deps: Deps, store: ProposalStore, audit: AuditLog, allowSelfApproval: boolean, input: DecisionInput): Promise<Proposal> {
  const proposal = store.get(input.proposalId);
  if (!proposal) throw new ToolError("not_found", `No proposal ${input.proposalId}.`);
  const auditBase = { server: "care-actions", user: input.approver, approver: input.approver, patient_id: proposal.patient_id, inputs: { proposal_id: proposal.proposal_id, decision: input.decision, reason: input.reason } };

  if (proposal.status !== "pending") throw new ToolError("conflict", `Proposal ${proposal.proposal_id} is already ${proposal.status}; only pending proposals can be decided.`);
  if (!allowSelfApproval && proposal.proposed_by === input.approver) {
    audit.append({ ...auditBase, action: `approval.${input.decision}`, status: "denied", result_summary: "self-approval refused" });
    throw new ToolError("access_denied", "You proposed this action, so you cannot approve or reject it. Another approver must decide.");
  }

  const decidedAt = new Date().toISOString();
  if (input.decision === "reject") {
    const reason = (input.reason ?? "").trim();
    if (reason.length < 3) throw new ToolError("invalid_input", "A reason is required to reject a proposal.");
    if (!store.transition(proposal.proposal_id, "pending", { status: "rejected", approver: input.approver, decided_at: decidedAt, decision_reason: reason })) {
      throw new ToolError("conflict", "The proposal was decided by someone else a moment ago. Reload it.");
    }
    audit.append({ ...auditBase, action: "approval.reject", status: "rejected", result_summary: `rejected ${proposal.proposal_id}` });
    return store.get(proposal.proposal_id)!;
  }

  if (!store.transition(proposal.proposal_id, "pending", { status: "approved", approver: input.approver, decided_at: decidedAt, decision_reason: input.reason?.trim() || undefined })) {
    throw new ToolError("conflict", "The proposal was decided by someone else a moment ago. Reload it.");
  }
  audit.append({ ...auditBase, action: "approval.approve", status: "approved", result_summary: `approved ${proposal.proposal_id}` });
  return executeApproved(deps, store, audit, proposal.proposal_id, input.approver);
}

async function executeApproved(deps: Deps, store: ProposalStore, audit: AuditLog, proposalId: string, approver: string): Promise<Proposal> {
  const proposal = store.get(proposalId)!;
  const policy = deps.retryPolicy ?? DEFAULT_RETRY_POLICY;
  const action = proposal.kind === "booking" ? "execute.book" : "execute.refer";
  const auditBase = { server: "care-actions", user: proposal.proposed_by, approver, action, patient_id: proposal.patient_id, inputs: { proposal_id: proposal.proposal_id, idempotency_key: proposal.idempotency_key } };
  try {
    if (proposal.kind === "booking") {
      const system = deps.systems.scheduling.find(s => s.id === proposal.slot.source_system);
      if (!system) throw new SourceSystemError(proposal.slot.source_system, 404);
      // The write runs as the proposing coordinator (FR-021), never as a service account.
      const credential = await deps.vault.getCredential(proposal.proposed_by, system.id);
      const { value } = await callSourceSystem(system.id, s => system.book({ slot_id: proposal.slot.slot_id, patient_id: proposal.patient_id, idempotency_key: proposal.idempotency_key, note: proposal.rationale }, credential, s), { policy });
      store.transition(proposalId, "approved", { status: "executed", executed_at: new Date().toISOString(), confirmation_id: value.confirmation_id });
      audit.append({ ...auditBase, status: "executed", result_summary: `booked ${proposal.slot.slot_id} confirmation ${value.confirmation_id}` });
    } else {
      const credential = await deps.vault.getCredential(proposal.proposed_by, "REFERRALS");
      const { value } = await callSourceSystem("REFERRALS", s => deps.systems.referrals.createReferral({ patient_id: proposal.patient_id, service: proposal.service, urgency: proposal.urgency, note: proposal.rationale, idempotency_key: proposal.idempotency_key }, credential, s), { policy });
      store.transition(proposalId, "approved", { status: "executed", executed_at: new Date().toISOString(), referral_id: value.referral_id });
      audit.append({ ...auditBase, status: "executed", result_summary: `referral ${value.referral_id} to ${proposal.service}` });
    }
  } catch (error) {
    const reason = error instanceof SourceSystemError ? describeSourceFailure(error, attemptsOf(error)) : "Unexpected failure while executing.";
    store.transition(proposalId, "approved", { status: "failed", failure_reason: reason });
    audit.append({ ...auditBase, status: "failed", result_summary: reason });
  }
  return store.get(proposalId)!;
}

export type { SchedulingId };
