/**
 * Patient look-up across EHR A and EHR B (FR-005, FR-007, FR-008).
 * Each EHR is asked with the user's own credential; the source EHR is named on every summary;
 * only minimum-necessary fields leave this module, and free text is sanitised and fenced.
 */
import type { AppConfig } from "../shared/config.js";
import { SourceSystemError, ToolError } from "../shared/errors.js";
import { callSourceSystem, DEFAULT_RETRY_POLICY, type RetryPolicy } from "../shared/resilience.js";
import { looksLikeInjection, sanitizeLabel, sanitizeText } from "../shared/sanitize.js";
import type { TokenVault } from "../shared/vault.js";
import type { EhrId, EhrSystem, RawEhrRecord, ReferralService, SourceSystems } from "./types.js";

export interface Deps {
  config: AppConfig;
  vault: TokenVault;
  systems: SourceSystems;
  retryPolicy?: RetryPolicy;
}

/** The minimum-necessary view of a discharge (open question Q-004 decides the final field list). */
export interface PatientSummary {
  patient_id: string;
  source_ehr: EhrId;
  name: string;
  admission_date: string;
  discharge_date: string;
  admission_reason: string;
  discharge_diagnoses: string[];
  follow_up_instructions: Array<{ kind: "appointment" | "referral"; service: ReferralService; within_days: number; due_by: string; note: string }>;
  care_team: { primary_care_provider: string; attending_physician: string };
  /** Free text from the EHR. Untrusted. */
  discharge_notes: string;
  untrusted_fields: string[];
  injection_suspected: boolean;
}

function addDays(isoDate: string, days: number): string {
  const d = new Date(`${isoDate}T12:00:00Z`);
  d.setUTCDate(d.getUTCDate() + days);
  return d.toISOString().slice(0, 10);
}

/** Drops SSN, address, phone, insurance and medication fields; cleans every string that came from the EHR. */
export function toSummary(raw: RawEhrRecord, ehr: EhrId): PatientSummary {
  const notes = sanitizeText(raw.discharge_notes);
  const followUps = raw.follow_up_instructions.map(f => ({
    kind: f.kind,
    service: f.service,
    within_days: f.within_days,
    due_by: addDays(raw.discharge_date, f.within_days),
    note: sanitizeText(f.note, 500)
  }));
  return {
    patient_id: raw.patient_id,
    source_ehr: ehr,
    name: sanitizeLabel(raw.name),
    admission_date: raw.admission_date,
    discharge_date: raw.discharge_date,
    admission_reason: sanitizeLabel(raw.admission_reason, 200),
    discharge_diagnoses: raw.discharge_diagnoses.map(d => sanitizeLabel(d, 200)),
    follow_up_instructions: followUps,
    care_team: { primary_care_provider: sanitizeLabel(raw.primary_care_provider), attending_physician: sanitizeLabel(raw.attending_physician) },
    discharge_notes: notes,
    untrusted_fields: ["discharge_notes", "follow_up_instructions[].note"],
    injection_suspected: looksLikeInjection(notes) || followUps.some(f => looksLikeInjection(f.note))
  };
}

type Lookup = { ehr: EhrSystem; outcome: "found"; record: RawEhrRecord } | { ehr: EhrSystem; outcome: "absent" } | { ehr: EhrSystem; outcome: "denied" } | { ehr: EhrSystem; outcome: "unavailable"; error: SourceSystemError };

/** Finds which EHR holds the patient, as the given user. */
export async function resolvePatient(deps: Deps, userId: string, patientId: string, signal: AbortSignal): Promise<PatientSummary> {
  const lookups: Lookup[] = await Promise.all(
    deps.systems.ehrs.map(async (ehr): Promise<Lookup> => {
      try {
        const credential = await deps.vault.getCredential(userId, ehr.id, signal);
        const { value } = await callSourceSystem(ehr.id, s => ehr.getRecord(patientId, credential, s), { signal, policy: deps.retryPolicy ?? DEFAULT_RETRY_POLICY });
        return value ? { ehr, outcome: "found", record: value } : { ehr, outcome: "absent" };
      } catch (error) {
        if (error instanceof SourceSystemError && error.status === 403) return { ehr, outcome: "denied" };
        if (error instanceof SourceSystemError) return { ehr, outcome: "unavailable", error };
        throw error;
      }
    })
  );

  const found = lookups.find((l): l is Extract<Lookup, { outcome: "found" }> => l.outcome === "found");
  if (found) return toSummary(found.record, found.ehr.id);
  if (lookups.some(l => l.outcome === "denied")) {
    throw new ToolError("access_denied", `You do not have access to patient ${patientId}. The assistant can only see patients your EHR role allows. This denial has been audit-logged.`);
  }
  const down = lookups.filter((l): l is Extract<Lookup, { outcome: "unavailable" }> => l.outcome === "unavailable");
  if (down.length > 0) {
    throw new ToolError(
      "source_unavailable",
      `Patient ${patientId} was not found in the EHRs that responded, and ${down.map(d => d.ehr.id).join(", ")} is unavailable, so the patient may be there. Tell the coordinator and retry in a few minutes; do not guess the summary.`
    );
  }
  throw new ToolError("not_found", `No patient ${patientId} exists in EHR A or EHR B. Check the ID (format P-1234), or use ehr_list_recent_discharges to find recently discharged patients.`);
}

export interface DischargeListing {
  patients: Array<{ patient_id: string; source_ehr: EhrId; name: string; discharge_date: string; admission_reason: string }>;
  unavailable_systems: EhrId[];
}

export async function listRecentDischarges(deps: Deps, userId: string, sinceDate: string, signal: AbortSignal): Promise<DischargeListing> {
  const results = await Promise.all(
    deps.systems.ehrs.map(async ehr => {
      try {
        const credential = await deps.vault.getCredential(userId, ehr.id, signal);
        const { value } = await callSourceSystem(ehr.id, s => ehr.listDischarges(sinceDate, credential, s), { signal, policy: deps.retryPolicy ?? DEFAULT_RETRY_POLICY });
        return { ehr: ehr.id, records: value };
      } catch (error) {
        if (error instanceof SourceSystemError) return { ehr: ehr.id, records: null };
        throw error;
      }
    })
  );
  const unavailable = results.filter(r => r.records === null).map(r => r.ehr);
  if (unavailable.length === results.length) {
    throw new ToolError("source_unavailable", `Both EHRs (${unavailable.join(", ")}) are unavailable right now. Tell the coordinator and retry in a few minutes.`);
  }
  const patients = results
    .flatMap(r => (r.records ?? []).map(rec => ({ patient_id: rec.patient_id, source_ehr: r.ehr, name: sanitizeLabel(rec.name), discharge_date: rec.discharge_date, admission_reason: sanitizeLabel(rec.admission_reason, 200) })))
    .sort((a, b) => b.discharge_date.localeCompare(a.discharge_date) || a.patient_id.localeCompare(b.patient_id));
  return { patients, unavailable_systems: unavailable };
}

export { addDays };
