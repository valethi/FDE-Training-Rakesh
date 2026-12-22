/**
 * Shared plumbing every tool, resource and prompt goes through:
 * per-user rate limit -> handler -> audit record -> MCP result, with errors turned into
 * actionable `isError: true` results (FR-029) and never into raw stack traces.
 */
import { randomUUID } from "node:crypto";
import type { CallToolResult } from "@modelcontextprotocol/server";
import type { AuditLog, AuditStatus } from "./audit.js";
import type { Principal } from "./auth.js";
import { describeSourceFailure, SourceSystemError, ToolError } from "./errors.js";
import { attemptsOf } from "./resilience.js";

export const CHARACTER_LIMIT = 25_000;

export enum ResponseFormat {
  MARKDOWN = "markdown",
  JSON = "json"
}

/** Fixed-window limiter per user. Stops runaway loops from exhausting source-system quotas (R-002). */
export class RateLimiter {
  readonly #windows = new Map<string, { start: number; count: number }>();
  constructor(readonly perMinute: number) {}
  take(userId: string): boolean {
    const now = Date.now();
    const window = this.#windows.get(userId);
    if (!window || now - window.start >= 60_000) {
      this.#windows.set(userId, { start: now, count: 1 });
      return true;
    }
    window.count++;
    return window.count <= this.perMinute;
  }
}

export interface RequestScope {
  server: string;
  principal: Principal;
  audit: AuditLog;
  rateLimiter: RateLimiter;
}

export interface ToolOutcome {
  text: string;
  structured?: Record<string, unknown>;
  /** One line for the audit log. Must not contain PHI beyond identifiers. */
  summary: string;
  status?: AuditStatus;
  approver?: string;
}

export interface ActionMeta {
  action: string;
  inputs: Record<string, unknown>;
  patientId?: string;
}

function log(event: Record<string, unknown>): void {
  // stderr, structured, identifiers only. Never tool outputs, never tokens.
  console.error(JSON.stringify({ ts: new Date().toISOString(), ...event }));
}

/** Maps any thrown error to a message safe and useful for the model, plus an audit status. */
export function toFailure(error: unknown): { message: string; status: AuditStatus; code: string } {
  if (error instanceof ToolError) {
    return { message: error.message, status: error.code === "access_denied" || error.code === "forbidden_scope" ? "denied" : "error", code: error.code };
  }
  if (error instanceof SourceSystemError) {
    return { message: describeSourceFailure(error, attemptsOf(error)), status: error.status === 403 ? "denied" : "error", code: `source_${error.status}` };
  }
  return { message: "An internal error occurred. It has been logged. Try again; if it repeats, report it to the integration team.", status: "error", code: "internal" };
}

export async function runTool(scope: RequestScope, meta: ActionMeta, handler: () => Promise<ToolOutcome>): Promise<CallToolResult> {
  const requestId = randomUUID();
  const base = { server: scope.server, request_id: requestId, user: scope.principal.userId, client_id: scope.principal.clientId, action: meta.action, patient_id: meta.patientId, inputs: meta.inputs };

  if (!scope.rateLimiter.take(scope.principal.userId)) {
    scope.audit.append({ ...base, status: "denied", result_summary: "rate limit exceeded" });
    return {
      isError: true,
      content: [{ type: "text", text: `Rate limit reached (${scope.rateLimiter.perMinute} calls per minute). Stop calling tools, tell the coordinator, and wait a minute before trying again.` }]
    };
  }

  try {
    const outcome = await handler();
    scope.audit.append({ ...base, approver: outcome.approver, status: outcome.status ?? "success", result_summary: outcome.summary });
    const result: CallToolResult = { content: [{ type: "text", text: outcome.text }] };
    if (outcome.structured) result.structuredContent = outcome.structured;
    return result;
  } catch (error) {
    const failure = toFailure(error);
    scope.audit.append({ ...base, status: failure.status, result_summary: `${failure.code}: ${failure.message}` });
    if (failure.code === "internal") log({ level: "error", request_id: requestId, action: meta.action, error: error instanceof Error ? error.name : "unknown" });
    return { isError: true, content: [{ type: "text", text: `Error: ${failure.message}` }] };
  }
}

/**
 * Same guarantees for resource reads and prompt fetches, which have no isError channel:
 * failures are audited, then rethrown for the SDK to send as a protocol error.
 */
export async function runAudited<T>(scope: RequestScope, meta: ActionMeta, handler: () => Promise<{ value: T; summary: string }>): Promise<T> {
  const base = { server: scope.server, user: scope.principal.userId, client_id: scope.principal.clientId, action: meta.action, patient_id: meta.patientId, inputs: meta.inputs };
  if (!scope.rateLimiter.take(scope.principal.userId)) {
    scope.audit.append({ ...base, status: "denied", result_summary: "rate limit exceeded" });
    throw new ToolError("rate_limited", "Rate limit reached. Wait a minute before trying again.");
  }
  try {
    const { value, summary } = await handler();
    scope.audit.append({ ...base, status: "success", result_summary: summary });
    return value;
  } catch (error) {
    const failure = toFailure(error);
    scope.audit.append({ ...base, status: failure.status, result_summary: `${failure.code}: ${failure.message}` });
    throw new Error(failure.message);
  }
}

/** Trims a list until its rendering fits under CHARACTER_LIMIT (fewer items, never cut text). */
export function fitToLimit<T>(items: T[], render: (subset: T[]) => string): { items: T[]; text: string } {
  let subset = items;
  let text = render(subset);
  while (subset.length > 1 && text.length > CHARACTER_LIMIT) {
    subset = subset.slice(0, Math.ceil(subset.length / 2));
    text = render(subset);
  }
  return { items: subset, text };
}
