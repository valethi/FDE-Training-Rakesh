/**
 * Load test (T-016, NFR-001, NFR-013): N concurrent coordinators each run several
 * scheduling_find_slots calls through real MCP clients over HTTP (servers in-process, mock systems
 * healthy). Reports p50/p95 and fails if p95 is above the target (default 3 s).
 *
 *   Run: npm run perf -- [clients=50] [callsPerClient=10] [targetMs=3000]
 */
import { mkdirSync, writeFileSync } from "node:fs";
import { startServers } from "../test/helpers.js";

const [clients = 50, calls = 10, targetMs = 3000] = process.argv.slice(2).map(Number);
const SPECIALTIES = ["cardiology", "primary_care", "pulmonology", "neurology", "orthopedics", "physical_therapy"];

const h = await startServers(44101, { RATE_LIMIT_PER_MINUTE: "100000" });
const timings: number[] = [];
let errors = 0;

await Promise.all(
  Array.from({ length: clients }, async (_, i) => {
    const user = i % 2 === 0 ? "coord.alice" : "coord.bob";
    const client = await h.connect("scheduling", await h.token(user, "scheduling", "scheduling.read"));
    for (let n = 0; n < calls; n++) {
      const started = performance.now();
      const r = (await client.callTool({ name: "scheduling_find_slots", arguments: { specialty: SPECIALTIES[(i + n) % SPECIALTIES.length], start_date: "2026-12-22", end_date: "2027-01-04" } })) as { isError?: boolean };
      timings.push(performance.now() - started);
      if (r.isError) errors++;
    }
  })
);
await h.close();

timings.sort((a, b) => a - b);
const pct = (p: number) => timings[Math.min(timings.length - 1, Math.ceil((p / 100) * timings.length) - 1)]!;
const report = { clients, calls_per_client: calls, total_calls: timings.length, errors, p50_ms: Math.round(pct(50)), p95_ms: Math.round(pct(95)), max_ms: Math.round(timings.at(-1)!), target_p95_ms: targetMs };
const pass = report.p95_ms <= targetMs && errors === 0;
mkdirSync(new URL("../reports/", import.meta.url), { recursive: true });
writeFileSync(new URL("../reports/perf-results.json", import.meta.url), JSON.stringify({ ...report, pass }, null, 2));
console.error(JSON.stringify(report));
console.error(pass ? "PASS" : "FAIL");
process.exit(pass ? 0 : 1);
