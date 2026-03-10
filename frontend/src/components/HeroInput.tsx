"use client";

import { useState, useRef } from "react";
import { motion } from "framer-motion";
import { Search, Sparkles, Loader2 } from "lucide-react";

interface HeroInputProps {
  onSubmit: (prompt: string) => void;
  isLoading: boolean;
}

const PLACEHOLDER_PROMPTS = [
  "Find 50 plumbers in Austin with no website",
  "Get me 100 dental clinics in Miami without online booking",
  "Search for 30 HVAC contractors in Denver with low ratings",
];

export default function HeroInput({ onSubmit, isLoading }: HeroInputProps) {
  const [value, setValue] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);

  const handleSubmit = () => {
    const trimmed = value.trim();
    if (!trimmed || isLoading) return;
    onSubmit(trimmed);
  };

  return (
    <section className="flex flex-col items-center justify-center gap-8 px-4 pt-24 pb-16">
      {/* ── Title ──────────────────────────────────────────────── */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5 }}
        className="flex flex-col items-center gap-3 text-center"
      >
        <div className="flex items-center gap-2 rounded-full border border-white/10 bg-white/5 px-3 py-1 text-xs font-medium text-white/50">
          <Sparkles className="h-3 w-3 text-accent" />
          AI-Powered Lead Intelligence
        </div>
        <h1 className="max-w-2xl text-4xl font-bold tracking-tight text-white sm:text-5xl">
          Discover your next
          <span className="bg-gradient-to-r from-violet-400 to-indigo-400 bg-clip-text text-transparent">
            {" "}business leads
          </span>
        </h1>
        <p className="max-w-lg text-base text-white/40">
          Describe who you&apos;re looking for in plain English. Our AI agent will
          search, scrape, and analyze thousands of businesses for you.
        </p>
      </motion.div>

      {/* ── Command Bar ───────────────────────────────────────── */}
      <motion.div
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5, delay: 0.15 }}
        className="glass glow-ring flex w-full max-w-2xl items-center gap-3 rounded-2xl px-5 py-4 transition-all"
      >
        <Search className="h-5 w-5 shrink-0 text-white/30" />
        <input
          ref={inputRef}
          type="text"
          value={value}
          onChange={(e) => setValue(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && handleSubmit()}
          placeholder={PLACEHOLDER_PROMPTS[0]}
          disabled={isLoading}
          className="flex-1 bg-transparent text-sm text-white placeholder-white/25 outline-none disabled:opacity-50"
        />
        <button
          onClick={handleSubmit}
          disabled={!value.trim() || isLoading}
          className="flex shrink-0 items-center gap-2 rounded-xl bg-accent px-4 py-2 text-sm font-semibold text-white transition-all hover:brightness-110 disabled:opacity-40 disabled:hover:brightness-100"
        >
          {isLoading ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : (
            <Sparkles className="h-4 w-4" />
          )}
          {isLoading ? "Running" : "Generate"}
        </button>
      </motion.div>

      {/* ── Suggestion pills ──────────────────────────────────── */}
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ delay: 0.3 }}
        className="flex flex-wrap justify-center gap-2"
      >
        {PLACEHOLDER_PROMPTS.map((p) => (
          <button
            key={p}
            onClick={() => {
              setValue(p);
              inputRef.current?.focus();
            }}
            className="rounded-lg border border-white/5 bg-white/[0.03] px-3 py-1.5 text-xs text-white/30 transition-colors hover:border-white/10 hover:text-white/50"
          >
            {p}
          </button>
        ))}
      </motion.div>
    </section>
  );
}
