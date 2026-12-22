/**
 * Domain vocabulary and the adapter interfaces each source system implements.
 * A new EHR or scheduling system is onboarded by writing one adapter (G-001, NFR-010);
 * the MCP servers and the coordinator app do not change.
 */
import type { DownstreamCredential, SystemId } from "../shared/vault.js";

export const EHR_IDS = ["EHR_A", "EHR_B"] as const;
export type EhrId = (typeof EHR_IDS)[number];

export const SCHEDULING_IDS = ["SCHED_1", "SCHED_2", "SCHED_3"] as const;
export type SchedulingId = (typeof SCHEDULING_IDS)[number];

export const SPECIALTIES = [
  "cardiology",
  "primary_care",
  "pulmonology",
  "endocrinology",
  "orthopedics",
  "physical_therapy",
  "neurology",
  "nephrology"
] as const;
export type Specialty = (typeof SPECIALTIES)[number];

export const LOCATIONS = ["north_campus", "south_campus", "downtown_clinic", "telehealth"] as const;
export type Location = (typeof LOCATIONS)[number];

export const APPOINTMENT_TYPES = ["follow_up", "new_patient", "telehealth"] as const;
export type AppointmentType = (typeof APPOINTMENT_TYPES)[number];

/** Services a referral can be sent to: every specialty plus post-acute programmes. */
export const REFERRAL_SERVICES = [...SPECIALTIES, "cardiac_rehab", "pulmonary_rehab", "home_health"] as const;
export type ReferralService = (typeof REFERRAL_SERVICES)[number];

export const PATIENT_ID_PATTERN = /^P-\d{4,10}$/;

/** What the source EHR returns. Deliberately richer than what the MCP server passes on. */
export interface RawEhrRecord {
  patient_id: string;
  name: string;
  date_of_birth: string;
  ssn: string;
  address: string;
  phone: string;
  insurance_member_id: string;
  medications: string[];
  admission_date: string;
  discharge_date: string;
  admission_reason: string;
  discharge_diagnoses: string[];
  follow_up_instructions: Array<{ kind: "appointment" | "referral"; service: ReferralService; within_days: number; note: string }>;
  primary_care_provider: string;
  attending_physician: string;
  discharge_notes: string;
}

export interface Slot {
  slot_id: string;
  source_system: SchedulingId;
  specialty: Specialty;
  provider: string;
  location: Location;
  start: string;
  end: string;
  appointment_type: AppointmentType;
}

export interface SlotQuery {
  specialty: Specialty;
  start_date: string;
  end_date: string;
  location?: Location;
  appointment_type?: AppointmentType;
}

export interface EhrSystem {
  readonly id: EhrId;
  /** Returns null when this EHR has no such patient. Throws SourceSystemError(403) when the user may not see them. */
  getRecord(patientId: string, credential: DownstreamCredential, signal: AbortSignal): Promise<RawEhrRecord | null>;
  /** Patients discharged on or after `sinceDate` that this user is allowed to see. */
  listDischarges(sinceDate: string, credential: DownstreamCredential, signal: AbortSignal): Promise<RawEhrRecord[]>;
}

export interface SchedulingSystem {
  readonly id: SchedulingId;
  readonly specialties: readonly Specialty[];
  searchSlots(query: SlotQuery, credential: DownstreamCredential, signal: AbortSignal): Promise<Slot[]>;
  getSlot(slotId: string, credential: DownstreamCredential, signal: AbortSignal): Promise<Slot | null>;
  /** Idempotent on `idempotency_key`: a repeat returns the original confirmation (FR-016). */
  book(
    request: { slot_id: string; patient_id: string; idempotency_key: string; note: string },
    credential: DownstreamCredential,
    signal: AbortSignal
  ): Promise<{ confirmation_id: string }>;
}

export interface ReferralSystem {
  readonly id: "REFERRALS";
  /** Idempotent on `idempotency_key`. */
  createReferral(
    request: { patient_id: string; service: ReferralService; urgency: "routine" | "urgent"; note: string; idempotency_key: string },
    credential: DownstreamCredential,
    signal: AbortSignal
  ): Promise<{ referral_id: string }>;
}

export interface SourceSystems {
  ehrs: readonly EhrSystem[];
  scheduling: readonly SchedulingSystem[];
  referrals: ReferralSystem;
}

export type { SystemId };
