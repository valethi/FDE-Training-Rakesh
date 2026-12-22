/**
 * Scheduling MCP server (FR-009 – FR-011). Read-only.
 *
 *   Tool      scheduling_find_slots         merged availability across SCHED_1..3
 *   Resource  scheduling://catalog          specialties, locations, appointment types, and which system offers what
 */
import { McpServer } from "@modelcontextprotocol/server";
import * as z from "zod/v4";
import { SourceSystemError, ToolError } from "../shared/errors.js";
import { callSourceSystem, DEFAULT_RETRY_POLICY } from "../shared/resilience.js";
import { fitToLimit, ResponseFormat, runAudited, runTool, type RequestScope } from "../shared/tooling.js";
import type { Deps } from "../systems/patients.js";
import { APPOINTMENT_TYPES, LOCATIONS, SPECIALTIES, type SchedulingId, type Slot, type SlotQuery } from "../systems/types.js";

const SERVER_NAME = "scheduling-mcp-server";
const MAX_RANGE_DAYS = 62;
const IsoDate = z.string().regex(/^\d{4}-\d{2}-\d{2}$/, "Use YYYY-MM-DD");

export interface SlotSearchResult {
  slots: Slot[];
  systems_searched: SchedulingId[];
  unavailable_systems: Array<{ system: SchedulingId; reason: string }>;
}

/** Searches every scheduling system that offers the specialty, as the user, in parallel. */
export async function searchAllSystems(deps: Deps, userId: string, query: SlotQuery, signal: AbortSignal): Promise<SlotSearchResult> {
  const systems = deps.systems.scheduling.filter(s => s.specialties.includes(query.specialty));
  const results = await Promise.all(
    systems.map(async system => {
      try {
        const credential = await deps.vault.getCredential(userId, system.id, signal);
        const { value } = await callSourceSystem(system.id, s => system.searchSlots(query, credential, s), { signal, policy: deps.retryPolicy ?? DEFAULT_RETRY_POLICY });
        return { system: system.id, slots: value, error: undefined };
      } catch (error) {
        if (!(error instanceof SourceSystemError)) throw error;
        const reason = error.status === "timeout" ? "did not respond within 10 s (after retries)" : error.status === 403 ? "denied access for your account" : `error ${error.status} (after retries)`;
        return { system: system.id, slots: [] as Slot[], error: reason };
      }
    })
  );
  const unavailable = results.filter(r => r.error).map(r => ({ system: r.system, reason: r.error! }));
  if (systems.length > 0 && unavailable.length === systems.length) {
    throw new ToolError(
      "source_unavailable",
      `Every scheduling system that offers ${query.specialty} is unavailable: ${unavailable.map(u => `${u.system} ${u.reason}`).join("; ")}. Do not invent slots: tell the coordinator and suggest retrying in a few minutes.`
    );
  }
  const slots = results.flatMap(r => r.slots).sort((a, b) => a.start.localeCompare(b.start) || a.slot_id.localeCompare(b.slot_id));
  return { slots, systems_searched: systems.map(s => s.id), unavailable_systems: unavailable };
}

function daysBetween(a: string, b: string): number {
  return Math.round((Date.parse(`${b}T00:00:00Z`) - Date.parse(`${a}T00:00:00Z`)) / 86_400_000);
}

function formatSlot(s: Slot): string {
  const date = s.start.slice(0, 10);
  const from = s.start.slice(11, 16);
  const to = s.end.slice(11, 16);
  return `- ${date} ${from}–${to} · ${s.provider} · ${s.location} · ${s.appointment_type} · ${s.source_system} (slot_id: ${s.slot_id})`;
}

export function createSchedulingServer(scope: RequestScope, deps: Deps): McpServer {
  const server = new McpServer({ name: SERVER_NAME, version: "0.1.0" }, { instructions: "Read-only appointment availability across the network's three scheduling systems. Booking is not possible here: use care_propose_booking on the Care Actions server." });

  server.registerTool(
    "scheduling_find_slots",
    {
      title: "Find appointment slots",
      description: `Search open appointment slots for one specialty across all three scheduling systems (SCHED_1, SCHED_2, SCHED_3) and return one merged list sorted by start time. Read-only.

Use this when planning a follow-up appointment, e.g. "cardiology in the next 14 days" -> specialty="cardiology", start_date=tomorrow, end_date=+14 days.
Do NOT use it to book: it changes nothing. To book, pass the chosen slot_id and source_system to care_propose_booking.
Each slot has slot_id, source_system, provider, location, start, end and appointment_type (times are local, UTC-05:00).
If a system is down, results from the others are still returned and unavailable_systems names the gap: report it, never invent slots.`,
      inputSchema: z.strictObject({
        specialty: z.enum(SPECIALTIES).describe(`Clinical specialty. One of: ${SPECIALTIES.join(", ")}.`),
        start_date: IsoDate.describe("First day to search, YYYY-MM-DD (inclusive)."),
        end_date: IsoDate.describe(`Last day to search, YYYY-MM-DD (inclusive). At most ${MAX_RANGE_DAYS} days after start_date.`),
        location: z.enum(LOCATIONS).optional().describe(`Only this location. One of: ${LOCATIONS.join(", ")}. Omit for all.`),
        appointment_type: z.enum(APPOINTMENT_TYPES).optional().describe(`Only this appointment type. One of: ${APPOINTMENT_TYPES.join(", ")}. Omit for all.`),
        limit: z.number().int().min(1).max(50).default(20).describe("Maximum slots to return (1-50). Default 20."),
        offset: z.number().int().min(0).default(0).describe("Slots to skip, for pagination. Default 0."),
        response_format: z.enum(ResponseFormat).default(ResponseFormat.MARKDOWN).describe("'markdown' (default) for readable text, 'json' for structured data.")
      }),
      annotations: { readOnlyHint: true, destructiveHint: false, idempotentHint: true, openWorldHint: true }
    },
    async ({ specialty, start_date, end_date, location, appointment_type, limit, offset, response_format }, ctx) =>
      runTool(scope, { action: "scheduling_find_slots", inputs: { specialty, start_date, end_date, location, appointment_type, limit, offset } }, async () => {
        const span = daysBetween(start_date, end_date);
        if (Number.isNaN(span)) throw new ToolError("invalid_input", "start_date or end_date is not a real calendar date. Use YYYY-MM-DD.");
        if (span < 0) throw new ToolError("invalid_input", "end_date is before start_date. Swap them or widen the range.");
        if (span > MAX_RANGE_DAYS) throw new ToolError("invalid_input", `The date range is ${span} days; the maximum is ${MAX_RANGE_DAYS}. Narrow the range.`);

        const result = await searchAllSystems(deps, scope.principal.userId, { specialty, start_date, end_date, location, appointment_type }, ctx.mcpReq.signal);
        const pageItems = result.slots.slice(offset, offset + limit);
        const build = (items: Slot[]) => {
          const nextOffset = offset + items.length;
          const hasMore = result.slots.length > nextOffset;
          return {
            total: result.slots.length,
            count: items.length,
            offset,
            slots: items,
            systems_searched: result.systems_searched,
            unavailable_systems: result.unavailable_systems,
            has_more: hasMore,
            ...(hasMore ? { next_offset: nextOffset } : {})
          };
        };
        const render = (items: Slot[]) => {
          const page = build(items);
          if (response_format === ResponseFormat.JSON) return JSON.stringify(page, null, 2);
          const lines = [`# Open ${specialty} slots, ${start_date} to ${end_date}`, `Searched ${page.systems_searched.join(", ") || "no system (none offers this specialty)"}. Showing ${page.count} of ${page.total}.`, ""];
          if (items.length === 0) lines.push("No open slots match. Try a wider date range, another location, or drop the appointment_type filter.");
          lines.push(...items.map(formatSlot));
          if (page.unavailable_systems.length) lines.push("", `⚠ Not searched (unavailable): ${page.unavailable_systems.map(u => `${u.system} ${u.reason}`).join("; ")}. Tell the coordinator these results are incomplete.`);
          if (page.has_more) lines.push("", `More results: call again with offset=${page.next_offset}.`);
          return lines.join("\n");
        };
        const fitted = fitToLimit(pageItems, render);
        return {
          text: fitted.text,
          structured: response_format === ResponseFormat.JSON ? build(fitted.items) : undefined,
          summary: `returned ${fitted.items.length} of ${result.slots.length} slots${result.unavailable_systems.length ? `; unavailable: ${result.unavailable_systems.map(u => u.system).join(",")}` : ""}`
        };
      })
  );

  server.registerResource(
    "scheduling-catalog",
    "scheduling://catalog",
    {
      title: "Scheduling catalog",
      description: "Valid specialties, locations and appointment types, and which scheduling system offers each specialty. Contains no patient data.",
      mimeType: "application/json"
    },
    async uri =>
      runAudited(scope, { action: "resources/read:scheduling-catalog", inputs: {} }, async () => ({
        value: {
          contents: [
            {
              uri: uri.href,
              mimeType: "application/json",
              text: JSON.stringify(
                {
                  specialties: SPECIALTIES,
                  locations: LOCATIONS,
                  appointment_types: APPOINTMENT_TYPES,
                  systems: deps.systems.scheduling.map(s => ({ id: s.id, specialties: s.specialties })),
                  timezone: "UTC-05:00"
                },
                null,
                2
              )
            }
          ]
        },
        summary: "catalog returned"
      }))
  );

  return server;
}
