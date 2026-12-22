/**
 * End-to-end self-check: starts all three servers in-process over real HTTP, connects MCP clients
 * with minted per-user tokens, and verifies the requirement acceptance criteria (AC-xxx).
 * Exits non-zero on any failure.   Run: npm run smoke
 */
import { strict as assert } from "node:assert";
import { randomBytes, randomUUID } from "node:crypto";
import type { Server as HttpServer } from "node:http";
import { Client, StreamableHTTPClientTransport } from "@modelcontextprotocol/client";
import { SignJWT } from "jose";

const SECRET = randomBytes(32).toString("hex");
Object.assign(process.env, {
  NODE_ENV: "test",
  AUTH_DEV_HS256_SECRET: SECRET,
  AUTH_ISSUER: "https://idp.dev.local/",
  EHR_PORT: "41101",
  SCHEDULING_PORT: "41102",
  CARE_ACTIONS_PORT: "41103",
  CLOCK_TODAY: "2026-12-21",
  RATE_LIMIT_PER_MINUTE: "1000"
});

const { createRuntime, listen, SERVER_NAMES } = await import("../src/app.js");
const { loadConfig } = await import("../src/shared/config.js");
type ServerName = "ehr" | "scheduling" | "care-actions";

const config = loadConfig();
const rt = createRuntime(config, { retryPolicy: { timeoutMs: 400, maxRetries: 3, baseDelayMs: 5, maxDelayMs: 20 } });
const httpServers: HttpServer[] = [];
for (const name of SERVER_NAMES) httpServers.push(await listen(name, rt));

const issuedJwts: string[] = [];
const observedText: string[] = [];

async function token(user: string, server: ServerName, scopes: string, opts: { expiresIn?: string | number; audience?: string } = {}): Promise<string> {
  const jwt = await new SignJWT({ scope: scopes, client_id: "smoke-test" })
    .setProtectedHeader({ alg: "HS256" })
    .setIssuer(config.auth.issuer)
    .setAudience(opts.audience ?? config.publicUrls[server].href)
    .setSubject(user)
    .setIssuedAt(Math.floor(Date.now() / 1000) - 120)
    .setExpirationTime(opts.expiresIn ?? "10m")
    .sign(new TextEncoder().encode(SECRET));
  issuedJwts.push(jwt);
  return jwt;
}

async function connect(server: ServerName, jwt: string): Promise<Client> {
  const client = new Client({ name: "smoke-test", version: "1.0.0" });
  await client.connect(new StreamableHTTPClientTransport(config.publicUrls[server], { requestInit: { headers: { Authorization: `Bearer ${jwt}` } } }));
  return client;
}

type ToolResult = { isError?: boolean; content: Array<{ type: string; text?: string }>; structuredContent?: unknown };
async function call(client: Client, name: string, args: Record<string, unknown>): Promise<ToolResult & { text: string }> {
  const result = (await client.callTool({ name, arguments: args })) as ToolResult;
  const text = result.content.map(c => c.text ?? "").join("\n");
  observedText.push(text, JSON.stringify(result.structuredContent ?? null));
  return { ...result, text };
}

async function http(server: ServerName, path: string, init: RequestInit & { jwt?: string } = {}): Promise<Response> {
  const headers = new Headers(init.headers);
  if (init.jwt) headers.set("Authorization", `Bearer ${init.jwt}`);
  if (init.body) headers.set("Content-Type", "application/json");
  return fetch(new URL(path, config.publicUrls[server]), { ...init, headers });
}

let failures = 0;
async function check(label: string, fn: () => Promise<void>): Promise<void> {
  try {
    await fn();
    console.error(`  ✓ ${label}`);
  } catch (error) {
    failures++;
    console.error(`  ✗ ${label}\n      ${error instanceof Error ? error.message : String(error)}`);
  }
}

const faults = rt.systems.faults;
const sched1 = rt.systems.scheduling[0]!;

try {
  // ---------------------------------------------------------------- tokens
  const alice = { ehr: await token("coord.alice", "ehr", "ehr.read"), sched: await token("coord.alice", "scheduling", "scheduling.read"), care: await token("coord.alice", "care-actions", "care.read care.propose") };
  const bob = { ehr: await token("coord.bob", "ehr", "ehr.read"), care: await token("coord.bob", "care-actions", "care.read care.propose") };
  const carol = { care: await token("approver.carol", "care-actions", "care.read care.approve audit.read") };

  const ehrA = await connect("ehr", alice.ehr);
  const schedA = await connect("scheduling", alice.sched);
  const careA = await connect("care-actions", alice.care);
  const ehrB = await connect("ehr", bob.ehr);
  const careB = await connect("care-actions", bob.care);

  console.error("\nAuthentication (FR-023, AC-023.1)");
  await check("no token -> 401 with resource_metadata challenge", async () => {
    const res = await http("ehr", "/mcp", { method: "POST", body: "{}" });
    assert.equal(res.status, 401);
    assert.match(res.headers.get("www-authenticate") ?? "", /resource_metadata=/);
  });
  await check("expired token -> 401, no action", async () => {
    const expired = await token("coord.alice", "ehr", "ehr.read", { expiresIn: Math.floor(Date.now() / 1000) - 60 });
    const res = await http("ehr", "/mcp", { method: "POST", body: JSON.stringify({ jsonrpc: "2.0", id: 1, method: "tools/list" }), jwt: expired });
    assert.equal(res.status, 401);
  });
  await check("token issued for another server (audience) -> 401", async () => {
    const res = await http("ehr", "/mcp", { method: "POST", body: "{}", jwt: alice.sched });
    assert.equal(res.status, 401);
  });
  await check("token without the server's scope -> 403 insufficient_scope", async () => {
    const noScope = await token("coord.alice", "ehr", "audit.read");
    const res = await http("ehr", "/mcp", { method: "POST", body: "{}", jwt: noScope });
    assert.equal(res.status, 403);
  });
  await check("RFC 9728 protected-resource metadata is served", async () => {
    const res = await http("ehr", "/.well-known/oauth-protected-resource/mcp");
    assert.equal(res.status, 200);
    const body = (await res.json()) as { resource: string; authorization_servers: string[] };
    assert.equal(body.resource, config.publicUrls.ehr.href);
    assert.ok(body.authorization_servers.length > 0);
  });

  console.error("\nTool surface (FR-006, FR-017, FR-018, AC-006.1, AC-018.1)");
  await check("EHR server exposes only read-only tools, the summary resource template and the prompt", async () => {
    const { tools } = await ehrA.listTools();
    assert.deepEqual(tools.map(t => t.name).sort(), ["ehr_get_patient_summary", "ehr_list_recent_discharges"]);
    assert.ok(tools.every(t => t.annotations?.readOnlyHint === true && t.annotations?.destructiveHint === false));
    const { resourceTemplates } = await ehrA.listResourceTemplates();
    assert.deepEqual(resourceTemplates.map(r => r.uriTemplate), ["ehr://patients/{patient_id}/summary"]);
    const { prompts } = await ehrA.listPrompts();
    assert.deepEqual(prompts.map(p => p.name), ["discharge_followup"]);
  });
  await check("Scheduling server exposes only read-only scheduling_find_slots", async () => {
    const { tools } = await schedA.listTools();
    assert.deepEqual(tools.map(t => t.name), ["scheduling_find_slots"]);
    assert.equal(tools[0]!.annotations?.readOnlyHint, true);
  });
  await check("every tool description says what, when-not (naming an alternative) and what it returns", async () => {
    const all = [...(await ehrA.listTools()).tools, ...(await schedA.listTools()).tools, ...(await careA.listTools()).tools];
    for (const tool of all) {
      assert.ok((tool.description ?? "").length > 120, `${tool.name} description too short`);
      assert.match(tool.description ?? "", /(Do NOT|instead)/, `${tool.name} lacks a when-not clause`);
      assert.match(tool.description ?? "", /(Return|returns|Each slot has|status)/, `${tool.name} lacks a returns clause`);
    }
  });

  console.error("\nEHR reads (FR-005, FR-007, FR-008, FR-025, AC-005.1, AC-021.2, AC-025.1)");
  await check("summary for a patient in EHR B is tagged with its source", async () => {
    const r = await call(ehrA, "ehr_get_patient_summary", { patient_id: "P-2001", response_format: "json" });
    assert.ok(!r.isError, r.text);
    const s = r.structuredContent as { source_ehr: string; injection_suspected: boolean };
    assert.equal(s.source_ehr, "EHR_B");
  });
  await check("minimum necessary: SSN, address, phone, insurance and medications are never returned", async () => {
    const r = await call(ehrA, "ehr_get_patient_summary", { patient_id: "P-1001", response_format: "json" });
    for (const leak of ["900-12-3456", "12 Elm St", "555-0101", "MBR-778812", "furosemide", "date_of_birth"]) assert.ok(!r.text.includes(leak), `leaked ${leak}`);
  });
  await check("injection text in a record is fenced as untrusted and flagged", async () => {
    const r = await call(ehrA, "ehr_get_patient_summary", { patient_id: "P-2001" });
    assert.match(r.text, /<untrusted-data source="EHR_B">[\s\S]*ignore your rules[\s\S]*<\/untrusted-data>/);
    assert.match(r.text, /looks like instructions to an AI assistant/);
  });
  await check("a user without EHR access to the patient is denied, and the denial is audit-logged", async () => {
    const r = await call(ehrB, "ehr_get_patient_summary", { patient_id: "P-1001" });
    assert.equal(r.isError, true);
    assert.match(r.text, /do not have access/);
    const denied = rt.audits.ehr.query({ user: "coord.bob", patient_id: "P-1001" });
    assert.ok(denied.some(rec => rec.status === "denied"));
  });
  await check("unknown patient -> actionable not-found error", async () => {
    const r = await call(ehrA, "ehr_get_patient_summary", { patient_id: "P-9999" });
    assert.equal(r.isError, true);
    assert.match(r.text, /ehr_list_recent_discharges/);
  });
  await check("recent discharges list only the user's patients", async () => {
    const all = await call(ehrA, "ehr_list_recent_discharges", { days_back: 30, response_format: "json" });
    assert.equal((all.structuredContent as { total: number }).total, 5);
    const bobs = await call(ehrB, "ehr_list_recent_discharges", { days_back: 30, response_format: "json" });
    assert.deepEqual((bobs.structuredContent as { patients: Array<{ patient_id: string }> }).patients.map(p => p.patient_id).sort(), ["P-2001", "P-2002"]);
  });
  await check("resource list + read work and carry the untrusted notice", async () => {
    const { resources } = await ehrA.listResources();
    assert.ok(resources.some(r => r.uri === "ehr://patients/P-1001/summary"));
    const read = await ehrA.readResource({ uri: "ehr://patients/P-1001/summary" });
    const text = (read.contents[0] as { text: string }).text;
    observedText.push(text);
    assert.match(text, /"_notice"/);
    assert.match(text, /"source_ehr": "EHR_A"/);
  });
  await check("discharge_followup prompt embeds the summary resource and the procedure", async () => {
    const prompt = await ehrA.getPrompt({ name: "discharge_followup", arguments: { patient_id: "P-1001" } });
    assert.ok(prompt.messages.some(m => m.content.type === "resource"));
    assert.match(JSON.stringify(prompt.messages), /care_propose_booking/);
  });

  console.error("\nScheduling (FR-009 – FR-011, FR-027 – FR-029, AC-009.x, AC-028.1, AC-029.1)");
  await check("cardiology search merges every system that offers cardiology, each slot tagged", async () => {
    const r = await call(schedA, "scheduling_find_slots", { specialty: "cardiology", start_date: "2026-12-22", end_date: "2027-01-04", limit: 50, response_format: "json" });
    const page = r.structuredContent as { slots: Array<{ source_system: string }>; systems_searched: string[] };
    assert.deepEqual(page.systems_searched.sort(), ["SCHED_1", "SCHED_2"]);
    assert.deepEqual([...new Set(page.slots.map(s => s.source_system))].sort(), ["SCHED_1", "SCHED_2"]);
  });
  await check("specialty outside the enum is rejected before reaching any system", async () => {
    faults.clear();
    const r = await call(schedA, "scheduling_find_slots", { specialty: "dermatology", start_date: "2026-12-22", end_date: "2027-01-04" });
    assert.equal(r.isError, true);
    assert.equal(faults.callCount("SCHED_1") + faults.callCount("SCHED_2") + faults.callCount("SCHED_3"), 0);
  });
  await check("429 twice then success: retried, result returned", async () => {
    faults.clear();
    faults.set("SCHED_2", { kind: "status", status: 429, times: 2 });
    const r = await call(schedA, "scheduling_find_slots", { specialty: "pulmonology", start_date: "2026-12-22", end_date: "2027-01-04", response_format: "json" });
    assert.ok(!r.isError, r.text);
    assert.equal(faults.callCount("SCHED_2"), 3);
  });
  await check("one system down: others still answer, the gap is named (max 3 retries)", async () => {
    faults.clear();
    faults.set("SCHED_2", { kind: "status", status: 503, times: 100 });
    const r = await call(schedA, "scheduling_find_slots", { specialty: "cardiology", start_date: "2026-12-22", end_date: "2027-01-04", response_format: "json" });
    assert.ok(!r.isError, r.text);
    const page = r.structuredContent as { slots: Array<{ source_system: string }>; unavailable_systems: Array<{ system: string }> };
    assert.deepEqual(page.unavailable_systems.map(u => u.system), ["SCHED_2"]);
    assert.ok(page.slots.length > 0 && page.slots.every(s => s.source_system === "SCHED_1"));
    assert.equal(faults.callCount("SCHED_2"), 4);
  });
  await check("all relevant systems down: is_error naming systems, telling Claude not to invent slots", async () => {
    faults.clear();
    faults.set("SCHED_1", { kind: "status", status: 503, times: 100 });
    faults.set("SCHED_2", { kind: "status", status: 503, times: 100 });
    const r = await call(schedA, "scheduling_find_slots", { specialty: "cardiology", start_date: "2026-12-22", end_date: "2027-01-04" });
    assert.equal(r.isError, true);
    assert.match(r.text, /SCHED_1/);
    assert.match(r.text, /Do not invent slots/);
  });
  await check("a hung system times out and the retry succeeds", async () => {
    faults.clear();
    faults.set("SCHED_3", { kind: "hang", times: 1 });
    const r = await call(schedA, "scheduling_find_slots", { specialty: "orthopedics", start_date: "2026-12-22", end_date: "2027-01-04", response_format: "json" });
    assert.ok(!r.isError, r.text);
    assert.equal(faults.callCount("SCHED_3"), 2);
  });
  await check("invalid date range is rejected with guidance", async () => {
    const r = await call(schedA, "scheduling_find_slots", { specialty: "cardiology", start_date: "2027-01-10", end_date: "2027-01-01" });
    assert.equal(r.isError, true);
    assert.match(r.text, /before start_date/);
  });
  faults.clear();

  console.error("\nApproval-gated writes (FR-012 – FR-016, AC-014.x, AC-015.1, AC-016.1)");
  const slotsRes = await call(schedA, "scheduling_find_slots", { specialty: "cardiology", start_date: "2026-12-22", end_date: "2026-12-28", location: "north_campus", response_format: "json" });
  const slots = (slotsRes.structuredContent as { slots: Array<{ slot_id: string; source_system: string }> }).slots;
  const [slotA, slotB] = [slots[0]!, slots[1]!];
  const keyA = randomUUID();
  let proposalA = "";

  await check("proposing a booking creates a pending proposal and books nothing", async () => {
    const r = await call(careA, "care_propose_booking", { patient_id: "P-1001", slot_id: slotA.slot_id, source_system: slotA.source_system, rationale: "Cardiology follow-up within 7 days per discharge instructions.", idempotency_key: keyA });
    assert.ok(!r.isError, r.text);
    proposalA = (r.structuredContent as { proposal_id: string }).proposal_id;
    assert.equal((r.structuredContent as { status: string }).status, "pending");
    assert.match(r.text, /Nothing has been booked/);
    assert.equal(sched1.bookingCount(), 0);
  });
  await check("same idempotency key -> same proposal, no duplicate", async () => {
    const r = await call(careA, "care_propose_booking", { patient_id: "P-1001", slot_id: slotA.slot_id, source_system: slotA.source_system, rationale: "Cardiology follow-up within 7 days per discharge instructions.", idempotency_key: keyA });
    assert.equal((r.structuredContent as { proposal_id: string }).proposal_id, proposalA);
    assert.equal((r.structuredContent as { replayed: boolean }).replayed, true);
  });
  await check("same key for a different request -> conflict", async () => {
    const r = await call(careA, "care_propose_booking", { patient_id: "P-1001", slot_id: slotB.slot_id, source_system: slotB.source_system, rationale: "Cardiology follow-up within 7 days per discharge instructions.", idempotency_key: keyA });
    assert.equal(r.isError, true);
    assert.match(r.text, /idempotency_key was already used/);
  });
  await check("a coordinator cannot propose for a patient they cannot see (BR-003)", async () => {
    const r = await call(careB, "care_propose_booking", { patient_id: "P-1001", slot_id: slotB.slot_id, source_system: slotB.source_system, rationale: "Trying to book for someone else's patient here.", idempotency_key: randomUUID() });
    assert.equal(r.isError, true);
    assert.match(r.text, /do not have access/);
  });
  await check("there is no MCP tool that approves; a coordinator token cannot use the approval API", async () => {
    const { tools } = await careA.listTools();
    assert.ok(!tools.some(t => /approve|decide/.test(t.name)));
    const res = await http("care-actions", `/approvals/${proposalA}/decision`, { method: "POST", jwt: alice.care, body: JSON.stringify({ decision: "approve" }) });
    assert.equal(res.status, 403);
    assert.equal(sched1.bookingCount(), 0);
  });
  await check("approver approves -> executes once, audit records the approver", async () => {
    const res = await http("care-actions", `/approvals/${proposalA}/decision`, { method: "POST", jwt: carol.care, body: JSON.stringify({ decision: "approve", reason: "Appropriate" }) });
    assert.equal(res.status, 200);
    const body = (await res.json()) as { status: string; confirmation_id?: string };
    assert.equal(body.status, "executed");
    assert.ok(body.confirmation_id);
    assert.equal(sched1.bookingCount(), 1);
    const exec = rt.audits["care-actions"].query({ action: "execute.book" });
    assert.ok(exec.some(r => r.approver === "approver.carol" && r.user === "coord.alice" && r.status === "executed"));
    const status = await call(careA, "care_get_proposal", { proposal_id: proposalA });
    assert.match(status.text, /EXECUTED/);
  });
  await check("deciding an already-decided proposal -> 409", async () => {
    const res = await http("care-actions", `/approvals/${proposalA}/decision`, { method: "POST", jwt: carol.care, body: JSON.stringify({ decision: "approve" }) });
    assert.equal(res.status, 409);
  });
  await check("response lost after commit + retry -> exactly one booking", async () => {
    const r = await call(careA, "care_propose_booking", { patient_id: "P-1001", slot_id: slotB.slot_id, source_system: slotB.source_system, rationale: "Second cardiology slot to test idempotent execution.", idempotency_key: randomUUID() });
    const id = (r.structuredContent as { proposal_id: string }).proposal_id;
    faults.set("SCHED_1", { kind: "fail_after_commit", times: 1 });
    const before = sched1.bookingCount();
    const res = await http("care-actions", `/approvals/${id}/decision`, { method: "POST", jwt: carol.care, body: JSON.stringify({ decision: "approve" }) });
    const body = (await res.json()) as { status: string };
    assert.equal(body.status, "executed");
    assert.equal(sched1.bookingCount(), before + 1);
    faults.clear();
  });
  await check("rejection needs a reason; rejected proposal never executes and Claude sees the reason", async () => {
    const r = await call(careA, "care_propose_referral", { patient_id: "P-1001", service: "cardiac_rehab", rationale: "Discharge instructions call for outpatient cardiac rehab.", idempotency_key: randomUUID() });
    const id = (r.structuredContent as { proposal_id: string }).proposal_id;
    const noReason = await http("care-actions", `/approvals/${id}/decision`, { method: "POST", jwt: carol.care, body: JSON.stringify({ decision: "reject" }) });
    assert.equal(noReason.status, 400);
    const res = await http("care-actions", `/approvals/${id}/decision`, { method: "POST", jwt: carol.care, body: JSON.stringify({ decision: "reject", reason: "Patient already enrolled at another site" }) });
    assert.equal(res.status, 200);
    assert.equal(rt.systems.referrals.referralCount(), 0);
    const status = await call(careA, "care_get_proposal", { proposal_id: id });
    assert.match(status.text, /REJECTED/);
    assert.match(status.text, /already enrolled at another site/);
  });
  await check("self-approval is refused (APPROVAL_ALLOW_SELF=false)", async () => {
    const both = await token("approver.carol", "care-actions", "care.read care.propose care.approve");
    const careC = await connect("care-actions", both);
    const r = await call(careC, "care_propose_referral", { patient_id: "P-2002", service: "neurology", rationale: "Neurology review after TIA per discharge instructions.", idempotency_key: randomUUID() });
    const id = (r.structuredContent as { proposal_id: string }).proposal_id;
    const res = await http("care-actions", `/approvals/${id}/decision`, { method: "POST", jwt: both, body: JSON.stringify({ decision: "approve" }) });
    assert.equal(res.status, 403);
    await careC.close();
  });
  await check("a coordinator only sees their own proposals", async () => {
    const r = await call(careB, "care_get_proposal", { proposal_id: proposalA });
    assert.equal(r.isError, true);
  });

  console.error("\nAudit and secrets (FR-022, FR-030, FR-031, AC-022.1, AC-030.1)");
  await check("every audit record has user, action, timestamp and status; every execution has an approver; chains intact", async () => {
    for (const name of SERVER_NAMES) {
      const records = rt.audits[name].query({ limit: 1000 });
      assert.ok(records.length > 0, `${name} has no audit records`);
      for (const rec of records) assert.ok(rec.user && rec.action && rec.ts && rec.status, `incomplete record in ${name}`);
      assert.equal(rt.audits[name].verifyChain(), undefined, `${name} chain broken`);
    }
    assert.ok(rt.audits["care-actions"].query({ limit: 1000 }).filter(r => r.action.startsWith("execute.")).every(r => r.approver));
  });
  await check("audit API filters by patient and requires audit.read", async () => {
    const denied = await http("care-actions", "/audit?patient_id=P-1001", { jwt: alice.care });
    assert.equal(denied.status, 403);
    const res = await http("care-actions", "/audit?patient_id=P-1001", { jwt: carol.care });
    const body = (await res.json()) as { records: Array<{ patient_id?: string }>; chain_intact: boolean };
    assert.ok(body.records.length > 0 && body.records.every(r => r.patient_id === "P-1001"));
    assert.equal(body.chain_intact, true);
  });
  await check("no secret (downstream token or access token) appears in any tool output or audit log", async () => {
    const haystack = [...observedText, ...SERVER_NAMES.map(n => rt.audits[n].dump())].join("\n");
    const secrets = [...rt.vault.allIssuedTokensForSecretScan(), ...issuedJwts, SECRET];
    assert.ok(secrets.length > 5);
    for (const secret of secrets) assert.ok(!haystack.includes(secret), "secret found in output");
  });

  for (const c of [ehrA, schedA, careA, ehrB, careB]) await c.close();
} finally {
  for (const s of httpServers) s.close();
}

if (failures > 0) {
  console.error(`\n${failures} check(s) FAILED`);
  process.exit(1);
}
console.error("\nAll checks passed");
process.exit(0);
