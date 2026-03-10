"use client";

import { motion } from "framer-motion";
import {
  Download,
  Mail,
  Phone,
  Globe,
  Star,
  MapPin,
  AlertTriangle,
  Inbox,
} from "lucide-react";
import type { Lead } from "@/lib/types";
import { downloadLeadsCSV } from "@/lib/csv";

/* ── Sub-components ───────────────────────────────────────────────────── */

function RatingStars({ rating }: { rating: number }) {
  return (
    <div className="flex items-center gap-1">
      <Star className="h-3.5 w-3.5 fill-yellow-400 text-yellow-400" />
      <span className="text-sm tabular-nums text-white/70">
        {rating.toFixed(1)}
      </span>
    </div>
  );
}

function ContactCell({ email, phone }: { email: string | null; phone: string | null }) {
  if (!email && !phone) {
    return <span className="text-xs text-white/20">No contact</span>;
  }
  return (
    <div className="flex flex-col gap-1">
      {email && (
        <a
          href={`mailto:${email}`}
          className="flex items-center gap-1.5 text-xs text-violet-400 transition-colors hover:text-violet-300"
        >
          <Mail className="h-3 w-3 shrink-0" />
          <span className="truncate">{email}</span>
        </a>
      )}
      {phone && (
        <a
          href={`tel:${phone}`}
          className="flex items-center gap-1.5 text-xs text-white/50 transition-colors hover:text-white/70"
        >
          <Phone className="h-3 w-3 shrink-0" />
          <span>{phone}</span>
        </a>
      )}
    </div>
  );
}

function OpportunityBadges({ text }: { text: string }) {
  const items = text
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);

  return (
    <div className="flex flex-wrap gap-1.5">
      {items.map((item, i) => (
        <span
          key={i}
          className="inline-flex items-center gap-1 rounded-md bg-amber-400/10 px-2 py-0.5 text-[11px] font-medium text-amber-300 ring-1 ring-inset ring-amber-400/20"
        >
          <AlertTriangle className="h-2.5 w-2.5" />
          {item}
        </span>
      ))}
    </div>
  );
}

function Skeleton() {
  return (
    <div className="space-y-3 p-6">
      {Array.from({ length: 5 }).map((_, i) => (
        <div key={i} className="flex gap-4">
          <div className="skeleton h-5 w-1/4" />
          <div className="skeleton h-5 w-1/5" />
          <div className="skeleton h-5 w-1/4" />
          <div className="skeleton h-5 w-12" />
          <div className="skeleton h-5 flex-1" />
        </div>
      ))}
    </div>
  );
}

/* ── Empty state ──────────────────────────────────────────────────────── */

function EmptyState() {
  return (
    <div className="flex flex-col items-center justify-center gap-3 py-20 text-center">
      <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-white/5">
        <Inbox className="h-6 w-6 text-white/20" />
      </div>
      <p className="text-sm text-white/30">
        No leads yet. Submit a query above to get started.
      </p>
    </div>
  );
}

/* ── Main Table ───────────────────────────────────────────────────────── */

interface LeadTableProps {
  leads: Lead[];
  isLoading: boolean;
}

export default function LeadTable({ leads, isLoading }: LeadTableProps) {
  if (isLoading) return <Skeleton />;
  if (leads.length === 0) return <EmptyState />;

  return (
    <motion.section
      initial={{ opacity: 0, y: 16 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4 }}
      className="mx-auto w-full max-w-6xl px-4 pb-20"
    >
      {/* ── Toolbar ────────────────────────────────────────────── */}
      <div className="mb-4 flex items-center justify-between">
        <h2 className="text-sm font-semibold text-white/60">
          {leads.length} lead{leads.length !== 1 && "s"} found
        </h2>
        <button
          onClick={() => downloadLeadsCSV(leads)}
          className="flex items-center gap-2 rounded-xl border border-white/10 bg-white/5 px-4 py-2 text-xs font-medium text-white/60 transition-colors hover:bg-white/10 hover:text-white"
        >
          <Download className="h-3.5 w-3.5" />
          Export CSV
        </button>
      </div>

      {/* ── Table ──────────────────────────────────────────────── */}
      <div className="glass overflow-hidden rounded-2xl">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-white/5 text-xs uppercase tracking-wider text-white/30">
                <th className="px-5 py-3.5 font-medium">Business</th>
                <th className="px-5 py-3.5 font-medium">Location</th>
                <th className="px-5 py-3.5 font-medium">Contact</th>
                <th className="px-5 py-3.5 font-medium">Rating</th>
                <th className="px-5 py-3.5 font-medium">Detected Opportunity</th>
              </tr>
            </thead>
            <tbody>
              {leads.map((lead, idx) => (
                <motion.tr
                  key={lead.id}
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  transition={{ delay: idx * 0.03, duration: 0.25 }}
                  className="group border-b border-white/[0.03] transition-colors last:border-0 hover:bg-white/[0.03]"
                >
                  {/* Business Name */}
                  <td className="px-5 py-4">
                    <div className="flex items-center gap-2">
                      <span className="font-medium text-white">
                        {lead.business_name}
                      </span>
                      {lead.website && (
                        <a
                          href={lead.website}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="text-white/20 transition-colors hover:text-violet-400"
                        >
                          <Globe className="h-3.5 w-3.5" />
                        </a>
                      )}
                    </div>
                  </td>

                  {/* Location */}
                  <td className="px-5 py-4">
                    {lead.location ? (
                      <div className="flex items-center gap-1.5 text-white/50">
                        <MapPin className="h-3 w-3 shrink-0 text-white/25" />
                        <span className="truncate text-xs">{lead.location}</span>
                      </div>
                    ) : (
                      <span className="text-xs text-white/15">&mdash;</span>
                    )}
                  </td>

                  {/* Contact */}
                  <td className="px-5 py-4">
                    <ContactCell email={lead.email} phone={lead.phone} />
                  </td>

                  {/* Rating */}
                  <td className="px-5 py-4">
                    {lead.rating != null ? (
                      <RatingStars rating={lead.rating} />
                    ) : (
                      <span className="text-xs text-white/15">&mdash;</span>
                    )}
                  </td>

                  {/* Detected Opportunity */}
                  <td className="px-5 py-4">
                    {lead.detected_opportunity ? (
                      <OpportunityBadges text={lead.detected_opportunity} />
                    ) : (
                      <span className="text-xs text-white/15">None detected</span>
                    )}
                  </td>
                </motion.tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </motion.section>
  );
}
