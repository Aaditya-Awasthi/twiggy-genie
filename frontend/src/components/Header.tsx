"use client";

import { Heart, LogOut, Plus, Users, Wallet } from "lucide-react";
import { rupees, seasonLabel } from "@/lib/format";
import type { Profile } from "@/lib/types";
import { SnowGlobe } from "./Logo";

export function Header({
  profile,
  busy,
  onNewChat,
  onSignOut,
  onMemory,
  onGroup,
}: {
  profile: Profile;
  busy: boolean;
  onNewChat: () => void;
  onSignOut: () => void;
  onMemory: () => void;
  onGroup: () => void;
}) {
  return (
    <header className="relative z-20 flex items-center gap-3 px-4 pb-2 pt-[60px] sm:px-6">
      <SnowGlobe size={40} />
      <div className="min-w-0">
        <h1 className="font-display text-xl font-semibold leading-none text-frost-50 sm:text-2xl">
          Twiggy <span className="text-gold-grad italic">Genie</span>
        </h1>
        <p className="mt-1 text-[11px] font-bold uppercase tracking-[0.2em] text-frost-300/80">{seasonLabel()}</p>
      </div>

      <div className="ml-auto hidden items-center gap-1.5 md:flex">
        <span className="chip capitalize">{profile.diet === "nonveg" ? "non-veg" : profile.diet}</span>
        <span className="chip">{profile.city}</span>
        <span className="chip">
          <Wallet size={12} /> {rupees(profile.budget)}
        </span>
        {profile.allergens.length > 0 && (
          <span className="chip border-berry-500/40 text-berry-400">
            no {profile.allergens.map((a) => a.replace("_", " ")).join(", ")}
          </span>
        )}
      </div>

      <div className="ml-auto flex items-center gap-1.5 md:ml-2">
        <button type="button" onClick={onGroup} aria-label="Group order" title="Group order" className="btn-ghost focus-ring !px-3 !py-1.5 text-xs">
          <Users size={14} /> <span className="hidden lg:inline">Group</span>
        </button>
        <button type="button" onClick={onMemory} aria-label="What Genie remembers" title="What Genie remembers" className="btn-ghost focus-ring !px-3 !py-1.5 text-xs">
          <Heart size={14} /> <span className="hidden lg:inline">Memory</span>
        </button>
        <button type="button" onClick={onNewChat} disabled={busy} className="btn-ghost focus-ring !px-3 !py-1.5 text-xs">
          <Plus size={14} /> <span className="hidden sm:inline">New chat</span>
        </button>
        <button
          type="button"
          onClick={onSignOut}
          aria-label="Change profile"
          title="Change profile"
          className="btn-ghost focus-ring !px-3 !py-1.5 text-xs"
        >
          <LogOut size={14} />
        </button>
      </div>
    </header>
  );
}
