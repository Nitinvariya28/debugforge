import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import {
  Award,
  CheckCircle2,
  Cpu,
  Flame,
  Lock,
  Moon,
  Shield,
  Skull,
  Sparkles,
  Sun,
  Trophy,
  Zap,
} from "lucide-react";

import { apiFetch, ApiClientError } from "@/lib/apiClient";
import { useAuthStore } from "@/lib/authStore";
import { useUiPrefsStore } from "@/lib/themeStore";
import { computePlayerRank } from "@/lib/rankSystem";
import type { AchievementsResponse, MeProfile, ProgressResponse, XpLedgerResponse } from "@/lib/types";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { useToastStore } from "@/components/ui/Toast";

const CREST_OPTIONS = [
  { id: "shield", label: "Sentinel", icon: Shield, style: "from-violet-600 to-cyan-500" },
  { id: "flame", label: "Pyromancer", icon: Flame, style: "from-rose-600 to-amber-500" },
  { id: "cpu", label: "Architect", icon: Cpu, style: "from-cyan-500 to-emerald-500" },
  { id: "skull", label: "Raid Hunter", icon: Skull, style: "from-fuchsia-600 to-rose-600" },
] as const;

export function ActivityPage() {
  const [xp, setXp] = useState<XpLedgerResponse | null>(null);
  const [progress, setProgress] = useState<ProgressResponse | null>(null);

  useEffect(() => {
    Promise.all([
      apiFetch<XpLedgerResponse>("/me/xp"),
      apiFetch<ProgressResponse>("/me/progress"),
    ]).then(([x, p]) => {
      setXp(x);
      setProgress(p);
    });
  }, []);

  const xpTrajectory = useMemo(() => {
    const rows = [...(xp?.ledger.results || [])].reverse();
    let cumulative = 0;
    return rows.map((entry, idx) => {
      cumulative += entry.amount;
      return {
        step: `#${idx + 1}`,
        xp: Math.max(0, cumulative),
        delta: entry.amount,
        reason: entry.reason,
      };
    });
  }, [xp]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <span className="font-mono text-[11px] uppercase tracking-widest text-accent">
            // MISSION LOGBOOK
          </span>
          <h1 className="mt-1 font-display text-2xl font-bold uppercase tracking-wide">
            Battle Log & XP Ledger
          </h1>
        </div>
        <Badge tone="medium" className="text-xs px-3 py-1">
          <Zap className="h-3.5 w-3.5" /> {xp?.total_xp ?? 0} TOTAL XP
        </Badge>
      </div>

      {xpTrajectory.length > 0 && (
        <Card className="space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="font-display text-sm font-bold uppercase tracking-wider text-txt-primary">
              Cumulative XP Velocity
            </h2>
            <span className="font-mono text-[11px] text-accent">
              {xpTrajectory.length} LEDGER EVENTS
            </span>
          </div>
          <div className="h-52 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={xpTrajectory} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
                <defs>
                  <linearGradient id="dfXpAreaGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#8B5CF6" stopOpacity={0.45} />
                    <stop offset="95%" stopColor="#22D3EE" stopOpacity={0.04} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--df-border-subtle)" />
                <XAxis dataKey="step" tick={{ fill: "var(--df-text-muted)", fontSize: 10 }} />
                <YAxis tick={{ fill: "var(--df-text-muted)", fontSize: 10 }} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "var(--df-bg-surface)",
                    border: "1px solid var(--df-border-default)",
                    borderRadius: "6px",
                    fontSize: "12px",
                    color: "var(--df-text-primary)",
                  }}
                />
                <Area
                  type="monotone"
                  dataKey="xp"
                  stroke="#8B5CF6"
                  strokeWidth={2}
                  fill="url(#dfXpAreaGrad)"
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </Card>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="space-y-3">
          <h2 className="font-display text-base font-bold uppercase tracking-wide">
            Deployed Missions
          </h2>
          {(progress?.recent_attempts || []).length === 0 ? (
            <p className="text-xs text-txt-muted">No missions deployed yet.</p>
          ) : (
            <div className="space-y-2">
              {(progress?.recent_attempts || []).map((a) => (
                <Link
                  key={a.id}
                  to={a.status === "EVALUATED" ? `/attempts/${a.id}/result` : `/attempts/${a.id}`}
                  className="hud-chamfer-sm flex items-center justify-between border border-borderSubtle bg-codeBg px-3.5 py-2.5 text-xs hover:border-accent/60"
                >
                  <div>
                    <span className="font-mono font-bold text-txt-primary">
                      {a.track.toUpperCase()} · L{a.level_number}
                    </span>
                    <p className="text-[11px] text-txt-muted">{new Date(a.created_at).toLocaleString()}</p>
                  </div>
                  <Badge tone={a.status === "EVALUATED" ? "pass" : "cyan"}>{a.status}</Badge>
                </Link>
              ))}
            </div>
          )}
        </Card>

        <Card className="space-y-3">
          <h2 className="font-display text-base font-bold uppercase tracking-wide">
            Ranked XP Ledger
          </h2>
          {(xp?.ledger.results || []).length === 0 ? (
            <p className="text-xs text-txt-muted">Clear your first mission to earn XP.</p>
          ) : (
            <div className="space-y-2">
              {xp!.ledger.results.map((entry, idx) => (
                <div
                  key={idx}
                  className="hud-chamfer-sm flex items-center justify-between border border-borderSubtle bg-codeBg px-3.5 py-2.5 text-xs"
                >
                  <div>
                    <span className="font-mono font-semibold text-txt-primary">{entry.reason}</span>
                    <p className="text-[11px] text-txt-muted">{new Date(entry.created_at).toLocaleString()}</p>
                  </div>
                  <span
                    className={`font-mono font-bold tabular-nums ${
                      entry.amount >= 0 ? "text-accent-gold" : "text-sev-critical"
                    }`}
                  >
                    {entry.amount >= 0 ? `+${entry.amount}` : entry.amount} XP
                  </span>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}

export function ProfilePage() {
  const pushToast = useToastStore((s) => s.push);
  const setUser = useAuthStore((s) => s.setUser);
  const [me, setMe] = useState<MeProfile | null>(null);
  const [achievements, setAchievements] = useState<AchievementsResponse | null>(null);
  const [progress, setProgress] = useState<ProgressResponse | null>(null);
  const [displayName, setDisplayName] = useState("");
  const [preferredTrack, setPreferredTrack] = useState("");
  const [selectedCrest, setSelectedCrest] = useState<string>("shield");
  const [inspectedBadge, setInspectedBadge] = useState<{
    title: string;
    description: string;
    xp_reward: number;
    earned: boolean;
  } | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    Promise.all([
      apiFetch<MeProfile>("/me"),
      apiFetch<AchievementsResponse>("/me/achievements"),
      apiFetch<ProgressResponse>("/me/progress"),
    ]).then(([m, a, p]) => {
      setMe(m);
      setDisplayName(m.display_name || "");
      setPreferredTrack(m.preferred_track || "");
      setAchievements(a);
      setProgress(p);
      const firstBadge = a.earned[0] || a.locked[0];
      if (firstBadge) {
        setInspectedBadge({
          title: firstBadge.title,
          description: firstBadge.description,
          xp_reward: firstBadge.xp_reward,
          earned: a.earned.some((e) => e.slug === firstBadge.slug),
        });
      }
    });
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const updated = await apiFetch<MeProfile>("/me", {
        method: "PATCH",
        body: {
          display_name: displayName,
          preferred_track: preferredTrack.trim() ? preferredTrack.trim() : null,
        },
      });
      setMe(updated);
      setUser(updated);
      pushToast("success", "Loadout Updated");
    } catch (err) {
      pushToast("error", "Update failed", err instanceof ApiClientError ? err.message : "");
    } finally {
      setSaving(false);
    }
  };

  const rank = computePlayerRank(me?.total_xp ?? 0);
  const activeCrest = CREST_OPTIONS.find((c) => c.id === selectedCrest) ?? CREST_OPTIONS[0];
  const CrestIcon = activeCrest.icon;
  const passedTotal = (progress?.tracks || []).reduce((acc, t) => acc + t.passed_levels, 0);

  return (
    <div className="space-y-6">
      <div>
        <span className="font-mono text-[11px] uppercase tracking-widest text-accent">
          // OPERATOR ARMORY
        </span>
        <h1 className="mt-1 font-display text-2xl font-bold uppercase tracking-wide">
          Character Sheet & Badge Vault
        </h1>
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Left: RPG Character Sheet (Reference Image #4 Concept) */}
        <Card accent className="lg:col-span-4 space-y-5">
          <div className="flex flex-col items-center text-center space-y-2 border-b border-borderSubtle pb-5">
            <div
              className={`flex h-24 w-24 items-center justify-center rounded-full border-2 border-white/25 bg-gradient-to-br ${activeCrest.style} shadow-glowViolet`}
            >
              <CrestIcon className="h-10 w-10 text-white" />
            </div>
            <span className="font-display text-lg font-bold text-txt-primary">
              {me?.display_name || me?.email}
            </span>
            <Badge tone={rank.badgeTone}>
              LVL {rank.level} · {rank.tier}
            </Badge>
          </div>

          <div className="space-y-2 font-mono text-xs">
            {[
              { label: "TOTAL ARENA XP", val: `${me?.total_xp ?? 0}` },
              { label: "MISSIONS CLEARED", val: `${passedTotal}` },
              { label: "CURRENT STREAK", val: `${me?.current_streak ?? 0} DAYS` },
              { label: "MAX STREAK", val: `${me?.longest_streak ?? 0} DAYS` },
              { label: "TIMER SHIELD", val: `${me?.active_accommodation_multiplier || "1.00"}x` },
            ].map((row) => (
              <div
                key={row.label}
                className="flex items-center justify-between border-b border-borderSubtle/60 py-1.5"
              >
                <span className="text-txt-muted">{row.label}</span>
                <span className="font-bold text-accent tabular-nums">{row.val}</span>
              </div>
            ))}
          </div>

          <form onSubmit={handleSave} className="space-y-3 pt-1">
            <Input
              label="Callsign / Display Name"
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
            />
            <Input
              label="Primary Track Slug"
              placeholder="e.g. python, django, cs-09"
              value={preferredTrack}
              onChange={(e) => setPreferredTrack(e.target.value)}
            />
            <Button type="submit" className="w-full" loading={saving}>
              Save Armory Profile
            </Button>
          </form>
        </Card>

        {/* Right: Avatar Crest Picker + Badge Grid + Shards */}
        <div className="space-y-6 lg:col-span-8">
          <Card className="space-y-3">
            <h2 className="font-display text-sm font-bold uppercase tracking-wider">
              Select Operator Crest
            </h2>
            <div className="grid grid-cols-4 gap-3">
              {CREST_OPTIONS.map((c) => {
                const Icon = c.icon;
                const active = selectedCrest === c.id;
                return (
                  <button
                    key={c.id}
                    type="button"
                    onClick={() => setSelectedCrest(c.id)}
                    className={`hud-chamfer-sm flex flex-col items-center gap-1.5 border p-3 transition-all ${
                      active
                        ? "border-accent bg-accent-soft text-accent shadow-glowCyan"
                        : "border-borderSubtle bg-codeBg text-txt-secondary hover:border-borderDefault"
                    }`}
                  >
                    <Icon className="h-5 w-5" />
                    <span className="font-mono text-[10px] font-bold uppercase">{c.label}</span>
                  </button>
                );
              })}
            </div>
          </Card>

          <Card className="space-y-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Trophy className="h-4 w-4 text-accent-gold" />
                <h2 className="font-display text-sm font-bold uppercase tracking-wider">
                  Badge Armory ({achievements?.earned.length ?? 0} Unlocked)
                </h2>
              </div>
              <span className="font-mono text-[11px] text-txt-muted">Click badge to inspect lore</span>
            </div>

            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
              {(achievements?.earned || []).map((a) => (
                <button
                  key={a.slug}
                  type="button"
                  onClick={() =>
                    setInspectedBadge({
                      title: a.title,
                      description: a.description,
                      xp_reward: a.xp_reward,
                      earned: true,
                    })
                  }
                  className="hud-chamfer-sm border border-accent-gold/60 bg-accent-goldSoft p-3 text-left transition-transform hover:scale-[1.02] shadow-glowGold"
                >
                  <div className="flex items-center justify-between">
                    <Award className="h-5 w-5 text-accent-gold" />
                    <span className="font-mono text-[10px] font-bold text-status-pass">+{a.xp_reward} XP</span>
                  </div>
                  <p className="mt-2 font-display text-xs font-bold uppercase text-txt-primary truncate">
                    {a.title}
                  </p>
                  <span className="inline-flex items-center gap-1 font-mono text-[9px] text-status-pass">
                    <CheckCircle2 className="h-3 w-3" /> EQUIPPED
                  </span>
                </button>
              ))}

              {(achievements?.locked || []).map((a) => (
                <button
                  key={a.slug}
                  type="button"
                  onClick={() =>
                    setInspectedBadge({
                      title: a.title,
                      description: a.description,
                      xp_reward: a.xp_reward,
                      earned: false,
                    })
                  }
                  className="hud-chamfer-sm border border-borderSubtle bg-codeBg p-3 text-left opacity-65 hover:opacity-90"
                >
                  <div className="flex items-center justify-between">
                    <Lock className="h-4 w-4 text-txt-muted" />
                    <span className="font-mono text-[10px] text-txt-muted">+{a.xp_reward} XP</span>
                  </div>
                  <p className="mt-2 font-display text-xs font-bold uppercase text-txt-secondary truncate">
                    {a.title}
                  </p>
                  <span className="font-mono text-[9px] text-txt-muted">ENCRYPTED</span>
                </button>
              ))}
            </div>

            {inspectedBadge && (
              <div className="hud-chamfer-sm border border-accent/45 bg-codeBg p-3.5">
                <div className="flex items-center justify-between">
                  <span className="font-display text-xs font-bold uppercase text-accent">
                    {inspectedBadge.title}
                  </span>
                  <Badge tone={inspectedBadge.earned ? "pass" : "locked"}>
                    {inspectedBadge.earned ? "UNLOCKED" : `LOCKED · +${inspectedBadge.xp_reward} XP`}
                  </Badge>
                </div>
                <p className="mt-1 text-xs text-txt-secondary">{inspectedBadge.description}</p>
              </div>
            )}

            {/* Shard / Inventory Bar (Concept from Reference Image #4 bottom) */}
            <div className="grid grid-cols-4 gap-3 border-t border-borderSubtle pt-4 text-center">
              <div className="rounded-sm border border-cyan-500/30 bg-cyan-500/10 p-2.5">
                <Sparkles className="mx-auto h-4 w-4 text-accent" />
                <p className="mt-1 font-display text-lg font-bold">{progress?.tracks.length ?? 0}</p>
                <span className="font-mono text-[9px] text-txt-muted">ACTIVE TREES</span>
              </div>
              <div className="rounded-sm border border-emerald-500/30 bg-emerald-500/10 p-2.5">
                <CheckCircle2 className="mx-auto h-4 w-4 text-status-pass" />
                <p className="mt-1 font-display text-lg font-bold">{passedTotal}</p>
                <span className="font-mono text-[9px] text-txt-muted">CLEARED</span>
              </div>
              <div className="rounded-sm border border-violet-500/30 bg-violet-500/10 p-2.5">
                <Trophy className="mx-auto h-4 w-4 text-accent-neon" />
                <p className="mt-1 font-display text-lg font-bold">{achievements?.earned.length ?? 0}</p>
                <span className="font-mono text-[9px] text-txt-muted">TROPHIES</span>
              </div>
              <div className="rounded-sm border border-rose-500/30 bg-rose-500/10 p-2.5">
                <Flame className="mx-auto h-4 w-4 text-accent-crimson" />
                <p className="mt-1 font-display text-lg font-bold">{me?.current_streak ?? 0}</p>
                <span className="font-mono text-[9px] text-txt-muted">STREAK</span>
              </div>
            </div>
          </Card>
        </div>
      </div>
    </div>
  );
}

export function SettingsPage() {
  const { theme, setTheme, editorFontSize, setEditorFontSize } = useUiPrefsStore();

  return (
    <div className="max-w-2xl space-y-6">
      <div>
        <span className="font-mono text-[11px] uppercase tracking-widest text-accent">
          // SYSTEM CALIBRATION
        </span>
        <h1 className="mt-1 font-display text-2xl font-bold uppercase tracking-wide">
          HUD & Terminal Config
        </h1>
      </div>

      <Card className="space-y-5">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="font-display text-sm font-bold uppercase">Arena Lighting Mode</h2>
            <p className="text-xs text-txt-secondary">
              Cosmic Dark HUD is tuned for multi-hour bug hunts.
            </p>
          </div>
          <div className="flex gap-2">
            <Button
              variant={theme === "dark" ? "primary" : "secondary"}
              size="sm"
              onClick={() => setTheme("dark")}
            >
              <Moon className="h-3.5 w-3.5" /> Dark HUD
            </Button>
            <Button
              variant={theme === "light" ? "primary" : "secondary"}
              size="sm"
              onClick={() => setTheme("light")}
            >
              <Sun className="h-3.5 w-3.5" /> Daylight
            </Button>
          </div>
        </div>

        <div className="border-t border-borderSubtle pt-4">
          <div className="flex items-center justify-between gap-4">
            <div>
              <h2 className="font-display text-sm font-bold uppercase">Code Terminal Scale</h2>
              <p className="text-xs text-txt-secondary">
                Controls Monaco Evidence Viewer text size ({editorFontSize}px).
              </p>
            </div>
            <input
              type="range"
              min={12}
              max={20}
              value={editorFontSize}
              onChange={(e) => setEditorFontSize(Number(e.target.value))}
              className="w-40 accent-[#8B5CF6]"
            />
          </div>
        </div>
      </Card>
    </div>
  );
}
