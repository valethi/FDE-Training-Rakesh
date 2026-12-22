/**
 * Container check (T-014): against running servers (docker compose up, or npm start), verifies for each
 * server that /healthz is up, /mcp without a token is a 401 problem+json with a challenge, and an MCP
 * client with a dev token can list tools. Uses AUTH_DEV_HS256_SECRET from the environment or .env.
 *
 *   Run: npm run container-check        (BASE_HOST defaults to 127.0.0.1)
 */
import { existsSync, readFileSync } from "node:fs";
import { Client, StreamableHTTPClientTransport } from "@modelcontextprotocol/client";
import { SignJWT } from "jose";

if (!process.env.AUTH_DEV_HS256_SECRET && existsSync(".env")) {
  for (const line of readFileSync(".env", "utf8").split(/\r?\n/)) {
    const m = /^\s*AUTH_DEV_HS256_SECRET\s*=\s*(\S+)/.exec(line);
    if (m) process.env.AUTH_DEV_HS256_SECRET = m[1];
  }
}
const secret = process.env.AUTH_DEV_HS256_SECRET;
if (!secret) {
  console.error("Set AUTH_DEV_HS256_SECRET (or put it in .env) to the secret the servers use.");
  process.exit(2);
}
const host = process.env.BASE_HOST ?? "127.0.0.1";
const issuer = process.env.AUTH_ISSUER ?? "https://idp.dev.local/";
const SERVERS = [
  { name: "ehr", port: 3101, scope: "ehr.read", tools: 2 },
  { name: "scheduling", port: 3102, scope: "scheduling.read", tools: 1 },
  { name: "care-actions", port: 3103, scope: "care.read", tools: 4 }
];

let failures = 0;
for (const s of SERVERS) {
  const url = new URL(`http://${host}:${s.port}/mcp`);
  try {
    const health = await fetch(new URL("/healthz", url));
    if (health.status !== 200) throw new Error(`/healthz returned ${health.status}`);
    const anon = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json", Accept: "application/json, text/event-stream" }, body: "{}" });
    const type = anon.headers.get("content-type") ?? "";
    if (anon.status !== 401 || !type.startsWith("application/problem+json") || !anon.headers.get("www-authenticate")) {
      throw new Error(`unauthenticated call returned ${anon.status} ${type}`);
    }
    const jwt = await new SignJWT({ scope: s.scope, client_id: "container-check" })
      .setProtectedHeader({ alg: "HS256" }).setIssuer(issuer).setAudience(url.href).setSubject("coord.alice")
      .setIssuedAt().setExpirationTime("5m").sign(new TextEncoder().encode(secret));
    const client = new Client({ name: "container-check", version: "1.0.0" });
    await client.connect(new StreamableHTTPClientTransport(url, { requestInit: { headers: { Authorization: `Bearer ${jwt}` } } }));
    const { tools } = await client.listTools();
    await client.close();
    if (tools.length !== s.tools) throw new Error(`expected ${s.tools} tools, got ${tools.length}`);
    console.error(`  ✓ ${s.name}: healthy, 401 problem+json without token, ${tools.length} tool(s) listed`);
  } catch (error) {
    failures++;
    console.error(`  ✗ ${s.name}: ${error instanceof Error ? error.message : String(error)}`);
  }
}
console.error(failures ? `${failures} server(s) failed` : "All servers OK");
process.exit(failures ? 1 : 0);
