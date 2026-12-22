/**
 * Calls to source systems: 10 s timeout per attempt (FR-027), at most 3 retries with exponential
 * backoff and full jitter on timeout / 429 / 5xx (FR-028). Non-retryable failures (400/401/403/404)
 * fail fast. The caller's AbortSignal (client cancellation) stops everything immediately.
 */
import { SourceSystemError } from "./errors.js";

export interface RetryPolicy {
  timeoutMs: number;
  maxRetries: number;
  baseDelayMs: number;
  maxDelayMs: number;
}

export const DEFAULT_RETRY_POLICY: RetryPolicy = { timeoutMs: 10_000, maxRetries: 3, baseDelayMs: 300, maxDelayMs: 4_000 };

export interface CallOutcome<T> {
  value: T;
  attempts: number;
}

function sleep(ms: number, signal?: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) return reject(signal.reason);
    const timer = setTimeout(() => {
      signal?.removeEventListener("abort", onAbort);
      resolve();
    }, ms);
    const onAbort = () => {
      clearTimeout(timer);
      reject(signal?.reason);
    };
    signal?.addEventListener("abort", onAbort, { once: true });
  });
}

export async function callSourceSystem<T>(
  system: string,
  operation: (signal: AbortSignal) => Promise<T>,
  options: { signal?: AbortSignal; policy?: RetryPolicy; onRetry?: (attempt: number, error: SourceSystemError) => void } = {}
): Promise<CallOutcome<T>> {
  const policy = options.policy ?? DEFAULT_RETRY_POLICY;
  let attempt = 0;
  for (;;) {
    attempt++;
    const timeout = AbortSignal.timeout(policy.timeoutMs);
    const signal = options.signal ? AbortSignal.any([options.signal, timeout]) : timeout;
    let error: SourceSystemError;
    try {
      return { value: await operation(signal), attempts: attempt };
    } catch (caught) {
      if (options.signal?.aborted) throw caught; // the client cancelled: do not retry
      if (caught instanceof SourceSystemError) error = caught;
      else if (timeout.aborted) error = new SourceSystemError(system, "timeout");
      else if (caught instanceof Error && (caught.name === "TimeoutError" || caught.name === "AbortError")) error = new SourceSystemError(system, "timeout");
      else error = new SourceSystemError(system, 502, "Unexpected failure talking to the source system");
    }
    const retriesUsed = attempt - 1;
    if (!error.retryable || retriesUsed >= policy.maxRetries) {
      throw Object.assign(error, { attempts: attempt });
    }
    options.onRetry?.(attempt, error);
    const ceiling = Math.min(policy.maxDelayMs, policy.baseDelayMs * 2 ** retriesUsed);
    await sleep(Math.random() * ceiling, options.signal); // full jitter
  }
}

/** Number of attempts recorded on an error thrown by callSourceSystem. */
export function attemptsOf(error: unknown): number {
  return typeof (error as { attempts?: unknown }).attempts === "number" ? (error as { attempts: number }).attempts : 1;
}
