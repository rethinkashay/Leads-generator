"use client";

import { useState, useEffect, useRef, useCallback } from "react";
import HeroInput from "@/components/HeroInput";
import JobStatusCard from "@/components/JobStatusCard";
import LeadTable from "@/components/LeadTable";
import { ToastProvider, toast } from "@/components/Toast";
import { createJob, getJobStatus, getJobLeads } from "@/lib/api";
import type { Job, Lead } from "@/lib/types";

const POLL_INTERVAL_MS = 2000;

export default function DashboardPage() {
  /* ── State ────────────────────────────────────────────────────────── */
  const [job, setJob] = useState<Job | null>(null);
  const [leads, setLeads] = useState<Lead[]>([]);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isLoadingLeads, setIsLoadingLeads] = useState(false);
  const pollerRef = useRef<ReturnType<typeof setInterval> | null>(null);

  /* ── Polling ──────────────────────────────────────────────────────── */

  const stopPolling = useCallback(() => {
    if (pollerRef.current) {
      clearInterval(pollerRef.current);
      pollerRef.current = null;
    }
  }, []);

  const fetchLeads = useCallback(async (jobId: string) => {
    setIsLoadingLeads(true);
    try {
      const data = await getJobLeads(jobId);
      setLeads(data);
    } catch {
      toast("error", "Failed to fetch leads");
    } finally {
      setIsLoadingLeads(false);
    }
  }, []);

  const startPolling = useCallback(
    (jobId: string) => {
      stopPolling();

      pollerRef.current = setInterval(async () => {
        try {
          const updated = await getJobStatus(jobId);
          setJob(updated);

          // Live-refresh lead count while running
          if (updated.total_leads > 0) {
            fetchLeads(jobId);
          }

          // Terminal state — stop polling, do final fetch
          if (updated.status === "completed" || updated.status === "failed") {
            stopPolling();
            await fetchLeads(jobId);

            if (updated.status === "completed") {
              toast("success", `Done! ${updated.total_leads} leads found.`);
            } else {
              toast("error", updated.error_message ?? "Job failed.");
            }
          }
        } catch {
          toast("error", "Lost connection to server");
          stopPolling();
        }
      }, POLL_INTERVAL_MS);
    },
    [stopPolling, fetchLeads]
  );

  // Cleanup on unmount
  useEffect(() => stopPolling, [stopPolling]);

  /* ── Submit handler ───────────────────────────────────────────────── */

  const handleSubmit = async (prompt: string) => {
    setIsSubmitting(true);
    setLeads([]);
    setJob(null);

    try {
      const newJob = await createJob({ prompt });
      setJob(newJob);
      toast("info", "Job started — scanning the web...");
      startPolling(newJob.id);
    } catch {
      toast("error", "Failed to create job. Is the backend running?");
    } finally {
      setIsSubmitting(false);
    }
  };

  /* ── Derived state ────────────────────────────────────────────────── */

  const isRunning = job?.status === "pending" || job?.status === "running";
  const showTable = leads.length > 0 || (job?.status === "completed" && !isLoadingLeads);

  /* ── Render ───────────────────────────────────────────────────────── */

  return (
    <>
      <main className="mx-auto max-w-7xl">
        {/* Hero input */}
        <HeroInput onSubmit={handleSubmit} isLoading={isSubmitting || isRunning} />

        {/* Job status card */}
        {job && (
          <div className="px-4 pb-10">
            <JobStatusCard job={job} />
          </div>
        )}

        {/* Lead data table */}
        {showTable && <LeadTable leads={leads} isLoading={isLoadingLeads} />}
      </main>

      {/* Toast notifications */}
      <ToastProvider />
    </>
  );
}
