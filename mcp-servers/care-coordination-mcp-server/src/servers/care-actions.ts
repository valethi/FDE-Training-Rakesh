/**
 * Care Actions MCP server: the custom write tools `book` and `refer` (FR-012 – FR-017), exposed
 * as *proposal* tools. Calling them never touches a scheduling or referral system; it creates
 * a pending proposal that a human approver decides on outside MCP (see app.ts, /approvals).
 *
 *   Tool  care_propose_booking    propose booking one slot for one patient
 *   Tool  care_propose_referral   propose one referral for one patient
 *   Tool  care_get_proposal       status of one proposal (pending / approved / rejected / executed / failed)
 *   Tool  care_list_proposals     your proposals, filterable by patient and status
 */
import { McpServer } from "@modelcontextprotocol/server";
import * as z from "zod/v4";
import { hasScope, SCOPES } from "../shared/auth.js";
import { SourceSystemError, ToolError } from "../shared/errors.js";
import { callSourceSystem, DEFAULT_RETRY_POLICY } from "../shared/resilience.js";
import { sanitizeText } from "../shared/sanitize.js";
import { fitToLimit, ResponseFormat, runTool, type RequestScope } from "../shared/tooling.js";
import { resolvePatient, type Deps } from "../systems/patients.js";
import { PROPOSAL_STATUSES, type Proposal, type ProposalStore } from "../systems/proposals.js";
import { PATIENT_ID_PATTERN, REFERRAL_SERVICES, SCHEDULING_IDS } from "../systems/types.js";

const SERVER_NAME = "care-actions-mcp-server";

const PatientId = z.string().regex(PATIENT_ID_PATTERN, "Patient IDs look like P-1001").describe("Enterprise patient ID, e.g. 'P-1001'.");
const IdempotencyKey = z
  .uuid()
  .describe("A fresh UUID you generate for this proposal. Reuse the same value only when retrying the exact same request; it guarantees the action happens at most once.");
const Rationale = z.string().min(10).max(500).describe("One or two sentences for the approver: which follow-up instruction this fulfils and why this option was chosen.");
const ProposalId = z.string().regex(/^PR-[0-9A-F]{8}$/, "Proposal IDs look like PR-1A2B3C4D").describe("Proposal ID returned by care_propose_booking or care_propose_referral, e.g. 'PR-1A2B3C4D'.");

const NEXT_STEP = "Nothing has been booked or sent yet. A human approver must approve it in the approval queue. Tell the coordinator it is awaiting approval, and check later with care_get_proposal.";

export function proposalToMarkdown(p: Proposal): string {
  const what =
    p.kind === "booking"
      ? `Book ${p.slot.specialty} with ${p.slot.provider}, ${p.slot.start.slice(0, 10)} ${p.slot.start.slice(11, 16)} at ${p.slot.location} (${p.slot.source_system}, slot ${p.slot.slot_id})`
      : `Refer to ${p.service} (${p.urgency})`;
  const lines = [`## Proposal ${p.proposal_id}: ${p.status.toUpperCase()}`, `- Patient: ${p.patient_id} (${p.source_ehr})`, `- Action: ${what}`, `- Proposed by ${p.proposed_by} at ${p.proposed_at}`, `- Rationale: ${p.rationale}`];
  if (p.approver) lines.push(`- Decided by ${p.approver} at ${p.decided_at}${p.decision_reason ? `: "${p.decision_reason}"` : ""}`);
  if (p.kind === "booking" && p.confirmation_id) lines.push(`- Booking confirmation: ${p.confirmation_id}`);
  if (p.kind === "referral" && p.referral_id) lines.push(`- Referral ID: ${p.referral_id}`);
  if (p.failure_reason) lines.push(`- Execution failed: ${p.failure_reason}`);
  const guidance: Record<Proposal["status"], string> = {
    pending: NEXT_STEP,
    approved: "Approved and executing now. Check again shortly.",
    rejected: "Rejected: it will not be executed. Share the approver's reason with the coordinator and propose an alternative only if they ask.",
    executed: "Done in the source system.",
    failed: "Approved but the source system failed. Tell the coordinator; a new proposal is needed (with a new idempotency_key) if they want to try again."
  };
  lines.push(`- Next: ${guidance[p.status]}`);
  return lines.join("\n");
}

function canSee(scope: RequestScope, p: Proposal): boolean {
  return p.proposed_by === scope.principal.userId || hasScope(scope.principal, SCOPES.careApprove);
}

function requirePropose(scope: RequestScope): void {
  if (!hasScope(scope.principal, SCOPES.carePropose)) {
    throw new ToolError("forbidden_scope", "Your sign-in does not include permission to propose bookings or referrals (scope care.propose). Ask an administrator.");
  }
}

export function createCareActionsServer(scope: RequestScope, deps: Deps, store: ProposalStore): McpServer {
  const server = new McpServer(
    { name: SERVER_NAME, version: "0.1.0" },
    { instructions: "Write actions for care coordination. Every booking or referral is only a proposal until a human approver approves it; never tell the user something is booked until care_get_proposal shows status executed." }
  );

  server.registerTool(
    "care_propose_booking",
    {
      title: "Propose appointment booking",
      description: `Propose booking one appointment slot for one patient. Creates a PENDING proposal for human approval; it does NOT book anything by itself.

Use after the coordinator has agreed on a slot from scheduling_find_slots: pass that slot's slot_id and source_system.
Do NOT use it to search for slots (use scheduling_find_slots) or for referrals (use care_propose_referral).
Checks before creating the proposal: you can access the patient, the slot exists and is still open, and no other open proposal holds the slot.
Returns proposal_id and status "pending". Calling again with the same idempotency_key returns the same proposal instead of a duplicate.`,
      inputSchema: z.strictObject({
        patient_id: PatientId,
        slot_id: z.string().regex(/^S[123]-\d{8}-\d{4}-[A-Z]{3}T?$/, "Use a slot_id exactly as returned by scheduling_find_slots").describe("slot_id exactly as returned by scheduling_find_slots, e.g. 'S1-20261223-0900-CAR'."),
        source_system: z.enum(SCHEDULING_IDS).describe("The slot's source_system from scheduling_find_slots."),
        rationale: Rationale,
        idempotency_key: IdempotencyKey
      }),
      annotations: { readOnlyHint: false, destructiveHint: false, idempotentHint: true, openWorldHint: true }
    },
    async ({ patient_id, slot_id, source_system, rationale, idempotency_key }, ctx) =>
      runTool(scope, { action: "care_propose_booking", inputs: { patient_id, slot_id, source_system, idempotency_key }, patientId: patient_id }, async () => {
        requirePropose(scope);
        const signal = ctx.mcpReq.signal;
        const patient = await resolvePatient(deps, scope.principal.userId, patient_id, signal);
        const system = deps.systems.scheduling.find(s => s.id === source_system)!;
        const credential = await deps.vault.getCredential(scope.principal.userId, system.id, signal);
        let slot;
        try {
          ({ value: slot } = await callSourceSystem(system.id, s => system.getSlot(slot_id, credential, s), { signal, policy: deps.retryPolicy ?? DEFAULT_RETRY_POLICY }));
        } catch (error) {
          if (error instanceof SourceSystemError && error.status === 404) slot = null;
          else throw error;
        }
        if (!slot) throw new ToolError("not_found", `Slot ${slot_id} is not open in ${source_system} (already taken or wrong system). Run scheduling_find_slots again and pick another slot.`);

        const { proposal, replayed } = store.create({ kind: "booking", slot, patient_id, source_ehr: patient.source_ehr, rationale: sanitizeText(rationale, 500), proposed_by: scope.principal.userId, idempotency_key });
        return {
          text: `${replayed ? "Same idempotency_key as an earlier request: returning the existing proposal.\n\n" : ""}${proposalToMarkdown(proposal)}`,
          structured: { proposal_id: proposal.proposal_id, status: proposal.status, replayed },
          summary: `${replayed ? "replayed" : "created"} ${proposal.proposal_id} (${proposal.status}) for ${slot_id}`,
          status: "pending_approval"
        };
      })
  );

  server.registerTool(
    "care_propose_referral",
    {
      title: "Propose referral",
      description: `Propose one referral for one patient to a service (a specialty, cardiac_rehab, pulmonary_rehab or home_health). Creates a PENDING proposal for human approval; it does NOT send the referral by itself.

Use when a discharge summary's follow-up instructions call for a referral and the coordinator agrees.
Do NOT use it for appointments that can be booked directly (use scheduling_find_slots then care_propose_booking).
Returns proposal_id and status "pending". Calling again with the same idempotency_key returns the same proposal instead of a duplicate.`,
      inputSchema: z.strictObject({
        patient_id: PatientId,
        service: z.enum(REFERRAL_SERVICES).describe(`Service to refer to. One of: ${REFERRAL_SERVICES.join(", ")}.`),
        urgency: z.enum(["routine", "urgent"]).default("routine").describe("'routine' (default) or 'urgent'. Use urgent only when the discharge instructions say so."),
        rationale: Rationale,
        idempotency_key: IdempotencyKey
      }),
      annotations: { readOnlyHint: false, destructiveHint: false, idempotentHint: true, openWorldHint: true }
    },
    async ({ patient_id, service, urgency, rationale, idempotency_key }, ctx) =>
      runTool(scope, { action: "care_propose_referral", inputs: { patient_id, service, urgency, idempotency_key }, patientId: patient_id }, async () => {
        requirePropose(scope);
        const patient = await resolvePatient(deps, scope.principal.userId, patient_id, ctx.mcpReq.signal);
        const { proposal, replayed } = store.create({ kind: "referral", service, urgency, patient_id, source_ehr: patient.source_ehr, rationale: sanitizeText(rationale, 500), proposed_by: scope.principal.userId, idempotency_key });
        return {
          text: `${replayed ? "Same idempotency_key as an earlier request: returning the existing proposal.\n\n" : ""}${proposalToMarkdown(proposal)}`,
          structured: { proposal_id: proposal.proposal_id, status: proposal.status, replayed },
          summary: `${replayed ? "replayed" : "created"} ${proposal.proposal_id} (${proposal.status}) referral ${service}`,
          status: "pending_approval"
        };
      })
  );

  server.registerTool(
    "care_get_proposal",
    {
      title: "Get proposal status",
      description: `Get one proposal's current status and details: pending (awaiting approval), approved (executing), rejected (with the approver's reason), executed (with confirmation or referral ID) or failed (with the reason).

Use this to tell the coordinator whether a booking or referral has actually happened. Read-only.
Use care_list_proposals instead to see several proposals at once.`,
      inputSchema: z.strictObject({
        proposal_id: ProposalId,
        response_format: z.enum(ResponseFormat).default(ResponseFormat.MARKDOWN).describe("'markdown' (default) or 'json'.")
      }),
      annotations: { readOnlyHint: true, destructiveHint: false, idempotentHint: true, openWorldHint: false }
    },
    async ({ proposal_id, response_format }) =>
      runTool(scope, { action: "care_get_proposal", inputs: { proposal_id } }, async () => {
        const proposal = store.get(proposal_id);
        if (!proposal || !canSee(scope, proposal)) throw new ToolError("not_found", `No proposal ${proposal_id} that you can see. Use care_list_proposals to find your proposals.`);
        return {
          text: response_format === ResponseFormat.JSON ? JSON.stringify(proposal, null, 2) : proposalToMarkdown(proposal),
          structured: response_format === ResponseFormat.JSON ? (proposal as unknown as Record<string, unknown>) : undefined,
          summary: `${proposal_id} is ${proposal.status}`
        };
      })
  );

  server.registerTool(
    "care_list_proposals",
    {
      title: "List proposals",
      description: `List your booking and referral proposals, newest first, optionally filtered by patient and status. Approvers see everyone's. Read-only.

Use it to review what is still awaiting approval, or what was done for a patient. Returns proposal_id, status, patient, action and decision for each.
Do NOT use it to approve or change proposals (approval happens outside the assistant); for one proposal's full details use care_get_proposal instead.`,
      inputSchema: z.strictObject({
        patient_id: PatientId.optional(),
        status: z.enum(PROPOSAL_STATUSES).optional().describe(`Only proposals in this status. One of: ${PROPOSAL_STATUSES.join(", ")}.`),
        limit: z.number().int().min(1).max(50).default(20).describe("Maximum proposals to return (1-50). Default 20."),
        offset: z.number().int().min(0).default(0).describe("Proposals to skip, for pagination."),
        response_format: z.enum(ResponseFormat).default(ResponseFormat.MARKDOWN).describe("'markdown' (default) or 'json'.")
      }),
      annotations: { readOnlyHint: true, destructiveHint: false, idempotentHint: true, openWorldHint: false }
    },
    async ({ patient_id, status, limit, offset, response_format }) =>
      runTool(scope, { action: "care_list_proposals", inputs: { patient_id, status, limit, offset }, patientId: patient_id }, async () => {
        const all = store.list({ patient_id, status, proposed_by: hasScope(scope.principal, SCOPES.careApprove) ? undefined : scope.principal.userId });
        const pageItems = all.slice(offset, offset + limit);
        const build = (items: Proposal[]) => {
          const nextOffset = offset + items.length;
          const hasMore = all.length > nextOffset;
          return { total: all.length, count: items.length, offset, proposals: items, has_more: hasMore, ...(hasMore ? { next_offset: nextOffset } : {}) };
        };
        const render = (items: Proposal[]) => {
          const page = build(items);
          if (response_format === ResponseFormat.JSON) return JSON.stringify(page, null, 2);
          const lines = [`# Proposals`, `Showing ${page.count} of ${page.total}.`, ""];
          if (items.length === 0) lines.push("No proposals match.");
          lines.push(...items.map(proposalToMarkdown));
          if (page.has_more) lines.push("", `More results: call again with offset=${page.next_offset}.`);
          return lines.join("\n\n");
        };
        const fitted = fitToLimit(pageItems, render);
        return {
          text: fitted.text,
          structured: response_format === ResponseFormat.JSON ? build(fitted.items) : undefined,
          summary: `returned ${fitted.items.length} of ${all.length} proposals`
        };
      })
  );

  return server;
}
