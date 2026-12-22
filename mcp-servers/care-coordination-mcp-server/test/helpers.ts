/**
 * Test harness: starts the three servers in-process on the given ports with a fresh dev secret,
 * and mints audience-bound tokens. Each node:test file runs in its own process, so env is per file.
 */
import { randomBytes } from "node:crypto";
import type { Server as HttpServer } from "node:http";
import { Client, StreamableHTTPClientTransport } from "@modelcontextprotocol/client";
import { SignJWT } from "jose";

export type ServerName = "ehr" | "scheduling" | "care-actions";

export interface Harness {
  url(server: ServerName, path?: string): URL;
  token(user: string, server: ServerName, scopes: string, opts?: { expiresIn?: string | number; audience?: string }): Promise<string>;
  connect(server: ServerName, jwt: string): Promise<Client>;
  close(): Promise<void>;
}

export async function startServers(basePort: number, extraEnv: Record<string, string> = {}): Promise<Harness> {
  const secret = randomBytes(32).toString("hex");
  Object.assign(process.env, {
    NODE_ENV: "test",
    AUTH_DEV_HS256_SECRET: secret,
    AUTH_ISSUER: "https://idp.dev.local/",
    EHR_PORT: String(basePort),
    SCHEDULING_PORT: String(basePort + 1),
    CARE_ACTIONS_PORT: String(basePort + 2),
    CLOCK_TODAY: "2026-12-21",
    RATE_LIMIT_PER_MINUTE: "1000",
    ...extraEnv
  });
  const { createRuntime, listen, SERVER_NAMES } = await import("../src/app.js");
  const { loadConfig } = await import("../src/shared/config.js");
  const config = loadConfig();
  const rt = createRuntime(config, { retryPolicy: { timeoutMs: 400, maxRetries: 3, baseDelayMs: 5, maxDelayMs: 20 } });
  const servers: HttpServer[] = [];
  for (const name of SERVER_NAMES) servers.push(await listen(name, rt));
  const clients: Client[] = [];

  return {
    url: (server, path) => (path ? new URL(path, config.publicUrls[server]) : config.publicUrls[server]),
    token: (user, server, scopes, opts = {}) =>
      new SignJWT({ scope: scopes, client_id: "unit-test" })
        .setProtectedHeader({ alg: "HS256" })
        .setIssuer(config.auth.issuer)
        .setAudience(opts.audience ?? config.publicUrls[server].href)
        .setSubject(user)
        .setIssuedAt(Math.floor(Date.now() / 1000) - 120)
        .setExpirationTime(opts.expiresIn ?? "10m")
        .sign(new TextEncoder().encode(secret)),
    connect: async (server, jwt) => {
      const client = new Client({ name: "unit-test", version: "1.0.0" });
      await client.connect(new StreamableHTTPClientTransport(config.publicUrls[server], { requestInit: { headers: { Authorization: `Bearer ${jwt}` } } }));
      clients.push(client);
      return client;
    },
    close: async () => {
      await Promise.allSettled(clients.map(c => c.close()));
      await Promise.all(servers.map(s => new Promise<void>(resolve => { s.closeAllConnections?.(); s.close(() => resolve()); })));
    }
  };
}
