import type { Job, JobCreatePayload, Lead } from "./types";

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api";

/* ── Generic fetcher ──────────────────────────────────────────────────── */

class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
    this.name = "ApiError";
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });

  if (!res.ok) {
    const body = await res.text().catch(() => "Unknown error");
    throw new ApiError(res.status, body);
  }

  return res.json() as Promise<T>;
}

/* ── Typed endpoints ──────────────────────────────────────────────────── */

export async function createJob(payload: JobCreatePayload): Promise<Job> {
  return request<Job>("/jobs", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function getJobStatus(jobId: string): Promise<Job> {
  return request<Job>(`/jobs/${jobId}`);
}

export async function getJobLeads(
  jobId: string,
  offset = 0,
  limit = 200
): Promise<Lead[]> {
  return request<Lead[]>(`/jobs/${jobId}/leads?offset=${offset}&limit=${limit}`);
}

export { ApiError };
