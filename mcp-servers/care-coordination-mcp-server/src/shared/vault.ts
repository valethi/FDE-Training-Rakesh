/**
 * Per-user downstream credentials (FR-021, FR-022, FR-026).
 *
 * The executor asks the vault for the *requesting user's* token for one source system at the
 * moment of the call. The token is wrapped in DownstreamCredential so that serialising,
 * logging or string-interpolating it yields "[REDACTED]": it can only be read deliberately,
 * by the adapter that sends it.
 */
import { randomBytes } from "node:crypto";
import { inspect } from "node:util";

export type SystemId = "EHR_A" | "EHR_B" | "SCHED_1" | "SCHED_2" | "SCHED_3" | "REFERRALS";

export class DownstreamCredential {
  readonly #token: string;
  constructor(
    token: string,
    readonly userId: string,
    readonly system: SystemId
  ) {
    this.#token = token;
  }
  /** Only adapters call this, to put the token in the outbound Authorization header. */
  reveal(): string {
    return this.#token;
  }
  toJSON(): string {
    return "[REDACTED]";
  }
  toString(): string {
    return "[REDACTED]";
  }
  [inspect.custom](): string {
    return `DownstreamCredential(${this.userId} -> ${this.system}, [REDACTED])`;
  }
}

export interface TokenVault {
  /** Fetch the user's delegated token for `system`. Throws if the user has none (no fallback to a shared key). */
  getCredential(userId: string, system: SystemId, signal?: AbortSignal): Promise<DownstreamCredential>;
}

/**
 * Development vault: mints an opaque random token per (user, system) and remembers who owns it,
 * so the mock source systems can check that each call carries the caller's own identity.
 * Replace with HashiCorp Vault / AWS Secrets Manager / Azure Key Vault + OAuth token exchange in production.
 */
export class DevTokenVault implements TokenVault {
  readonly #tokens = new Map<string, string>(); // `${user}|${system}` -> token
  readonly #owners = new Map<string, { userId: string; system: SystemId }>(); // token -> owner

  async getCredential(userId: string, system: SystemId): Promise<DownstreamCredential> {
    const key = `${userId}|${system}`;
    let token = this.#tokens.get(key);
    if (!token) {
      token = `dev_${randomBytes(24).toString("base64url")}`;
      this.#tokens.set(key, token);
      this.#owners.set(token, { userId, system });
    }
    return new DownstreamCredential(token, userId, system);
  }

  /** Used by mock systems only: who does this bearer token belong to? */
  resolve(token: string): { userId: string; system: SystemId } | undefined {
    return this.#owners.get(token);
  }

  /** Rotate every token for a user (scheduled rotation). Old tokens stop working immediately. */
  rotate(userId: string): void {
    this.revoke(userId);
  }

  /** Revoke every token for a user, e.g. after a suspected exposure (FR-026). */
  revoke(userId: string): void {
    for (const [key, token] of this.#tokens) {
      if (key.startsWith(`${userId}|`)) {
        this.#tokens.delete(key);
        this.#owners.delete(token);
      }
    }
  }

  /** Test hook: every token value currently issued, so a secret scan can look for them. */
  allIssuedTokensForSecretScan(): string[] {
    return [...this.#owners.keys()];
  }
}
