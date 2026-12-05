import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import { LayoutGrid, Lock, Network, Search, Sparkles } from "lucide-react";

import { apiFetch } from "@/lib/apiClient";
import type { PaginatedResponse, TrackSummary } from "@/lib/types";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Skeleton } from "@/components/ui/Modal";

const FAMILIES = ["ALL", "LANGUAGE", "DATABASE", "FRONTEND", "FRAMEWORK", "STACK"] as const;

export function TracksPage() {
  const [tracks, setTracks] = useState<TrackSummary[]>([]);
  const [family, setFamily] = useState<(typeof FAMILIES)[number]>("ALL");
  const [search, setSearch] = useState("");
  const [viewMode, setViewMode] = useState<"TREE" | "GRID">("TREE");
  const [hoveredSlug, setHoveredSlug] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    (async () => {
      setLoading(true);
      try {
        const params = new URLSearchParams({ page_size: "50" });
        if (family !== "ALL") params.set("family", family);
        if (search.trim()) params.set("search", search.trim());
        const res = await apiFetch<PaginatedResponse<TrackSummary>>(`/tracks?${params.toString()}`);
        if (active) setTracks(res.results);
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, [family, search]);

  const hoveredTrack = useMemo(
    () => tracks.find((t) => t.slug === hoveredSlug) ?? null,
    [tracks, hoveredSlug]
  );

  // Organize into 3 Skill Tree Tiers for Visual Tech Graph
  const tier1 = useMemo(
    () => tracks.filter((t) => t.family === "LANGUAGE" || t.family === "DATABASE" || t.family === "FRONTEND"),
    [tracks]
  );
  const tier2 = useMemo(() => tracks.filter((t) => t.family === "FRAMEWORK"), [tracks]);
  const tier3 = useMemo(() => tracks.filter((t) => t.family === "STACK"), [tracks]);

  const renderSkillNode = (track: TrackSummary) => {
    const pct =
      track.total_levels > 0 ? Math.round((track.completed_levels / track.total_levels) * 100) : 0;
    const isPrereqHighlighted =
      hoveredTrack?.prerequisites?.includes(track.slug) ||
      hoveredTrack?.slug === track.slug ||
      track.prerequisites?.includes(hoveredSlug || "");

    const ringClass = !track.unlocked
      ? "border-borderDefault text-txt-muted bg-codeBg opacity-65"
      : pct >= 75
        ? "border-status-pass text-status-pass bg-emerald-500/10 shadow-glowPass"
        : pct > 0
          ? "border-accent text-accent bg-accent-soft shadow-glowCyan"
          : track.family === "STACK"
            ? "border-accent-violet text-accent-neon bg-accent-violetSoft shadow-glowViolet"
            : "border-accent-blue text-accent-blue bg-blue-500/10";

    return (
      <Link
        key={track.slug}
        to={`/tracks/${track.slug}`}
        onMouseEnter={() => setHoveredSlug(track.slug)}
        onMouseLeave={() => setHoveredSlug(null)}
        className={`group flex flex-col items-center gap-2 rounded-md border p-3 transition-all ${
          isPrereqHighlighted
            ? "border-accent bg-elevated scale-105 shadow-glowCyan"
            : "border-transparent hover:border-borderDefault hover:bg-surface/60"
        }`}
      >
        <div
          className={`relative flex h-20 w-20 flex-col items-center justify-center rounded-full border-2 transition-transform group-hover:scale-105 ${ringClass}`}
        >
          {!track.unlocked ? (
            <Lock className="h-5 w-5" />
          ) : (
            <span className="font-display text-lg font-bold tabular-nums">{pct}%</span>
          )}
          <span className="font-mono text-[9px] text-txt-muted">
            {track.completed_levels}/{track.total_levels}
          </span>
        </div>
        <div className="text-center">
          <p className="font-display text-xs font-bold uppercase tracking-wide text-txt-primary group-hover:text-accent">
            {track.name}
          </p>
          <span className="font-mono text-[10px] text-txt-muted">{track.family}</span>
        </div>
      </Link>
    );
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <span className="font-mono text-[11px] uppercase tracking-widest text-accent">
            // YOUR TECH TREE
          </span>
          <h1 className="mt-1 font-display text-2xl font-bold uppercase tracking-wide sm:text-3xl">
            Skill Graph & Track Arsenal
          </h1>
        </div>

        {/* Toggle Tech Tree vs Card Arsenal */}
        <div className="flex items-center gap-2 rounded-sm border border-borderDefault bg-surface p-1">
          <button
            type="button"
            onClick={() => setViewMode("TREE")}
            className={`hud-chamfer-sm inline-flex items-center gap-1.5 px-3 py-1.5 font-mono text-xs font-semibold transition-colors ${
              viewMode === "TREE" ? "btn-arena-gradient text-white" : "text-txt-muted hover:text-txt-primary"
            }`}
          >
            <Network className="h-3.5 w-3.5" /> Skill Graph
          </button>
          <button
            type="button"
            onClick={() => setViewMode("GRID")}
            className={`hud-chamfer-sm inline-flex items-center gap-1.5 px-3 py-1.5 font-mono text-xs font-semibold transition-colors ${
              viewMode === "GRID" ? "btn-arena-gradient text-white" : "text-txt-muted hover:text-txt-primary"
            }`}
          >
            <LayoutGrid className="h-3.5 w-3.5" /> Card Grid
          </button>
        </div>
      </div>

      {/* Filters & Legend */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex flex-wrap gap-1.5">
          {FAMILIES.map((f) => {
            const active = family === f;
            return (
              <button
                key={f}
                type="button"
                onClick={() => setFamily(f)}
                className={`relative hud-chamfer-sm border px-3 py-1.5 font-mono text-xs font-semibold transition-colors ${
                  active
                    ? "border-accent text-accent"
                    : "border-borderDefault bg-surface text-txt-secondary hover:text-txt-primary"
                }`}
              >
                {active && (
                  <motion.span
                    layoutId="track-family-pill"
                    className="absolute inset-0 -z-10 bg-accent-soft"
                    transition={{ type: "spring", stiffness: 360, damping: 28 }}
                  />
                )}
                {f}
              </button>
            );
          })}
        </div>

        <div className="relative w-full sm:w-64">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-txt-muted" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Locate track..."
            className="hud-chamfer-sm h-9 w-full border border-borderDefault bg-codeBg pl-9 pr-3 font-mono text-xs text-txt-primary placeholder:text-txt-muted focus:border-accent"
          />
        </div>
      </div>

      {loading ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 6 }).map((_, i) => (
            <Skeleton key={i} className="h-44" />
          ))}
        </div>
      ) : viewMode === "TREE" ? (
        /* Interactive Tech Tree Graph (SkillArena Concept) */
        <div className="hud-chamfer border border-accent-violet/45 bg-codeBg p-5 sm:p-7 space-y-8 shadow-modal">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-borderSubtle pb-4">
            <div className="flex flex-wrap items-center gap-4 font-mono text-xs">
              <span className="inline-flex items-center gap-1.5 text-status-pass">
                <span className="h-2.5 w-2.5 rounded-full bg-status-pass" /> Mastered (&gt;=75%)
              </span>
              <span className="inline-flex items-center gap-1.5 text-accent">
                <span className="h-2.5 w-2.5 rounded-full bg-accent" /> In Progress
              </span>
              <span className="inline-flex items-center gap-1.5 text-accent-blue">
                <span className="h-2.5 w-2.5 rounded-full bg-accent-blue" /> Unlocked
              </span>
              <span className="inline-flex items-center gap-1.5 text-txt-muted">
                <span className="h-2.5 w-2.5 rounded-full bg-borderDefault" /> Locked
              </span>
            </div>
            {hoveredTrack ? (
              <span className="font-mono text-xs text-accent">
                {hoveredTrack.name}: {hoveredTrack.prerequisites.length > 0 ? `Requires ${hoveredTrack.prerequisites.join(" + ")}` : "Root Skill Tree"}
              </span>
            ) : (
              <span className="font-mono text-xs text-txt-muted">
                Hover a node to trace dependencies · Click to deploy
              </span>
            )}
          </div>

          {tier1.length > 0 && (
            <div className="space-y-3">
              <p className="text-center font-mono text-[11px] uppercase tracking-widest text-txt-muted">
                TIER 1 // CORE LANGUAGES, DATABASES & FRONTEND
              </p>
              <div className="grid grid-cols-2 gap-3 sm:flex sm:flex-wrap sm:items-center sm:justify-center sm:gap-4">
                {tier1.map(renderSkillNode)}
              </div>
            </div>
          )}

          {tier1.length > 0 && tier2.length > 0 && (
            <div className="flex justify-center">
              <div className="h-8 w-px border-l-2 border-dashed border-accent/50" />
            </div>
          )}

          {tier2.length > 0 && (
            <div className="space-y-3">
              <p className="text-center font-mono text-[11px] uppercase tracking-widest text-accent-blue">
                TIER 2 // ARCHITECTURAL FRAMEWORKS
              </p>
              <div className="grid grid-cols-2 gap-3 sm:flex sm:flex-wrap sm:items-center sm:justify-center sm:gap-5">
                {tier2.map(renderSkillNode)}
              </div>
            </div>
          )}

          {(tier1.length > 0 || tier2.length > 0) && tier3.length > 0 && (
            <div className="flex justify-center">
              <div className="h-8 w-px border-l-2 border-dashed border-accent-violet/60" />
            </div>
          )}

          {tier3.length > 0 && (
            <div className="space-y-3 rounded-md border border-accent-violet/30 bg-accent-violetSoft/30 p-4 sm:p-5">
              <p className="text-center font-mono text-[11px] uppercase tracking-widest text-accent-neon">
                TIER 3 // COMBINED STACK RAIDS (CS-01 — CS-10)
              </p>
              <div className="grid grid-cols-2 gap-3 sm:flex sm:flex-wrap sm:items-center sm:justify-center sm:gap-5">
                {tier3.map(renderSkillNode)}
              </div>
            </div>
          )}
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {tracks.map((track) => {
            const pct =
              track.total_levels > 0
                ? Math.round((track.completed_levels / track.total_levels) * 100)
                : 0;
            return (
              <Link key={track.slug} to={`/tracks/${track.slug}`} className="group block h-full">
                <Card
                  interactive
                  accent={track.unlocked && pct > 0}
                  className={`h-full space-y-4 ${!track.unlocked ? "opacity-75" : ""}`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <Badge tone={track.family === "STACK" ? "critical" : "neutral"}>
                        {track.family}
                      </Badge>
                      <h2 className="mt-2 font-display text-lg font-bold uppercase tracking-wide text-txt-primary group-hover:text-accent">
                        {track.name}
                      </h2>
                    </div>
                    {!track.unlocked ? (
                      <Badge tone="locked">
                        <Lock className="h-3 w-3" /> LOCKED
                      </Badge>
                    ) : track.l11_14_available ? (
                      <Badge tone="cyan">
                        <Sparkles className="h-3 w-3" /> RAID READY
                      </Badge>
                    ) : (
                      <Badge tone="pass">ONLINE</Badge>
                    )}
                  </div>

                  <div className="space-y-1.5">
                    <div className="flex justify-between font-mono text-xs text-txt-secondary tabular-nums">
                      <span>
                        MASTERY {track.completed_levels}/{track.total_levels}
                      </span>
                      <span className="font-bold text-accent">{pct}%</span>
                    </div>
                    <div className="h-2 overflow-hidden rounded-xs border border-borderSubtle bg-codeBg p-0.5">
                      <div className="h-full btn-arena-gradient" style={{ width: `${pct}%` }} />
                    </div>
                  </div>

                  {track.missing_prerequisites.length > 0 && (
                    <p className="font-mono text-[11px] text-sev-medium">
                      REQUIRES L5 IN: {track.missing_prerequisites.join(", ")}
                    </p>
                  )}

                  <Button size="sm" variant="secondary" className="w-full">
                    Open Campaign Map
                  </Button>
                </Card>
              </Link>
            );
          })}
        </div>
      )}
    </div>
  );
}
