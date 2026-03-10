"use client";

import { motion, AnimatePresence } from "framer-motion";
import { X, AlertTriangle, CheckCircle2, Info } from "lucide-react";
import { useState, useEffect, useCallback } from "react";

/* ── Types ────────────────────────────────────────────────────────────── */

export type ToastVariant = "success" | "error" | "info";

export interface ToastMessage {
  id: string;
  variant: ToastVariant;
  text: string;
}

const ICONS: Record<ToastVariant, React.ElementType> = {
  success: CheckCircle2,
  error: AlertTriangle,
  info: Info,
};

const COLORS: Record<ToastVariant, string> = {
  success: "border-emerald-500/30 text-emerald-300",
  error: "border-red-500/30 text-red-300",
  info: "border-violet-500/30 text-violet-300",
};

/* ── Toast container (render at page root) ────────────────────────────── */

let _pushToast: ((msg: Omit<ToastMessage, "id">) => void) | null = null;

/** Imperatively push a toast from anywhere. */
export function toast(variant: ToastVariant, text: string): void {
  _pushToast?.({ variant, text });
}

export function ToastProvider() {
  const [toasts, setToasts] = useState<ToastMessage[]>([]);

  const push = useCallback((msg: Omit<ToastMessage, "id">) => {
    const id = crypto.randomUUID();
    setToasts((prev) => [...prev, { ...msg, id }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 5000);
  }, []);

  useEffect(() => {
    _pushToast = push;
    return () => {
      _pushToast = null;
    };
  }, [push]);

  const dismiss = (id: string) =>
    setToasts((prev) => prev.filter((t) => t.id !== id));

  return (
    <div className="fixed right-4 bottom-4 z-50 flex flex-col gap-2">
      <AnimatePresence>
        {toasts.map((t) => {
          const Icon = ICONS[t.variant];
          return (
            <motion.div
              key={t.id}
              initial={{ opacity: 0, x: 40 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: 40 }}
              className={`glass flex items-center gap-3 rounded-xl px-4 py-3 shadow-lg ${COLORS[t.variant]}`}
            >
              <Icon className="h-4 w-4 shrink-0" />
              <span className="text-sm">{t.text}</span>
              <button
                onClick={() => dismiss(t.id)}
                className="ml-2 text-white/30 hover:text-white/60"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </motion.div>
          );
        })}
      </AnimatePresence>
    </div>
  );
}
