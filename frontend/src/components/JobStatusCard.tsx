"use client";

import { motion, AnimatePresence } from "framer-motion";
import {
  Clock,
  Loader2,
  CheckCircle2,
  XCircle,
  Activity,
} from "lucide-react";
import type { Job, JobStatus } from "@/lib/types";

interface JobStatusCardProps {
  job: Job;
}

/* ── Status config ────────────────────────────────────────────────────── */

const STATUS_CONFIG: Record<
  JobStatus,
  {
    icon: React.ElementType;
    label: string;
    color: string;
    bg: string;
    border: string;
  }
> = {
  pending: {
    icon: Clock,
    label: "Queued",
    color: "text-yellow-400",
    bg: "bg-yellow-400/10",
    border: "border-yellow-400/20",
  },
  running: {
    icon: Loader2,
    label: "Searching & Analyzing",
    color: "text-violet-400",
    bg: "bg-violet-400/10",
    border: "border-violet-400/20",
  },
  completed: {
    icon: CheckCircle2,
    label: "Completed",
    color: "text-emerald-400",
    bg: "bg-emerald-400/10",
    border: "border-emerald-400/20",
  },
  failed: {
    icon: XCircle,
    label: "Failed",
    color: "text-red-400",
    bg: "bg-red-400/10",
    border: "border-red-400/20",
  },
};

/* ── Progress bar ─────────────────────────────────────────────────────── */

function ProgressBar({ status }: { status: JobStatus }) {
  const widths: Record<JobStatus, string> = {
    pending: "15%",
    running: "65%",
    completed: "100%",
    failed: "100%",
  };

  const colors: Record<JobStatus, string> = {
    pending: "bg-yellow-500",
    running: "bg-violet-500",
    completed: "bg-emerald-500",
    failed: "bg-red-500",
  };

  return (
    <div className="h-1 w-full overflow-hidden rounded-full bg-white/5">
      <motion.div
        className={`h-full rounded-full ${colors[status]}`}
        initial={{ width: 0 }}
        animate={{ width: widths[status] }}
        transition={{ duration: 0.8, ease: "easeInOut" }}
      />
    </div>
  );
}

/* ── Component ────────────────────────────────────────────────────────── */

export default function JobStatusCard({ job }: JobStatusCardProps) {
  const cfg = STATUS_CONFIG[job.status];
  const Icon = cfg.icon;

  return (
    <AnimatePresence mode="wait">
      <motion.div
        key={job.status}
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        exit={{ opacity: 0, y: -8 }}
        transition={{ duration: 0.3 }}
        className={`glass mx-auto w-full max-w-2xl rounded-2xl p-5 ${cfg.border}`}
      >
        <div className="flex items-start justify-between gap-4">
          {/* Left: status + prompt */}
          <div className="flex min-w-0 items-start gap-3">
            <div
              className={`relative mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-xl ${cfg.bg}`}
            >
              <Icon
                className={`h-4 w-4 ${cfg.color} ${
                  job.status === "running" ? "animate-spin" : ""
                }`}
              />
              {job.status === "running" && (
                <span
                  className={`pulse-ring absolute inset-0 rounded-xl ${cfg.color}`}
                />
              )}
            </div>
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <span className={`text-sm font-semibold ${cfg.color}`}>
                  {cfg.label}
                </span>
                {job.status === "running" && (
                  <Activity className="h-3 w-3 text-violet-400/60" />
                )}
              </div>
              <p className="mt-0.5 truncate text-xs text-white/30">
                {job.prompt}
              </p>
            </div>
          </div>

          {/* Right: lead counter */}
          <div className="shrink-0 text-right">
            <div className="text-2xl font-bold tabular-nums text-white">
              {job.total_leads}
            </div>
            <div className="text-xs text-white/30">leads found</div>
          </div>
        </div>

        {/* Progress bar */}
        <div className="mt-4">
          <ProgressBar status={job.status} />
        </div>

        {/* Error message */}
        {job.status === "failed" && job.error_message && (
          <p className="mt-3 rounded-lg bg-red-500/10 px-3 py-2 text-xs text-red-300">
            {job.error_message}
          </p>
        )}
      </motion.div>
    </AnimatePresence>
  );
}
