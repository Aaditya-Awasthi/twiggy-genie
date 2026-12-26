"use client";

import { useCallback, useEffect, useState } from "react";
import { Heart, Loader2, Plus, Trash2 } from "lucide-react";
import { api } from "@/lib/api";
import type { Memories } from "@/lib/types";
import { Modal, inputClass } from "./Modal";

export function MemoryDialog({ token, onClose }: { token: string; onClose: () => void }) {
  const [data, setData] = useState<Memories | null>(null);
  const [text, setText] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const load = useCallback(() => {
    api
      .memories(token)
      .then(setData)
      .catch((e) => setError(e instanceof Error ? e.message : "Could not load."));
  }, [token]);
  useEffect(load, [load]);

  const add = async () => {
    if (text.trim().length < 3) return;
    setSaving(true);
    setError(null);
    try {
      await api.addMemory(token, text.trim());
      setText("");
      load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not save.");
    } finally {
      setSaving(false);
    }
  };

  const forget = async (id: string) => {
    await api.forgetMemory(token, id).catch(() => undefined);
    load();
  };

  return (
    <Modal title="What Genie remembers" onClose={onClose}>
      <p className="mb-3 text-sm text-frost-200">
        Tastes Genie uses to pick for you. Tell it in chat ("remember I like extra spicy") or add one here. Your
        diet and allergies always come first.
      </p>
      {!data && !error && <Loader2 className="animate-spin text-gold-300" size={18} />}
      <ul className="space-y-2">
        {data?.memories.map((m) => (
          <li key={m.id} className="glass-soft flex items-center gap-2 rounded-2xl px-3 py-2 text-sm text-frost-50">
            <Heart size={14} className="shrink-0 text-berry-400" />
            <span className="min-w-0 flex-1 break-words">{m.text}</span>
            <button type="button" onClick={() => forget(m.id)} aria-label={`Forget ${m.text}`} className="focus-ring rounded-full p-1.5 text-frost-300 hover:text-berry-400">
              <Trash2 size={14} />
            </button>
          </li>
        ))}
        {data && data.memories.length === 0 && <li className="text-sm text-frost-300">Nothing yet.</li>}
      </ul>
      {data && data.favourites.length > 0 && (
        <p className="mt-3 text-sm text-frost-200">
          <span className="font-bold text-gold-300">You order most:</span> {data.favourites.join(", ")}
        </p>
      )}
      <form
        className="mt-4 flex gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          void add();
        }}
      >
        <input
          value={text}
          onChange={(e) => setText(e.target.value)}
          maxLength={160}
          placeholder="e.g. likes extra spicy food"
          aria-label="Something to remember"
          className={inputClass}
        />
        <button type="submit" disabled={saving || text.trim().length < 3} className="btn-gold focus-ring !px-4">
          <Plus size={16} />
        </button>
      </form>
      {error && <p className="mt-2 text-sm text-berry-400">{error}</p>}
    </Modal>
  );
}
