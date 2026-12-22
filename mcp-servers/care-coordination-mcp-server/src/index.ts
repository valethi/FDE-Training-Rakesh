#!/usr/bin/env node
/**
 * Entry point. Usage:
 *   node dist/index.js [ehr|scheduling|care-actions|all]     (or SERVER=... in the environment)
 *
 * Each server can run as its own process (production: one deployment per server, behind TLS).
 * "all" runs the three in one process sharing the mock source systems, for local development.
 */
import { createRuntime, listen, SERVER_NAMES } from "./app.js";
import { loadConfig, type ServerName } from "./shared/config.js";

async function main(): Promise<void> {
  const choice = process.argv[2] ?? process.env.SERVER ?? "all";
  const names: ServerName[] = choice === "all" ? [...SERVER_NAMES] : SERVER_NAMES.includes(choice as ServerName) ? [choice as ServerName] : [];
  if (names.length === 0) {
    console.error(`Unknown server "${choice}". Use one of: ${SERVER_NAMES.join(", ")}, all.`);
    process.exit(2);
  }

  const config = loadConfig();
  const runtime = createRuntime(config);
  for (const name of names) {
    await listen(name, runtime);
    console.error(`${name}-mcp-server listening on http://${config.host}:${config.ports[name]}${config.publicUrls[name].pathname} (public URL ${config.publicUrls[name].href})`);
  }
  if (config.allowMockSystems) console.error("WARNING: using in-memory MOCK source systems with fictional data. Do not use with real PHI.");
}

main().catch(error => {
  console.error(`Startup failed: ${error instanceof Error ? error.message : String(error)}`);
  process.exit(1);
});
