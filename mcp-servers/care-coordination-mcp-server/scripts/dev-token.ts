/**
 * DEVELOPMENT ONLY: mint a short-lived HS256 access token for local testing.
 * In production, tokens come from the identity provider through the OAuth 2.1 authorization-code flow.
 *
 *   AUTH_DEV_HS256_SECRET=... npm run dev-token -- <user> <ehr|scheduling|care-actions> "<scopes>" [ttlSeconds]
 *   e.g. npm run dev-token -- coord.alice ehr "ehr.read"
 */
import { SignJWT } from "jose";
import { loadConfig, type ServerName } from "../src/shared/config.js";

const [user, server, scopes, ttl] = process.argv.slice(2);
if (!user || !server || !scopes) {
  console.error('Usage: npm run dev-token -- <user> <ehr|scheduling|care-actions> "<space-separated scopes>" [ttlSeconds]');
  process.exit(2);
}
const config = loadConfig();
if (!config.auth.devHs256Secret) {
  console.error("AUTH_DEV_HS256_SECRET is not set.");
  process.exit(2);
}
const audience = config.publicUrls[server as ServerName];
if (!audience) {
  console.error(`Unknown server "${server}".`);
  process.exit(2);
}
const token = await new SignJWT({ scope: scopes, client_id: "coordinator-app-dev" })
  .setProtectedHeader({ alg: "HS256" })
  .setIssuer(config.auth.issuer)
  .setAudience(audience.href)
  .setSubject(user)
  .setIssuedAt()
  .setExpirationTime(`${Number(ttl ?? 3600)}s`)
  .sign(new TextEncoder().encode(config.auth.devHs256Secret));
process.stdout.write(`${token}\n`);
