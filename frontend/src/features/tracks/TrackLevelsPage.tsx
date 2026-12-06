import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  ArrowLeft,
  BookOpen,
  CheckCircle2,
  Clock,
  Crosshair,
  LayoutGrid,
  Lock,
  Map as MapIcon,
  Play,
  ShieldAlert,
  Skull,
  Swords,
} from "lucide-react";

import { apiFetch, ApiClientError } from "@/lib/apiClient";
import type { LevelItem, TrackSummary } from "@/lib/types";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Skeleton } from "@/components/ui/Modal";
import { useToastStore } from "@/components/ui/Toast";

export function TrackLevelsPage() {
  const { slug } = useParams<{ slug: string }>();
  const navigate = useNavigate();
  const pushToast = useToastStore((s) => s.push);

  const [track, setTrack] = useState<TrackSummary | null>(null);
  const [levels, setLevels] = useState<LevelItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [startingLevel, setStartingLevel] = useState<number | null>(null);
  const [selectedLevelNum, setSelectedLevelNum] = useState<number | null>(null);
  const [viewMode, setViewMode] = useState<"HEX_MAP" | "CARDS">("HEX_MAP");

  useEffect(() => {
    if (!slug) return;
    let active = true;
    (async () => {
      setLoading(true);
      try {
        const [t, l] = await Promise.all([
          apiFetch<TrackSummary>(`/tracks/${slug}`),
          apiFetch<{ track: string; total_levels: number; levels: LevelItem[] }>(`/tracks/${slug}/levels`),
        ]);
        if (active) {
          setTrack(t);
          setLevels(l.levels);
          const firstActive =
            l.levels.find((item) => item.active_attempt_id || item.can_start) ?? l.levels[0];
          setSelectedLevelNum(firstActive?.number ?? 1);
        }
      } catch (err) {
        pushToast("error", "Failed to load track", err instanceof Error ? err.message : "");
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, [slug, pushToast]);

  const handleStart = async (lvl: LevelItem) => {
    if (lvl.active_attempt_id) {
      navigate(`/attempts/${lvl.active_attempt_id}`);
      return;
    }
    if (!slug) return;
    setStartingLevel(lvl.number);
    try {
      const res = await apiFetch<{ id: string }>("/attempts", {
        method: "POST",
        body: { track: slug, level_number: lvl.number },
      });
      navigate(`/attempts/${res.id}`);
    } catch (err) {
      const msg = err instanceof ApiClientError ? err.message : "Could not start attempt.";
      pushToast("error", "Cannot Start Attempt", msg);
    } finally {
      setStartingLevel(null);
    }
  };

  if (loading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-24" />
        <Skeleton className="h-80" />
      </div>
    );
  }

  const selectedLevel = levels.find((l) => l.number === selectedLevelNum) ?? levels[0] ?? null;

  const formatDuration = (sec: number) => {
    const mins = Math.round(sec / 60);
    return mins >= 120 ? `${(mins / 60).toFixed(1)}h` : `${mins}m`;
  };

  const actBands = [
    {
      title: "ACT I // SKIRMISH",
      toneClass: "text-accent",
      items: levels.filter((l) => l.number <= 5),
    },
    {
      title: "ACT II // TACTICAL OPS",
      toneClass: "text-accent-gold",
      items: levels.filter((l) => l.number >= 6 && l.number <= 10),
    },
    {
      title: "ACT III // RAID BOSSES",
      toneClass: "text-accent-crimson",
      items: levels.filter((l) => l.number >= 11),
    },
  ].filter((b) => b.items.length > 0);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="hud-chamfer border border-accent-violet/45 bg-surface p-4 sm:p-5 flex flex-wrap items-center justify-between gap-4">
        <div className="min-w-0">
          <Link to="/tracks" className="inline-flex items-center gap-1.5 font-mono text-xs text-txt-muted hover:text-accent">
            <ArrowLeft className="h-3.5 w-3.5" /> BACK TO SKILL TREE
          </Link>
          <h1 className="mt-1.5 font-display text-xl font-bold uppercase tracking-wide sm:text-3xl truncate">
            {track?.name || slug} // MISSION SELECT
          </h1>
          {track?.description && <p className="mt-1 text-xs text-txt-secondary">{track.description}</p>}
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <div className="flex items-center gap-1 rounded-sm border border-borderDefault bg-codeBg p-1">
            <button
              type="button"
              onClick={() => setViewMode("HEX_MAP")}
              className={`hud-chamfer-sm inline-flex items-center gap-1.5 px-3 py-1 font-mono text-xs font-semibold ${
                viewMode === "HEX_MAP" ? "btn-arena-gradient text-white" : "text-txt-muted hover:text-txt-primary"
              }`}
            >
              <MapIcon className="h-3.5 w-3.5" /> Hex Map
            </button>
            <button
              type="button"
              onClick={() => setViewMode("CARDS")}
              className={`hud-chamfer-sm inline-flex items-center gap-1.5 px-3 py-1 font-mono text-xs font-semibold ${
                viewMode === "CARDS" ? "btn-arena-gradient text-white" : "text-txt-muted hover:text-txt-primary"
              }`}
            >
              <LayoutGrid className="h-3.5 w-3.5" /> Cards
            </button>
          </div>
          {track && track.projects_eligible_count > 0 && (
            <Badge tone="pass">{track.projects_eligible_count} RAID REPOS</Badge>
          )}
        </div>
      </div>

      {viewMode === "HEX_MAP" ? (
        <div className="space-y-6">
          {/* Adaptive Topographic Campaign Map */}
          <div className="hud-chamfer relative overflow-hidden border border-borderDefault topo-map-bg p-4 sm:p-7 shadow-card space-y-6">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-borderDefault/60 pb-3">
              <span className="hud-chamfer-sm bg-cta-solid px-3 py-1 font-display text-[11px] font-bold uppercase tracking-widest text-white">
                MISSION SELECT // {(track?.name || slug || "").toUpperCase()}
              </span>
              <span className="font-mono text-[11px] font-semibold text-accent">
                {levels.filter((l) => l.state === "PASSED").length}/{levels.length} CLEARED · CLICK HEX NODE
              </span>
            </div>

            {/* Act Campaign Telemetry Strip */}
            {actBands.length > 0 && (
              <div className="grid gap-3 sm:grid-cols-3">
                {actBands.map((band) => {
                  const passedInAct = band.items.filter((i) => i.state === "PASSED").length;
                  const actPct = band.items.length > 0 ? Math.round((passedInAct / band.items.length) * 100) : 0;
                  return (
                    <div
                      key={`${band.title}-stat`}
                      className="rounded-sm border border-borderDefault/70 bg-surface/80 px-3 py-2"
                    >
                      <div className="flex items-center justify-between font-mono text-[10px]">
                        <span className={`font-bold ${band.toneClass}`}>{band.title}</span>
                        <span className="text-txt-primary tabular-nums">
                          {passedInAct}/{band.items.length}
                        </span>
                      </div>
                      <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-codeBg">
                        <div className="h-full btn-arena-gradient" style={{ width: `${actPct}%` }} />
                      </div>
                    </div>
                  );
                })}
              </div>
            )}

            {/* Staggered Responsive Acts */}
            <div className="space-y-6">
              {actBands.map((band) => (
                <div key={band.title} className="space-y-3">
                  <div className="flex items-center gap-3">
                    <span className={`font-mono text-[11px] font-bold uppercase tracking-widest ${band.toneClass}`}>
                      {band.title}
                    </span>
                    <div className="h-px flex-1 bg-borderDefault/70" />
                  </div>

                  <div className="grid grid-cols-3 gap-3 sm:grid-cols-5 sm:gap-4">
                    {band.items.map((lvl) => {
                      const isSelected = selectedLevel?.number === lvl.number;
                      const isPassed = lvl.state === "PASSED";
                      const isActive = lvl.state === "IN_PROGRESS" || Boolean(lvl.active_attempt_id);
                      const isAvailable = lvl.state === "AVAILABLE" || lvl.can_start;
                      const isBoss = lvl.number >= 11;

                      const hexClasses = isPassed
                        ? "border-status-pass bg-emerald-500/15 text-status-pass shadow-glowPass"
                        : isActive
                          ? "border-accent-gold bg-accent-goldSoft text-accent-gold shadow-glowGold"
                          : isBoss && isAvailable
                            ? "border-accent-crimson bg-accent-crimsonSoft text-accent-crimson shadow-glowCrimson"
                            : isAvailable
                              ? "border-accent bg-accent-soft text-accent shadow-glowCyan"
                              : "border-borderDefault bg-surface/90 text-txt-muted";

                      return (
                        <button
                          key={lvl.number}
                          type="button"
                          onClick={() => setSelectedLevelNum(lvl.number)}
                          onDoubleClick={() => {
                            if (lvl.can_start || lvl.active_attempt_id) void handleStart(lvl);
                          }}
                          className={`group flex flex-col items-center rounded-md border p-2.5 transition-all focus:outline-none ${
                            isSelected
                              ? "border-accent-violet bg-surface/95 shadow-glowViolet scale-[1.03]"
                              : "border-transparent hover:border-borderDefault hover:bg-surface/60"
                          }`}
                        >
                          <div
                            className={`hud-hex flex h-16 w-16 sm:h-20 sm:w-20 flex-col items-center justify-center border-2 transition-transform group-hover:scale-105 ${hexClasses}`}
                          >
                            {isPassed ? (
                              <CheckCircle2 className="h-5 w-5" />
                            ) : isBoss ? (
                              <Skull className="h-5 w-5" />
                            ) : lvl.number >= 6 ? (
                              <BookOpen className="h-4 w-4 sm:h-5 sm:w-5" />
                            ) : isAvailable ? (
                              <Swords className="h-4 w-4 sm:h-5 sm:w-5" />
                            ) : (
                              <Lock className="h-4 w-4" />
                            )}
                            <span className="mt-1 font-mono text-[11px] font-bold">
                              L{String(lvl.number).padStart(2, "0")}
                            </span>
                          </div>

                          <span className="mt-2 line-clamp-1 font-mono text-[10px] font-semibold text-txt-secondary">
                            {lvl.best_score ? `${lvl.best_score}% BEST` : formatDuration(lvl.time_limit_seconds)}
                          </span>
                        </button>
                      );
                    })}
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Selected Mission Briefing & Launch Deck */}
          {selectedLevel && (
            <div className="hud-chamfer border border-accent-violet/50 bg-surface p-5 sm:p-6 shadow-card flex flex-col gap-5 sm:flex-row sm:items-center sm:justify-between">
              <div className="space-y-2">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge tone={selectedLevel.number >= 11 ? "critical" : "cyan"}>
                    MISSION {String(selectedLevel.number).padStart(2, "0")}
                  </Badge>
                  <Badge
                    tone={
                      selectedLevel.state === "PASSED"
                        ? "pass"
                        : selectedLevel.state === "IN_PROGRESS"
                          ? "medium"
                          : selectedLevel.can_start
                            ? "blue"
                            : "locked"
                    }
                  >
                    {selectedLevel.state}
                  </Badge>
                  <Badge tone="neutral">{selectedLevel.case_source}</Badge>
                </div>

                <h2 className="font-display text-lg font-bold uppercase text-txt-primary sm:text-xl">
                  {selectedLevel.title}
                </h2>

                <div className="flex flex-wrap items-center gap-4 font-mono text-xs text-txt-secondary">
                  <span className="inline-flex items-center gap-1">
                    <Clock className="h-3.5 w-3.5 text-accent" /> Time Budget: {formatDuration(selectedLevel.time_limit_seconds)}
                  </span>
                  <span>Pass Mark: {selectedLevel.pass_mark}%</span>
                  {selectedLevel.best_score && (
                    <span className="font-bold text-status-pass">Personal Best: {selectedLevel.best_score}%</span>
                  )}
                </div>

                {selectedLevel.block_reason && !selectedLevel.can_start && !selectedLevel.active_attempt_id && (
                  <p className="inline-flex items-center gap-1.5 text-xs text-sev-medium">
                    <ShieldAlert className="h-4 w-4 shrink-0" />
                    <span>
                      {selectedLevel.block_reason}
                      {selectedLevel.locked_until ? ` until ${new Date(selectedLevel.locked_until).toLocaleString()}` : ""}
                    </span>
                  </p>
                )}
              </div>

              <div className="shrink-0">
                {selectedLevel.active_attempt_id ? (
                  <Button variant="gold" size="lg" className="w-full sm:w-auto" onClick={() => handleStart(selectedLevel)}>
                    <Play className="h-4 w-4" /> Resume Mission
                  </Button>
                ) : (
                  <Button
                    size="lg"
                    className="w-full sm:w-auto"
                    variant={selectedLevel.can_start ? "primary" : "secondary"}
                    disabled={!selectedLevel.can_start}
                    loading={startingLevel === selectedLevel.number}
                    onClick={() => handleStart(selectedLevel)}
                  >
                    <Crosshair className="h-4 w-4" />
                    {selectedLevel.state === "PASSED" ? "Replay Mission" : "Deploy Mission"}
                  </Button>
                )}
              </div>
            </div>
          )}
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {levels.map((lvl) => {
            const isLocked = lvl.state === "LOCKED" && !lvl.can_start && !lvl.active_attempt_id;
            return (
              <div
                key={lvl.number}
                className={`hud-chamfer flex flex-col justify-between border p-4 ${
                  lvl.state === "PASSED"
                    ? "border-status-pass/50 bg-surface"
                    : isLocked
                      ? "border-borderSubtle bg-surface/60 opacity-65"
                      : "border-borderDefault bg-surface"
                }`}
              >
                <div className="space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-xs font-bold text-txt-muted">
                      MISSION {String(lvl.number).padStart(2, "0")}
                    </span>
                    <Badge tone={lvl.state === "PASSED" ? "pass" : lvl.can_start ? "cyan" : "locked"}>
                      {lvl.state}
                    </Badge>
                  </div>
                  <h3 className="font-display text-base font-bold uppercase text-txt-primary">
                    {lvl.title}
                  </h3>
                  <p className="font-mono text-xs text-txt-muted">
                    {formatDuration(lvl.time_limit_seconds)} · Pass {lvl.pass_mark}%
                  </p>
                </div>
                <div className="mt-4 pt-3 border-t border-borderSubtle">
                  <Button
                    size="sm"
                    className="w-full"
                    variant={lvl.active_attempt_id ? "gold" : lvl.can_start ? "primary" : "secondary"}
                    disabled={!lvl.can_start && !lvl.active_attempt_id}
                    loading={startingLevel === lvl.number}
                    onClick={() => handleStart(lvl)}
                  >
                    {lvl.active_attempt_id ? "Resume" : lvl.state === "PASSED" ? "Replay" : "Deploy"}
                  </Button>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
