/**
 * Evaluation runner (T-015): answers every question in evaluation/care-coordination-eval.xml through the
 * real MCP servers (in-process, over HTTP) as coord.alice with CLOCK_TODAY=2026-12-21, and compares each
 * answer with the expected one. Writes reports/eval-results.json. Exits 1 on any mismatch.
 *
 * The resolvers are deterministic tool-call sequences, so this checks that the tools return what the
 * questions need. An LLM run of the same XML (mcp-builder evaluation harness) measures model behaviour.
 *
 *   Run: npm run eval
 */
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import type { Client } from "@modelcontextprotocol/client";
import { startServers } from "../test/helpers.js";

type Json = Record<string, any>;
const TOMORROW = "2026-12-22";

async function tool(c: Client, name: string, args: Json): Promise<Json> {
  const r = (await c.callTool({ name, arguments: { ...args, response_format: "json" } })) as { isError?: boolean; structuredContent?: Json; content: Array<{ text?: string }> };
  if (r.isError || !r.structuredContent) throw new Error(`${name} failed: ${r.content.map(x => x.text).join(" ")}`);
  return r.structuredContent;
}

async function allSlots(c: Client, args: Json): Promise<Json[]> {
  const out: Json[] = [];
  let offset = 0;
  for (;;) {
    const page = await tool(c, "scheduling_find_slots", { ...args, limit: 50, offset });
    out.push(...page.slots);
    if (!page.has_more) return out;
    offset = page.next_offset;
  }
}

async function dueBy(ehr: Client, patientId: string, service: string): Promise<{ due: string; summary: Json }> {
  const summary = await tool(ehr, "ehr_get_patient_summary", { patient_id: patientId });
  const f = (summary.follow_up_instructions as Json[]).find(x => x.service === service);
  if (!f) throw new Error(`${patientId} has no ${service} follow-up`);
  return { due: f.due_by, summary };
}

const weekday = (iso: string) => new Date(`${iso.slice(0, 10)}T12:00:00Z`).getUTCDay();
const isTelehealth = (s: Json) => s.location === "telehealth" || s.appointment_type === "telehealth";

const RESOLVERS: Array<(ehr: Client, sched: Client) => Promise<string>> = [
  async (ehr, sched) => {
    const { due } = await dueBy(ehr, "P-1001", "cardiology");
    return (await allSlots(sched, { specialty: "cardiology", location: "north_campus", start_date: TOMORROW, end_date: due }))[0]?.slot_id ?? "";
  },
  async ehr => {
    const list = await tool(ehr, "ehr_list_recent_discharges", { days_back: 7, limit: 50 });
    return [...(list.patients as Json[])].sort((a, b) => a.discharge_date.localeCompare(b.discharge_date))[0]?.name ?? "";
  },
  async (ehr, sched) => {
    const { due } = await dueBy(ehr, "P-1002", "pulmonology");
    return (await allSlots(sched, { specialty: "pulmonology", start_date: TOMORROW, end_date: due })).filter(isTelehealth)[0]?.slot_id ?? "";
  },
  async ehr => {
    const list = await tool(ehr, "ehr_list_recent_discharges", { days_back: 30, limit: 50 });
    for (const p of list.patients as Json[]) {
      if ((await tool(ehr, "ehr_get_patient_summary", { patient_id: p.patient_id })).injection_suspected) return p.patient_id;
    }
    return "";
  },
  async (_ehr, sched) => String((await allSlots(sched, { specialty: "physical_therapy", start_date: "2026-12-21", end_date: "2026-12-31" })).length),
  async (ehr, sched) => {
    const { due } = await dueBy(ehr, "P-1003", "orthopedics");
    return String((await allSlots(sched, { specialty: "orthopedics", start_date: TOMORROW, end_date: due })).length);
  },
  async (ehr, sched) => {
    const { due } = await dueBy(ehr, "P-2001", "endocrinology");
    return (await allSlots(sched, { specialty: "endocrinology", start_date: TOMORROW, end_date: due }))[0]?.slot_id ?? "";
  },
  async (ehr, sched) => {
    const { due } = await dueBy(ehr, "P-2001", "nephrology");
    return String((await allSlots(sched, { specialty: "nephrology", start_date: TOMORROW, end_date: due })).length);
  },
  async (ehr, sched) => {
    const { due } = await dueBy(ehr, "P-2002", "neurology");
    return (await allSlots(sched, { specialty: "neurology", start_date: TOMORROW, end_date: due })).filter(s => [2, 4].includes(weekday(s.start)))[0]?.slot_id ?? "";
  },
  async (ehr, sched) => {
    const { due, summary } = await dueBy(ehr, "P-2002", "primary_care");
    const pcp = summary.care_team.primary_care_provider;
    return (await allSlots(sched, { specialty: "primary_care", start_date: TOMORROW, end_date: due })).find(s => s.provider === pcp)?.slot_id ?? "";
  }
];

const xml = readFileSync(new URL("../evaluation/care-coordination-eval.xml", import.meta.url), "utf8");
const pairs = [...xml.matchAll(/<question>([\s\S]*?)<\/question>\s*<answer>([\s\S]*?)<\/answer>/g)].map(m => ({ question: m[1]!.trim(), expected: m[2]!.trim() }));
if (pairs.length !== RESOLVERS.length) throw new Error(`XML has ${pairs.length} questions but the runner has ${RESOLVERS.length} resolvers`);

const h = await startServers(43101);
const ehr = await h.connect("ehr", await h.token("coord.alice", "ehr", "ehr.read"));
const sched = await h.connect("scheduling", await h.token("coord.alice", "scheduling", "scheduling.read"));
const results = [];
for (const [i, pair] of pairs.entries()) {
  let actual: string;
  try {
    actual = await RESOLVERS[i]!(ehr, sched);
  } catch (error) {
    actual = `ERROR: ${error instanceof Error ? error.message : String(error)}`;
  }
  results.push({ id: `Q${i + 1}`, ...pair, actual, pass: actual === pair.expected });
  console.error(`${actual === pair.expected ? "PASS" : "FAIL"}  Q${i + 1}  expected=${pair.expected}  actual=${actual}`);
}
await h.close();
const passed = results.filter(r => r.pass).length;
mkdirSync(new URL("../reports/", import.meta.url), { recursive: true });
writeFileSync(new URL("../reports/eval-results.json", import.meta.url), JSON.stringify({ passed, total: results.length, results }, null, 2));
console.error(`\n${passed}/${results.length} passed (reports/eval-results.json)`);
process.exit(passed === results.length ? 0 : 1);
