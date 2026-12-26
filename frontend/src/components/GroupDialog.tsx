"use client";

import { useCallback, useEffect, useState } from "react";
import { Check, Copy, Loader2, ShoppingBag, Users } from "lucide-react";
import { api } from "@/lib/api";
import { rupees } from "@/lib/format";
import type { GroupView } from "@/lib/types";
import { Modal } from "./Modal";

const KEY = "twiggy.genie.group.v1";

function savedCode(): string | null {
  try {
    return window.localStorage.getItem(KEY);
  } catch {
    return null;
  }
}

function saveCode(code: string | null) {
  try {
    if (code) window.localStorage.setItem(KEY, code);
    else window.localStorage.removeItem(KEY);
  } catch {
    /* ignore */
  }
}

export function GroupDialog({
  token,
  onClose,
  onCheckedOut,
}: {
  token: string;
  onClose: () => void;
  onCheckedOut: () => void;
}) {
  const [code, setCode] = useState<string | null>(null);
  const [view, setView] = useState<GroupView | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [copied, setCopied] = useState(false);

  const refresh = useCallback((c: string) => {
    api
      .group(c)
      .then((v) => {
        setView(v);
        if (v.closed) saveCode(null);
      })
      .catch(() => {
        saveCode(null);
        setCode(null);
      });
  }, []);

  useEffect(() => {
    const existing = savedCode();
    if (existing) setCode(existing);
  }, []);

  useEffect(() => {
    if (!code) return;
    refresh(code);
    const timer = window.setInterval(() => !document.hidden && refresh(code), 4000);
    return () => window.clearInterval(timer);
  }, [code, refresh]);

  const start = async () => {
    setBusy(true);
    setError(null);
    try {
      const g = await api.createGroup(token);
      saveCode(g.code);
      setCode(g.code);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not start a group order.");
    } finally {
      setBusy(false);
    }
  };

  const link = code ? `${window.location.origin}/g/${code}` : "";

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(link);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      /* the link is shown, people can copy it by hand */
    }
  };

  const checkout = async () => {
    if (!code) return;
    setBusy(true);
    setError(null);
    try {
      await api.checkoutGroup(token, code);
      saveCode(null);
      onCheckedOut();
      onClose();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not build the cart.");
      setBusy(false);
    }
  };

  return (
    <Modal title="Group order" onClose={onClose}>
      {!code || !view ? (
        <>
          <p className="mb-4 text-sm text-frost-200">
            Share a link. Friends pick their own dishes, no account needed. Everything they can pick already fits
            your diet and allergies.
          </p>
          <button type="button" onClick={start} disabled={busy} className="btn-gold focus-ring w-full">
            {busy ? <Loader2 size={16} className="animate-spin" /> : <Users size={16} />} Start a group order
          </button>
        </>
      ) : (
        <>
          <div className="glass-soft flex items-center gap-2 rounded-2xl px-3 py-2 text-sm">
            <span className="min-w-0 flex-1 truncate text-frost-100">{link}</span>
            <button type="button" onClick={copy} className="btn-ghost focus-ring !px-3 !py-1.5 text-xs">
              {copied ? <Check size={14} /> : <Copy size={14} />} {copied ? "Copied" : "Copy"}
            </button>
          </div>
          <p className="mt-3 text-xs font-bold uppercase tracking-[0.16em] text-frost-300">
            {view.restaurant ? `From ${view.restaurant.name}` : "Waiting for the first dish"}
          </p>
          <ul className="mt-2 space-y-1.5">
            {view.items.map((i) => (
              <li key={i.id} className="flex justify-between gap-3 text-sm text-frost-50">
                <span className="min-w-0 break-words">
                  <b>{i.guest_name}</b>: {i.quantity} × {i.dish_name}
                </span>
                <span className="shrink-0 text-frost-200">{rupees(i.line_total)}</span>
              </li>
            ))}
          </ul>
          <div className="mt-3 flex justify-between border-t border-white/10 pt-3 font-display text-lg text-gold-300">
            <span>Total</span>
            <span>{rupees(view.total)}</span>
          </div>
          <button
            type="button"
            onClick={checkout}
            disabled={busy || view.items.length === 0}
            className="btn-gold focus-ring mt-4 w-full"
          >
            {busy ? <Loader2 size={16} className="animate-spin" /> : <ShoppingBag size={16} />} Everyone's in: build my cart
          </button>
        </>
      )}
      {error && <p className="mt-2 text-sm text-berry-400">{error}</p>}
    </Modal>
  );
}
