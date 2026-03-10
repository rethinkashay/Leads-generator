/* ── API response types mirroring the backend Pydantic schemas ─────────── */

export type JobStatus = "pending" | "running" | "completed" | "failed";

export interface Job {
  id: string;
  prompt: string;
  status: JobStatus;
  total_leads: number;
  error_message: string | null;
  created_at: string;
  updated_at: string;
}

export interface Lead {
  id: string;
  job_id: string;
  business_name: string;
  location: string | null;
  phone: string | null;
  email: string | null;
  website: string | null;
  rating: number | null;
  detected_opportunity: string | null;
  created_at: string;
}

/* ── Request payloads ─────────────────────────────────────────────────── */

export interface JobCreatePayload {
  prompt: string;
}
