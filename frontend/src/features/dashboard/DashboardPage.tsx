import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import {
  AlertTriangle,
  Compass,
  Flame,
  Play,
  Shield,
  Sparkles,
  Swords,
  Trophy,
  Zap,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  PolarAngleAxis,
  PolarGrid,
  Radar,
  RadarChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { apiFetch } from "@/lib/apiClient";
import { computePlayerRank } from "@/lib/rankSystem";
import type { AnalyticsResponse, MeProfile, ProgressResponse } from "@/lib/types";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Skeleton } from "@/components/ui/Modal";

const SHORT_CATEGORY_LABELS: Record<string, string> = {
  logic_edge_cases: "Logic",
  data_modeling: "Data Model",
  api_contracts: "API Spec",
  security_privacy: "Security",
  architecture_modularity: "Arch",
  ai_generated_risks: "AI Risks",
  config_deployment: "Config/Ops",
  concurrency_race: "Concurrency",
  performance_scale: "Performance",
  reliability_errors: "Reliability",
  testing_observability: "Observability",
};

function formatRadarSubject(cat: string): string {
  if (SHORT_CATEGORY_LABELS[cat]) return SHORT_CATEGORY_LABELS[cat];
  return cat
    .replace(/_/g, " ")
    .replace(/\b\w/g, (c) => c.toUpperCase())
    .slice(0, 11);
}

export function DashboardPage() {
  const [me, setMe] = useState<MeProfile | null>(null);
  const [progress, setProgress] = useState<ProgressResponse | null>(null);
  const [analytics, setAnalytics] = useState<AnalyticsResponse | null>(null);
  const [radarView, setRadarView] = useState<"RADAR" | "BARS">("RADAR");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const [m, p, a] = await Promise.all([
          apiFetch<MeProfile>("/me"),
          apiFetch<ProgressResponse>("/me/progress"),
          apiFetch<AnalyticsResponse>("/me/analytics"),
        ]);
        if (active) {
          setMe(m);
          setProgress(p);
          setAnalytics(a);
        }
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, []);

  if (loading) {
    return (
      <div className="space-y-6">
        <Skeleton className="h-52 w-full" />
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Skeleton className="h-28" />
          <Skeleton className="h-28" />
          <Skeleton className="h-28" />
          <Skeleton className="h-28" />
        </div>
      </div>
    );
  }

  const totalXp = me?.total_xp ?? 0;
  const rank = computePlayerRank(totalXp);
  const tracks = progress?.tracks || [];
  const passedTotal = tracks.reduce((acc, t) => acc + t.passed_levels, 0);
  const totalAvailableLevels = Math.max(1, tracks.reduce((acc, t) => acc + t.total_levels, 0));
  const campaignPct = Math.min(100, Math.round((passedTotal / totalAvailableLevels) * 100));

  const radarEntries = Object.entries(analytics?.category_mastery || {});
  const hasNonZeroRadar = radarEntries.some(([, val]) => val > 0);
  const radarData = radarEntries.map(([cat, val]) => ({
    subject: formatRadarSubject(cat),
    fullLabel: cat.replace(/_/g, " "),
    score: Math.round(val * 100),
  }));

  const featuredTrack = tracks[0];
  const heroPct = progress?.active_attempt
    ? Math.min(100, Math.round((progress.active_attempt.level_number / 15) * 100))
    : campaignPct;

  return (
    <div className="space-y-6">
      {/* Top Launcher Grid: Adaptive Cosmic Hero Banner + Track Collection */}
      <div className="grid gap-5 lg:grid-cols-12">
        <motion.div
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          className="hero-arena-banner relative overflow-hidden rounded-lg border border-accent-violet/45 p-5 sm:p-6 shadow-glowViolet lg:col-span-8"
        >
          <div className="relative flex flex-col justify-between gap-6 sm:flex-row sm:items-center h-full">
            <div className="space-y-3 max-w-md">
              <div className="flex flex-wrap items-center gap-2">
                <Badge tone={progress?.active_attempt ? "medium" : "cyan"}>
                  {progress?.active_attempt ? "NOW DEPLOYED" : "CAMPAIGN READY"}
                </Badge>
                <span className="font-mono text-xs font-semibold text-accent-neon">
                  WELCOME BACK, {(me?.display_name || "HUNTER").toUpperCase()}
                </span>
              </div>

              <h1 className="font-display text-2xl font-bold uppercase tracking-wide text-txt-primary sm:text-4xl">
                {progress?.active_attempt
                  ? `${progress.active_attempt.track.toUpperCase()} · LEVEL ${progress.active_attempt.level_number}`
                  : featuredTrack
                    ? `${featuredTrack.name.toUpperCase()} ARENA`
                    : "DEBUGFORGE ARENA"}
              </h1>

              <p className="text-xs leading-relaxed text-txt-secondary sm:text-sm">
                {progress?.active_attempt
                  ? "Authoritative timer active. Re-enter the inspection terminal and submit your root-cause findings."
                  : "Enter the interactive hexagonal campaign map or jump directly into multi-file bug hunts."}
              </p>

              <div className="flex flex-wrap items-center gap-3 pt-1">
                {progress?.active_attempt ? (
                  <Link to={`/attempts/${progress.active_attempt.id}`}>
                    <Button size="lg">
                      <Play className="h-4 w-4" /> Launch Mission
                    </Button>
                  </Link>
                ) : (
                  <Link to="/tracks">
                    <Button size="lg">
                      <Swords className="h-4 w-4" /> Enter Skill Map
                    </Button>
                  </Link>
                )}
                <Link to="/analytics">
                  <Button variant="secondary" size="lg">
                    Skill Graph
                  </Button>
                </Link>
              </div>
            </div>

            {/* Adaptive Circular Mastery Ring */}
            <div className="flex flex-col items-center justify-center rounded-lg border border-borderDefault bg-surface/85 px-6 py-4 backdrop-blur-md shadow-card">
              <span className="font-mono text-[10px] uppercase tracking-widest text-txt-muted">
                {progress?.active_attempt ? "MISSION TIER" : "MASTERY"}
              </span>
              <div className="relative my-2 flex h-24 w-24 items-center justify-center">
                <svg viewBox="0 0 80 80" className="h-24 w-24 -rotate-90">
                  <circle cx="40" cy="40" r="34" fill="none" stroke="var(--df-border-default)" strokeWidth="6" />
                  <motion.circle
                    cx="40"
                    cy="40"
                    r="34"
                    fill="none"
                    stroke="url(#dfHeroGrad)"
                    strokeWidth="6"
                    strokeLinecap="round"
                    strokeDasharray={213.6}
                    initial={{ strokeDashoffset: 213.6 }}
                    animate={{ strokeDashoffset: 213.6 * (1 - Math.max(0.08, heroPct / 100)) }}
                    transition={{ duration: 0.9, ease: "easeOut" }}
                  />
                  <defs>
                    <linearGradient id="dfHeroGrad" x1="0%" y1="0%" x2="100%" y2="100%">
                      <stop offset="0%" stopColor="#8B5CF6" />
                      <stop offset="100%" stopColor="#22D3EE" />
                    </linearGradient>
                  </defs>
                </svg>
                <span className="absolute font-display text-2xl font-bold text-txt-primary tabular-nums">
                  {heroPct}%
                </span>
              </div>
              <span className="font-mono text-[11px] font-semibold text-accent">
                {passedTotal} Missions Cleared
              </span>
            </div>
          </div>
        </motion.div>

        {/* My Track Collection */}
        <Card className="lg:col-span-4 flex flex-col justify-between space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="font-display text-sm font-bold uppercase tracking-wider text-txt-primary">
              My Track Collection
            </h2>
            <Link to="/tracks" className="font-mono text-[11px] text-accent hover:underline">
              VIEW ALL →
            </Link>
          </div>

          {tracks.length === 0 ? (
            <div className="flex flex-1 flex-col items-center justify-center rounded-sm border border-dashed border-borderDefault bg-codeBg p-5 text-center">
              <Compass className="mb-2 h-6 w-6 text-accent" />
              <p className="text-xs text-txt-secondary">Start your first track in the Skill Map.</p>
            </div>
          ) : (
            <div className="space-y-2.5">
              {tracks.slice(0, 4).map((t) => {
                const pct = t.total_levels > 0 ? Math.round((t.passed_levels / t.total_levels) * 100) : 0;
                const miniCircumference = 2 * Math.PI * 13;
                return (
                  <Link
                    key={t.slug}
                    to={`/tracks/${t.slug}`}
                    className="flex items-center gap-3 rounded-sm border border-borderSubtle bg-codeBg p-2.5 transition-colors hover:border-accent"
                  >
                    <div className="relative flex h-9 w-9 shrink-0 items-center justify-center">
                      <svg viewBox="0 0 32 32" className="h-9 w-9 -rotate-90">
                        <circle
                          cx="16"
                          cy="16"
                          r="13"
                          fill="none"
                          stroke="var(--df-border-default)"
                          strokeWidth="3"
                        />
                        <circle
                          cx="16"
                          cy="16"
                          r="13"
                          fill="none"
                          stroke="var(--df-accent-cyan)"
                          strokeWidth="3"
                          strokeLinecap="round"
                          strokeDasharray={miniCircumference}
                          strokeDashoffset={miniCircumference * (1 - pct / 100)}
                        />
                      </svg>
                      <span className="absolute font-mono text-[9px] font-bold text-txt-primary tabular-nums">
                        {pct}%
                      </span>
                    </div>
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center justify-between gap-2 font-mono text-xs">
                        <span className="truncate font-bold text-txt-primary">{t.name}</span>
                        <span className="shrink-0 text-accent">
                          {t.passed_levels}/{t.total_levels}
                        </span>
                      </div>
                      <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-elevated">
                        <div className="h-full btn-arena-gradient" style={{ width: `${pct}%` }} />
                      </div>
                    </div>
                  </Link>
                );
              })}
            </div>
          )}
        </Card>
      </div>

      {/* 4 Telemetry Quest Cards */}
      <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4">
        <Card interactive className="border-accent/40">
          <div className="flex items-center gap-3">
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-md border border-accent/40 bg-accent-soft text-accent sm:h-10 sm:w-10">
              <Zap className="h-4 w-4 sm:h-5 sm:w-5" />
            </span>
            <div className="min-w-0">
              <span className="font-mono text-[10px] uppercase text-txt-muted">TOTAL XP</span>
              <p className="font-display text-xl font-bold tabular-nums text-txt-primary sm:text-2xl">
                {totalXp}
              </p>
            </div>
          </div>
          <div className="mt-3 h-1 overflow-hidden rounded-full bg-codeBg">
            <div className="h-full bg-accent" style={{ width: `${rank.progressPct}%` }} />
          </div>
        </Card>

        <Card interactive className="border-accent-gold/40">
          <div className="flex items-center gap-3">
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-md border border-accent-gold/40 bg-accent-goldSoft text-accent-gold sm:h-10 sm:w-10">
              <Trophy className="h-4 w-4 sm:h-5 sm:w-5" />
            </span>
            <div className="min-w-0">
              <span className="font-mono text-[10px] uppercase text-txt-muted">RANK TIER</span>
              <p className="truncate font-display text-xl font-bold text-accent-gold sm:text-2xl">
                {rank.rankLetter}-RANK
              </p>
            </div>
          </div>
          <div className="mt-2.5 flex items-center justify-between gap-2 font-mono text-[10px] text-txt-muted">
            <span className="truncate">
              NEXT RANK: {totalXp}/{rank.nextRankXp}
            </span>
            <div className="flex items-center gap-1 shrink-0" title={`Division ${rank.division}`}>
              {[1, 2, 3].map((div) => (
                <span
                  key={div}
                  className={`h-1.5 w-3 rounded-xs ${
                    div <= rank.division ? "bg-accent-gold" : "bg-borderDefault"
                  }`}
                />
              ))}
            </div>
          </div>
        </Card>

        <Card interactive className="border-accent-crimson/40">
          <div className="flex items-center gap-3">
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-md border border-accent-crimson/40 bg-accent-crimsonSoft text-accent-crimson sm:h-10 sm:w-10">
              <Flame className="h-4 w-4 sm:h-5 sm:w-5" />
            </span>
            <div className="min-w-0">
              <span className="font-mono text-[10px] uppercase text-txt-muted">WIN STREAK</span>
              <p className="font-display text-xl font-bold tabular-nums text-txt-primary sm:text-2xl">
                {me?.current_streak ?? 0}D
              </p>
            </div>
          </div>
          <p className="mt-2 truncate font-mono text-[10px] text-txt-muted">
            RECORD: {me?.longest_streak ?? 0} DAYS
          </p>
        </Card>

        <Card interactive className="border-status-pass/40">
          <div className="flex items-center gap-3">
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-md border border-status-pass/40 bg-emerald-500/12 text-status-pass sm:h-10 sm:w-10">
              <Shield className="h-4 w-4 sm:h-5 sm:w-5" />
            </span>
            <div className="min-w-0">
              <span className="font-mono text-[10px] uppercase text-txt-muted">TIME SHIELD</span>
              <p className="font-display text-xl font-bold tabular-nums text-txt-primary sm:text-2xl">
                {me?.active_accommodation_multiplier || "1.00"}x
              </p>
            </div>
          </div>
          <p className="mt-2 truncate font-mono text-[10px] text-txt-muted">AUTHORITATIVE CLOCK</p>
        </Card>
      </div>

      {/* Bottom Row: Skill Radar + Battle Log & Directives */}
      <div className="grid gap-6 lg:grid-cols-12">
        <Card className="lg:col-span-6">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <h2 className="font-display text-base font-bold uppercase tracking-wide">
              Combat Skill Radar
            </h2>
            <div className="flex items-center gap-2">
              {!hasNonZeroRadar && <Badge tone="neutral">BASELINE 0%</Badge>}
              <div className="flex items-center rounded-sm border border-borderDefault bg-codeBg p-0.5 font-mono text-[10px]">
                <button
                  type="button"
                  onClick={() => setRadarView("RADAR")}
                  className={`rounded-xs px-2 py-0.5 font-semibold transition-colors ${
                    radarView === "RADAR" ? "bg-accent-soft text-accent" : "text-txt-muted hover:text-txt-primary"
                  }`}
                >
                  RADAR
                </button>
                <button
                  type="button"
                  onClick={() => setRadarView("BARS")}
                  className={`rounded-xs px-2 py-0.5 font-semibold transition-colors ${
                    radarView === "BARS" ? "bg-accent-soft text-accent" : "text-txt-muted hover:text-txt-primary"
                  }`}
                >
                  BARS
                </button>
              </div>
              <Link to="/analytics" className="font-mono text-xs text-accent hover:underline">
                OPEN GRAPH →
              </Link>
            </div>
          </div>
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              {radarView === "RADAR" ? (
                <RadarChart data={radarData} outerRadius="64%" margin={{ top: 10, right: 24, bottom: 10, left: 24 }}>
                  <PolarGrid stroke="var(--df-border-default)" />
                  <PolarAngleAxis
                    dataKey="subject"
                    tick={{ fill: "var(--df-text-secondary)", fontSize: 10 }}
                  />
                  <Radar
                    dataKey="score"
                    stroke="#8B5CF6"
                    strokeWidth={2}
                    fill="#22D3EE"
                    fillOpacity={0.28}
                  />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "var(--df-bg-surface)",
                      border: "1px solid var(--df-border-default)",
                      borderRadius: "6px",
                      fontSize: "12px",
                      color: "var(--df-text-primary)",
                    }}
                  />
                </RadarChart>
              ) : (
                <BarChart data={radarData} margin={{ top: 8, right: 12, left: -12, bottom: 28 }}>
                  <defs>
                    <linearGradient id="dfDashBarGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#8B5CF6" />
                      <stop offset="100%" stopColor="#22D3EE" />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--df-border-subtle)" />
                  <XAxis
                    dataKey="subject"
                    tick={{ fill: "var(--df-text-secondary)", fontSize: 10 }}
                    angle={-25}
                    textAnchor="end"
                  />
                  <YAxis domain={[0, 100]} tick={{ fill: "var(--df-text-muted)", fontSize: 10 }} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "var(--df-bg-surface)",
                      border: "1px solid var(--df-border-default)",
                      borderRadius: "6px",
                      fontSize: "12px",
                      color: "var(--df-text-primary)",
                    }}
                  />
                  <Bar dataKey="score" fill="url(#dfDashBarGrad)" radius={[4, 4, 0, 0]} />
                </BarChart>
              )}
            </ResponsiveContainer>
          </div>
        </Card>

        <div className="space-y-5 lg:col-span-6">
          <Card className="space-y-3">
            <div className="flex items-center gap-2">
              <AlertTriangle className="h-4 w-4 text-accent-gold" />
              <h2 className="font-display text-base font-bold uppercase tracking-wide">
                Tactical Quests & Focus
              </h2>
            </div>
            {(analytics?.recommended_notes || []).length === 0 ? (
              <div className="flex items-center gap-2 rounded-sm border border-borderSubtle bg-codeBg p-3 text-xs text-txt-muted">
                <Sparkles className="h-4 w-4 text-accent" />
                Clear a mission to generate personalized weak-skill quests.
              </div>
            ) : (
              (analytics?.recommended_notes || []).slice(0, 3).map((note) => (
                <div key={note.category} className="rounded-sm border border-borderDefault bg-codeBg p-3">
                  <p className="font-mono text-xs font-bold text-accent-neon">{note.title}</p>
                  <p className="mt-0.5 text-xs text-txt-secondary">{note.summary}</p>
                </div>
              ))
            )}
          </Card>

          <Card className="space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="font-display text-base font-bold uppercase tracking-wide">
                Recent Battle Log
              </h2>
              <Link to="/activity" className="font-mono text-xs text-accent hover:underline">
                FULL LOG
              </Link>
            </div>
            {(progress?.recent_attempts || []).length === 0 ? (
              <p className="text-xs text-txt-muted">No missions deployed yet.</p>
            ) : (
              <div className="space-y-2">
                {progress!.recent_attempts.slice(0, 4).map((att) => (
                  <Link
                    key={att.id}
                    to={att.status === "EVALUATED" ? `/attempts/${att.id}/result` : `/attempts/${att.id}`}
                    className="hud-chamfer-sm flex items-center justify-between gap-2 border border-borderSubtle bg-codeBg px-3 py-2.5 text-xs hover:border-accent"
                  >
                    <span className="min-w-0 truncate font-mono font-bold text-txt-primary">
                      {att.track.toUpperCase()} · L{att.level_number}
                    </span>
                    <Badge
                      className="shrink-0"
                      tone={att.status === "EVALUATED" ? "pass" : att.status === "ACTIVE" ? "cyan" : "neutral"}
                    >
                      {att.status}
                    </Badge>
                  </Link>
                ))}
              </div>
            )}
          </Card>
        </div>
      </div>
    </div>
  );
}
