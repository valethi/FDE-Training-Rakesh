/**
 * Error types. Every message here can reach the model as a tool result, so each one says
 * what went wrong and what to do next (FR-029), and none carries internal details or secrets.
 */

export type ToolErrorCode =
  | "access_denied"
  | "not_found"
  | "invalid_input"
  | "conflict"
  | "rate_limited"
  | "source_unavailable"
  | "forbidden_scope";

export class ToolError extends Error {
  constructor(
    readonly code: ToolErrorCode,
    message: string
  ) {
    super(message);
    this.name = "ToolError";
  }
}

/** A failure reported by (or while calling) an upstream EHR, scheduling or referral system. */
export class SourceSystemError extends Error {
  constructor(
    readonly system: string,
    /** HTTP-like status, or "timeout" when no answer arrived in time. */
    readonly status: number | "timeout",
    message?: string
  ) {
    super(message ?? `${system} failed with ${status}`);
    this.name = "SourceSystemError";
  }

  /** Timeouts, 429 and 5xx are transient and worth retrying (FR-028). */
  get retryable(): boolean {
    return this.status === "timeout" || this.status === 429 || (typeof this.status === "number" && this.status >= 500);
  }
}

/** Plain-language description of an upstream failure, naming the system and the next step. */
export function describeSourceFailure(error: SourceSystemError, attempts: number): string {
  if (error.status === 403) {
    return `${error.system} denied access for your account. You can only work with patients and actions your own role allows; ask an administrator if you believe you should have access.`;
  }
  if (error.status === 404) {
    return `${error.system} has no matching record. Check the identifier and try again.`;
  }
  if (error.status === 401) {
    return `${error.system} did not accept your delegated credentials. Sign in again; if this persists, contact the security team (your token may have been revoked or rotated).`;
  }
  const what = error.status === "timeout" ? "did not respond within 10 seconds" : error.status === 429 ? "is rate-limiting requests" : `returned an error (${error.status})`;
  return `${error.system} ${what} after ${attempts} attempt(s). Do not invent data for this system: tell the coordinator it is unavailable and suggest trying again in a few minutes or using its native application.`;
}
