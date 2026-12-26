"use client";

import { useEffect, type ReactNode } from "react";
import { X } from "lucide-react";

export function Modal({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  return (
    <div
      className="fixed inset-0 z-50 flex items-end justify-center bg-night-950/70 p-3 backdrop-blur-sm sm:items-center"
      onClick={onClose}
      role="presentation"
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label={title}
        onClick={(e) => e.stopPropagation()}
        className="glass scroll-thin max-h-[85vh] w-full max-w-md overflow-y-auto rounded-[28px] p-5"
      >
        <div className="mb-4 flex items-center justify-between gap-3">
          <h2 className="font-display text-2xl font-semibold text-frost-50">{title}</h2>
          <button type="button" onClick={onClose} aria-label="Close" className="btn-ghost focus-ring !p-2">
            <X size={16} />
          </button>
        </div>
        {children}
      </div>
    </div>
  );
}

export const inputClass =
  "focus-ring w-full rounded-2xl border border-white/15 bg-white/10 px-4 py-2.5 text-sm text-frost-50 placeholder:text-frost-300/60";
