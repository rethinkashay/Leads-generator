import type { Lead } from "./types";

/** Convert an array of leads into a CSV string and trigger a download. */
export function downloadLeadsCSV(leads: Lead[], filename = "leads.csv"): void {
  const headers = [
    "Business Name",
    "Location",
    "Phone",
    "Email",
    "Website",
    "Rating",
    "Detected Opportunity",
  ];

  const escape = (v: string | null | undefined): string => {
    if (v == null) return "";
    const s = String(v);
    if (s.includes(",") || s.includes('"') || s.includes("\n")) {
      return `"${s.replace(/"/g, '""')}"`;
    }
    return s;
  };

  const rows = leads.map((l) =>
    [
      l.business_name,
      l.location,
      l.phone,
      l.email,
      l.website,
      l.rating?.toString(),
      l.detected_opportunity,
    ]
      .map(escape)
      .join(",")
  );

  const csv = [headers.join(","), ...rows].join("\n");
  const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);

  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}
