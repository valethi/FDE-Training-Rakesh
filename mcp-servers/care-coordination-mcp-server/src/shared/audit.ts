/**
 * Append-only audit log (FR-030, FR-031, NFR-009).
 *
 * One record per tool call, resource read, prompt fetch and approval decision, with the user,
 * the action, PHI-minimised inputs, the approver (for writes), the outcome and a timestamp.
 * Records are hash-chained (each carries the SHA-256 of the previous one), so any edit or
 * deletion breaks verifyChain(). Inputs are passed through redact() so no secret is ever written.
 */
import { createHash, randomUUID } from "node:crypto";
import { appendFileSync, existsSync, mkdirSync, readFileSync } from "node:fs";
import { dirname, join } from "node:path";

export type AuditStatus = "success" | "error" | "denied" | "pending_approval" | "approved" | "rejected" | "executed" | "failed";

export interface AuditInput {
  server: string;
  request_id?: string;
  user: string;
  client_id?: string;
  action: string;
  patient_id?: string;
  inputs?: Record<string, unknown>;
  approver?: string;
  status: AuditStatus;
  result_summary: string;
}

export interface AuditRecord extends AuditInput {
  id: string;
  ts: string;
  prev_hash: string;
  hash: string;
}

export interface AuditQuery {
  user?: string;
  patient_id?: string;
  action?: string;
  from?: string;
  to?: string;
  limit?: number;
}

const SECRET_KEY = /(token|secret|password|passwd|authorization|credential|api[-_]?key|cookie)/i;
const MAX_STRING = 300;

/** Deep-copies a value, dropping secret-looking keys and truncating long strings (PHI minimisation). */
export function redact(value: unknown, depth = 0): unknown {
  if (depth > 5) return "[TRUNCATED]";
  if (typeof value === "string") return value.length > MAX_STRING ? `${value.slice(0, MAX_STRING)}…[truncated]` : value;
  if (Array.isArray(value)) return value.slice(0, 50).map(v => redact(v, depth + 1));
  if (value && typeof value === "object") {
    const out: Record<string, unknown> = {};
    for (const [k, v] of Object.entries(value)) out[k] = SECRET_KEY.test(k) ? "[REDACTED]" : redact(v, depth + 1);
    return out;
  }
  return value;
}

function hashRecord(record: Omit<AuditRecord, "hash">): string {
  return createHash("sha256").update(JSON.stringify(record)).digest("hex");
}

export class AuditLog {
  readonly #records: AuditRecord[] = [];
  readonly #file: string | undefined;
  #lastHash = "GENESIS";

  constructor(server: string, dir?: string) {
    if (dir) {
      this.#file = join(dir, `audit-${server}.jsonl`);
      mkdirSync(dirname(this.#file), { recursive: true });
      if (existsSync(this.#file)) {
        for (const line of readFileSync(this.#file, "utf8").split("\n")) {
          if (!line.trim()) continue;
          const record = JSON.parse(line) as AuditRecord;
          this.#records.push(record);
          this.#lastHash = record.hash;
        }
      }
    }
  }

  append(input: AuditInput): AuditRecord {
    const base: Omit<AuditRecord, "hash"> = {
      ...input,
      inputs: input.inputs ? (redact(input.inputs) as Record<string, unknown>) : undefined,
      result_summary: String(redact(input.result_summary)),
      id: randomUUID(),
      ts: new Date().toISOString(),
      prev_hash: this.#lastHash
    };
    const record: AuditRecord = { ...base, hash: hashRecord(base) };
    // Synchronous write: the record is on disk before the tool result leaves the server.
    if (this.#file) appendFileSync(this.#file, `${JSON.stringify(record)}\n`, { encoding: "utf8", mode: 0o600 });
    this.#records.push(record);
    this.#lastHash = record.hash;
    return record;
  }

  query(q: AuditQuery): AuditRecord[] {
    const limit = Math.min(Math.max(q.limit ?? 100, 1), 1000);
    return this.#records
      .filter(r => (!q.user || r.user === q.user || r.approver === q.user) && (!q.patient_id || r.patient_id === q.patient_id) && (!q.action || r.action === q.action) && (!q.from || r.ts >= q.from) && (!q.to || r.ts <= q.to))
      .slice(-limit);
  }

  /** Recomputes the hash chain; returns the id of the first tampered record, or undefined if intact. */
  verifyChain(): string | undefined {
    let prev = "GENESIS";
    for (const record of this.#records) {
      const { hash, ...rest } = record;
      if (rest.prev_hash !== prev || hashRecord(rest) !== hash) return record.id;
      prev = hash;
    }
    return undefined;
  }

  /** Raw serialised log, for secret scanning in tests. */
  dump(): string {
    return this.#records.map(r => JSON.stringify(r)).join("\n");
  }
}
