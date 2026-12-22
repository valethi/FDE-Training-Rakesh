/**
 * Contract tests (T-010): the six HTTP operations of docs/care-coordination-assistant/api/care-coordination-assistant-openapi.yaml.
 * Checks status codes, problem+json error bodies (AD-009) and success shapes.
 */
import { strict as assert } from "node:assert";
import { randomUUID } from "node:crypto";
import { request } from "node:http";
import { after, before, describe, it } from "node:test";
import { startServers, type Harness, type ServerName } from "./helpers.js";

let h: Harness;
before(async () => { h = await startServers(42101); });
after(async () => { await h.close(); });

const MCP_HEADERS = { "Content-Type": "application/json", Accept: "application/json, text/event-stream" };
const INIT = JSON.stringify({ jsonrpc: "2.0", id: 1, method: "initialize", params: { protocolVersion: "2025-06-18", capabilities: {}, clientInfo: { name: "contract", version: "1" } } });

async function problem(res: Response, status: number, code: string): Promise<Record<string, unknown>> {
  assert.equal(res.status, status);
  assert.match(res.headers.get("content-type") ?? "", /^application\/problem\+json/);
  const body = (await res.json()) as Record<string, unknown>;
  assert.equal(body.status, status);
  assert.equal(body.code, code);
  assert.equal(body.type, "about:blank");
  assert.equal(typeof body.title, "string");
  return body;
}

function authed(jwt: string, extra: Record<string, string> = {}): Record<string, string> {
  return { Authorization: `Bearer ${jwt}`, ...extra };
}

describe("getHealth", () => {
  it("is public on every server", async () => {
    for (const s of ["ehr", "scheduling", "care-actions"] as ServerName[]) {
      const res = await fetch(h.url(s, "/healthz"));
      assert.equal(res.status, 200);
      assert.deepEqual(await res.json(), { status: "ok" });
    }
  });
});

describe("postMcpMessage", () => {
  it("401 problem with a WWW-Authenticate challenge when the token is missing", async () => {
    const res = await fetch(h.url("ehr"), { method: "POST", headers: MCP_HEADERS, body: INIT });
    assert.match(res.headers.get("www-authenticate") ?? "", /resource_metadata=/);
    await problem(res, 401, "invalid_token");
  });

  it("401 problem for a token issued for another server", async () => {
    const jwt = await h.token("coord.alice", "scheduling", "ehr.read");
    await problem(await fetch(h.url("ehr"), { method: "POST", headers: authed(jwt, MCP_HEADERS), body: INIT }), 401, "invalid_token");
  });

  it("401 problem for an expired token", async () => {
    const jwt = await h.token("coord.alice", "ehr", "ehr.read", { expiresIn: Math.floor(Date.now() / 1000) - 60 });
    await problem(await fetch(h.url("ehr"), { method: "POST", headers: authed(jwt, MCP_HEADERS), body: INIT }), 401, "invalid_token");
  });

  it("403 problem when the base scope is missing", async () => {
    const jwt = await h.token("coord.alice", "care-actions", "audit.read");
    await problem(await fetch(h.url("care-actions"), { method: "POST", headers: authed(jwt, MCP_HEADERS), body: INIT }), 403, "insufficient_scope");
  });

  it("403 problem when the Host header is not allowed", async () => {
    const status = await new Promise<{ status: number; type: string; body: string }>((resolve, reject) => {
      const u = h.url("ehr");
      const req = request({ host: u.hostname, port: u.port, path: u.pathname, method: "POST", headers: { ...MCP_HEADERS, Host: "evil.example" } }, res => {
        let body = "";
        res.on("data", c => (body += c));
        res.on("end", () => resolve({ status: res.statusCode ?? 0, type: String(res.headers["content-type"]), body }));
      });
      req.on("error", reject);
      req.end(INIT);
    });
    assert.equal(status.status, 403);
    assert.match(status.type, /application\/problem\+json/);
    assert.equal(JSON.parse(status.body).code, "host_not_allowed");
  });

  it("200 JSON-RPC result for initialize with a valid token", async () => {
    const jwt = await h.token("coord.alice", "ehr", "ehr.read");
    const res = await fetch(h.url("ehr"), { method: "POST", headers: authed(jwt, MCP_HEADERS), body: INIT });
    assert.equal(res.status, 200);
    // 2025-era exchanges come back as a one-response SSE stream, 2026-07-28 ones as plain JSON (see the spec).
    const type = res.headers.get("content-type") ?? "";
    const raw = await res.text();
    const json = type.startsWith("text/event-stream") ? raw.split("\n").find(l => l.startsWith("data:"))!.slice(5) : raw;
    assert.match(type, /^(application\/json|text\/event-stream)/);
    const body = JSON.parse(json) as { jsonrpc: string; result: { serverInfo: { name: string } } };
    assert.equal(body.jsonrpc, "2.0");
    assert.equal(body.result.serverInfo.name, "ehr-mcp-server");
  });
});

describe("listApprovals / getApproval / decideApproval", () => {
  let approver: string;
  let proposalId: string;

  before(async () => {
    approver = await h.token("approver.carol", "care-actions", "care.read care.approve");
    const coord = await h.connect("care-actions", await h.token("coord.alice", "care-actions", "care.read care.propose"));
    const result = (await coord.callTool({ name: "care_propose_referral", arguments: { patient_id: "P-2002", service: "cardiac_rehab", rationale: "Discharge instructions call for cardiac rehab.", idempotency_key: randomUUID() } })) as { structuredContent: { proposal_id: string } };
    proposalId = result.structuredContent.proposal_id;
  });

  it("403 problem for a coordinator token without care.approve", async () => {
    const jwt = await h.token("coord.alice", "care-actions", "care.read care.propose");
    await problem(await fetch(h.url("care-actions", "/approvals"), { headers: authed(jwt) }), 403, "insufficient_scope");
  });

  it("200 lists pending proposals", async () => {
    const res = await fetch(h.url("care-actions", "/approvals?status=pending"), { headers: authed(approver) });
    assert.equal(res.status, 200);
    const body = (await res.json()) as { proposals: Array<Record<string, unknown>> };
    const p = body.proposals.find(x => x.proposal_id === proposalId);
    assert.ok(p);
    for (const k of ["kind", "status", "patient_id", "source_ehr", "rationale", "proposed_by", "proposed_at", "idempotency_key", "service", "urgency"]) assert.ok(k in p, k);
  });

  it("400 problem for an invalid status filter", async () => {
    await problem(await fetch(h.url("care-actions", "/approvals?status=maybe"), { headers: authed(approver) }), 400, "invalid_input");
  });

  it("200 gets one proposal, 404 problem for an unknown one", async () => {
    const ok = await fetch(h.url("care-actions", `/approvals/${proposalId}`), { headers: authed(approver) });
    assert.equal(ok.status, 200);
    assert.equal(((await ok.json()) as { proposal_id: string }).proposal_id, proposalId);
    await problem(await fetch(h.url("care-actions", "/approvals/PR-00000000"), { headers: authed(approver) }), 404, "not_found");
  });

  it("400 problem for a bad decision body", async () => {
    await problem(await fetch(h.url("care-actions", `/approvals/${proposalId}/decision`), { method: "POST", headers: authed(approver, { "Content-Type": "application/json" }), body: JSON.stringify({ decision: "maybe" }) }), 400, "invalid_input");
  });

  it("403 problem when the proposer tries to decide", async () => {
    const self = await h.token("coord.alice", "care-actions", "care.read care.approve");
    await problem(await fetch(h.url("care-actions", `/approvals/${proposalId}/decision`), { method: "POST", headers: authed(self, { "Content-Type": "application/json" }), body: JSON.stringify({ decision: "approve" }) }), 403, "access_denied");
  });

  it("200 approve executes once; deciding again is a 409 problem", async () => {
    const res = await fetch(h.url("care-actions", `/approvals/${proposalId}/decision`), { method: "POST", headers: authed(approver, { "Content-Type": "application/json" }), body: JSON.stringify({ decision: "approve" }) });
    assert.equal(res.status, 200);
    const p = (await res.json()) as { status: string; approver: string; referral_id?: string };
    assert.equal(p.status, "executed");
    assert.equal(p.approver, "approver.carol");
    assert.ok(p.referral_id);
    await problem(await fetch(h.url("care-actions", `/approvals/${proposalId}/decision`), { method: "POST", headers: authed(approver, { "Content-Type": "application/json" }), body: JSON.stringify({ decision: "reject", reason: "changed my mind" }) }), 409, "conflict");
  });
});

describe("queryAudit", () => {
  it("403 problem without audit.read", async () => {
    const jwt = await h.token("coord.alice", "care-actions", "care.read");
    await problem(await fetch(h.url("care-actions", "/audit"), { headers: authed(jwt) }), 403, "insufficient_scope");
  });

  it("400 problem for an invalid limit", async () => {
    const jwt = await h.token("auditor.dan", "care-actions", "care.read audit.read");
    await problem(await fetch(h.url("care-actions", "/audit?limit=0"), { headers: authed(jwt) }), 400, "invalid_input");
  });

  it("200 returns records and chain integrity", async () => {
    const jwt = await h.token("auditor.dan", "care-actions", "care.read audit.read");
    const res = await fetch(h.url("care-actions", "/audit?action=execute.refer"), { headers: authed(jwt) });
    assert.equal(res.status, 200);
    const body = (await res.json()) as { records: Array<Record<string, unknown>>; chain_intact: boolean };
    assert.equal(body.chain_intact, true);
    assert.ok(body.records.length >= 1);
    for (const k of ["id", "ts", "server", "user", "action", "status", "prev_hash", "hash"]) assert.ok(k in body.records[0]!, k);
    assert.equal(body.records[0]!.approver, "approver.carol");
  });
});
