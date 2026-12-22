/**
 * Runtime configuration, read once from the environment at startup.
 * Secrets (signing keys, downstream credentials) are never read from anywhere else
 * and never echoed back in logs (FR-022).
 */

export type ServerName = "ehr" | "scheduling" | "care-actions";

export interface AppConfig {
  production: boolean;
  host: string;
  allowedHosts: string[] | undefined;
  ports: Record<ServerName, number>;
  publicUrls: Record<ServerName, URL>;
  auth: {
    issuer: string;
    jwksUrl: string | undefined;
    devHs256Secret: string | undefined;
    authorizationEndpoint: string;
    tokenEndpoint: string;
  };
  auditLogDir: string | undefined;
  approvalAllowSelf: boolean;
  rateLimitPerMinute: number;
  /** Fixed "today" (YYYY-MM-DD) for reproducible demos/evaluations. Real clock when unset. */
  clockToday: string | undefined;
  /** Allow the in-memory mock source systems. Refused in production unless explicitly set. */
  allowMockSystems: boolean;
}

const DEFAULT_PORTS: Record<ServerName, number> = { ehr: 3101, scheduling: 3102, "care-actions": 3103 };

function env(name: string): string | undefined {
  const value = process.env[name];
  return value === undefined || value.trim() === "" ? undefined : value.trim();
}

export function loadConfig(): AppConfig {
  const production = process.env.NODE_ENV === "production";
  const host = env("HOST") ?? "127.0.0.1";
  const ports: Record<ServerName, number> = {
    ehr: Number(env("EHR_PORT") ?? DEFAULT_PORTS.ehr),
    scheduling: Number(env("SCHEDULING_PORT") ?? DEFAULT_PORTS.scheduling),
    "care-actions": Number(env("CARE_ACTIONS_PORT") ?? DEFAULT_PORTS["care-actions"])
  };
  const publicUrls: Record<ServerName, URL> = {
    ehr: new URL(env("EHR_PUBLIC_URL") ?? `http://127.0.0.1:${ports.ehr}/mcp`),
    scheduling: new URL(env("SCHEDULING_PUBLIC_URL") ?? `http://127.0.0.1:${ports.scheduling}/mcp`),
    "care-actions": new URL(env("CARE_ACTIONS_PUBLIC_URL") ?? `http://127.0.0.1:${ports["care-actions"]}/mcp`)
  };

  const issuer = env("AUTH_ISSUER") ?? "https://idp.dev.local/";
  const devHs256Secret = env("AUTH_DEV_HS256_SECRET");
  const jwksUrl = env("AUTH_JWKS_URL");

  if (production && devHs256Secret) {
    throw new Error("AUTH_DEV_HS256_SECRET is for development only and is refused when NODE_ENV=production. Configure AUTH_JWKS_URL.");
  }
  if (!jwksUrl && !devHs256Secret) {
    throw new Error("No token verification configured: set AUTH_JWKS_URL (production) or AUTH_DEV_HS256_SECRET (development).");
  }
  if (devHs256Secret && devHs256Secret.length < 32) {
    throw new Error("AUTH_DEV_HS256_SECRET must be at least 32 characters.");
  }
  if (production) {
    for (const [name, url] of Object.entries(publicUrls)) {
      if (url.protocol !== "https:") throw new Error(`${name} public URL must use https in production (PHI in transit, NFR-005).`);
    }
  }

  const allowedHostsRaw = env("ALLOWED_HOSTS");
  const allowMockSystems = env("ALLOW_MOCK_SYSTEMS") === "true" || !production;

  return {
    production,
    host,
    allowedHosts: allowedHostsRaw ? allowedHostsRaw.split(",").map(h => h.trim()).filter(Boolean) : undefined,
    ports,
    publicUrls,
    auth: {
      issuer,
      jwksUrl,
      devHs256Secret,
      authorizationEndpoint: env("AUTH_AUTHORIZATION_ENDPOINT") ?? new URL("authorize", issuer).href,
      tokenEndpoint: env("AUTH_TOKEN_ENDPOINT") ?? new URL("token", issuer).href
    },
    auditLogDir: env("AUDIT_LOG_DIR"),
    approvalAllowSelf: env("APPROVAL_ALLOW_SELF") === "true",
    rateLimitPerMinute: Number(env("RATE_LIMIT_PER_MINUTE") ?? 60),
    clockToday: env("CLOCK_TODAY"),
    allowMockSystems
  };
}

/** Today's date as YYYY-MM-DD, honouring CLOCK_TODAY for reproducible runs. */
export function todayIso(config: Pick<AppConfig, "clockToday">): string {
  return config.clockToday ?? new Date().toISOString().slice(0, 10);
}
