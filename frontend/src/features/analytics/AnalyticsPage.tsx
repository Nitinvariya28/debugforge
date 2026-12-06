import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Swords } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  PolarAngleAxis,
  PolarGrid,
  Radar,
  RadarChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { apiFetch } from "@/lib/apiClient";
import type { AnalyticsResponse, ProgressResponse } from "@/lib/types";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Skeleton } from "@/components/ui/Modal";

export function AnalyticsPage() {
  const [analytics, setAnalytics] = useState<AnalyticsResponse | null>(null);
  const [progress, setProgress] = useState<ProgressResponse | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([
      apiFetch<AnalyticsResponse>("/me/analytics"),
      apiFetch<ProgressResponse>("/me/progress"),
    ])
      .then(([a, p]) => {
        setAnalytics(a);
        setProgress(p);
      })
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return <Skeleton className="h-80" />;
  }

  const categoryEntries = Object.entries(analytics?.category_mastery || {});
  const chartData = categoryEntries.map(([cat, score]) => ({
    category: cat.replace(/_/g, " ").slice(0, 16),
    masteryPct: Math.round(score * 100),
  }));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <span className="font-mono text-[11px] uppercase tracking-widest text-accent">
            // COMBAT SKILL GRAPH
          </span>
          <h1 className="mt-1 font-display text-2xl font-bold uppercase tracking-wide">
            Defect Mastery & Tech Web
          </h1>
        </div>
        <Link to="/tracks">
          <Button size="sm" variant="secondary">
            <Swords className="h-3.5 w-3.5" /> Practice Weak Skills
          </Button>
        </Link>
      </div>

      {/* Circular Mastery Ring Web (SkillArena Graph Concept) */}
      <Card accent className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-borderSubtle pb-3">
          <h2 className="font-display text-sm font-bold uppercase tracking-wider">
            Defect Class Mastery Nodes
          </h2>
          <div className="flex flex-wrap gap-3 font-mono text-[11px]">
            <span className="inline-flex items-center gap-1 text-status-pass">
              <span className="h-2 w-2 rounded-full bg-status-pass" /> Mastered (&gt;=80%)
            </span>
            <span className="inline-flex items-center gap-1 text-accent-blue">
              <span className="h-2 w-2 rounded-full bg-accent-blue" /> Proficient (65–79%)
            </span>
            <span className="inline-flex items-center gap-1 text-accent-gold">
              <span className="h-2 w-2 rounded-full bg-accent-gold" /> Learning (&lt;65%)
            </span>
          </div>
        </div>

        {categoryEntries.length === 0 ? (
          <p className="py-6 text-center text-xs text-txt-muted">
            Complete your first evaluation to populate your live Skill Graph rings.
          </p>
        ) : (
          <div className="flex flex-wrap items-center justify-center gap-6 py-4">
            {categoryEntries.map(([cat, raw]) => {
              const pct = Math.round(raw * 100);
              const circumference = 2 * Math.PI * 34;
              const strokeColor =
                pct >= 80
                  ? "var(--df-status-pass)"
                  : pct >= 65
                    ? "var(--df-accent-blue)"
                    : "var(--df-accent-gold)";
              const textTone =
                pct >= 80
                  ? "text-status-pass"
                  : pct >= 65
                    ? "text-accent-blue"
                    : "text-accent-gold";
              return (
                <div key={cat} className="flex flex-col items-center gap-2">
                  <div className="relative flex h-24 w-24 items-center justify-center rounded-full bg-codeBg">
                    <svg viewBox="0 0 80 80" className="h-24 w-24 -rotate-90">
                      <circle
                        cx="40"
                        cy="40"
                        r="34"
                        fill="none"
                        stroke="var(--df-border-default)"
                        strokeWidth="6"
                      />
                      <circle
                        cx="40"
                        cy="40"
                        r="34"
                        fill="none"
                        stroke={strokeColor}
                        strokeWidth="6"
                        strokeLinecap="round"
                        strokeDasharray={circumference}
                        strokeDashoffset={circumference * (1 - Math.max(0.03, pct / 100))}
                      />
                    </svg>
                    <span className={`absolute font-display text-lg font-bold tabular-nums ${textTone}`}>
                      {pct}%
                    </span>
                  </div>
                  <span className="max-w-[116px] truncate text-center font-mono text-[11px] capitalize text-txt-primary">
                    {cat.replace(/_/g, " ")}
                  </span>
                </div>
              );
            })}
          </div>
        )}
      </Card>

      <div className="grid gap-6 lg:grid-cols-12">
        <Card className="lg:col-span-5">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="font-display text-base font-bold uppercase tracking-wide">
              Tactical Skill Radar
            </h2>
            <Badge tone="cyan">10 AXES</Badge>
          </div>
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <RadarChart
                data={chartData.map((d) => ({ ...d, short: d.category.slice(0, 11) }))}
                outerRadius="64%"
                margin={{ top: 10, right: 20, bottom: 10, left: 20 }}
              >
                <PolarGrid stroke="var(--df-border-default)" />
                <PolarAngleAxis dataKey="short" tick={{ fill: "var(--df-text-secondary)", fontSize: 10 }} />
                <Radar dataKey="masteryPct" stroke="#8B5CF6" strokeWidth={2} fill="#22D3EE" fillOpacity={0.28} />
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
            </ResponsiveContainer>
          </div>
        </Card>

        <Card className="lg:col-span-7">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="font-display text-base font-bold uppercase tracking-wide">
              Mastery Distribution (%)
            </h2>
            <span className="font-mono text-[10px] text-status-pass">TARGET 70%</span>
          </div>
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData} margin={{ left: 0, right: 12, bottom: 32 }}>
                <defs>
                  <linearGradient id="dfAnalyticsBarGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#8B5CF6" />
                    <stop offset="100%" stopColor="#22D3EE" />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--df-border-subtle)" />
                <XAxis
                  dataKey="category"
                  tick={{ fill: "var(--df-text-secondary)", fontSize: 10 }}
                  angle={-22}
                  textAnchor="end"
                />
                <YAxis domain={[0, 100]} tick={{ fill: "var(--df-text-muted)", fontSize: 11 }} />
                <ReferenceLine y={70} stroke="var(--df-status-pass)" strokeDasharray="4 4" />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "var(--df-bg-surface)",
                    border: "1px solid var(--df-border-default)",
                    borderRadius: "6px",
                    fontSize: "12px",
                    color: "var(--df-text-primary)",
                  }}
                />
                <Bar dataKey="masteryPct" fill="url(#dfAnalyticsBarGrad)" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      <div className="grid gap-6 md:grid-cols-2">
        <Card className="space-y-3">
          <h2 className="font-display text-base font-bold uppercase tracking-wide">
            Vulnerable Areas & Cooldown Signals
          </h2>
          <div className="flex flex-wrap gap-2">
            {(analytics?.weak_categories || []).length === 0 ? (
              <p className="text-xs text-txt-secondary">No categories below 70% mastery.</p>
            ) : (
              analytics!.weak_categories.map((w) => (
                <Badge key={w} tone="high">
                  {w.replace(/_/g, " ")}
                </Badge>
              ))
            )}
          </div>
          {(analytics?.three_fail_levels || []).length > 0 && (
            <div className="space-y-1.5 border-t border-borderSubtle pt-3">
              <p className="font-mono text-xs font-bold text-sev-medium">3+ CONSECUTIVE FAILS:</p>
              {analytics!.three_fail_levels.map((item) => (
                <p key={`${item.track__slug}-${item.level__number}`} className="font-mono text-xs text-txt-secondary">
                  • {item.track__slug.toUpperCase()} // LEVEL {item.level__number}
                </p>
              ))}
            </div>
          )}
        </Card>

        <Card className="space-y-3">
          <h2 className="font-display text-base font-bold uppercase tracking-wide">
            Campaign Progress ({progress?.tracks.length || 0})
          </h2>
          <div className="space-y-3">
            {(progress?.tracks || []).map((t) => (
              <div key={t.slug} className="space-y-1">
                <div className="flex justify-between font-mono text-xs tabular-nums">
                  <span className="font-semibold text-txt-primary">{t.name}</span>
                  <span className="text-accent">
                    {t.passed_levels}/{t.total_levels}
                  </span>
                </div>
                <div className="h-2 overflow-hidden rounded-xs border border-borderSubtle bg-codeBg p-0.5">
                  <div
                    className="h-full btn-arena-gradient"
                    style={{
                      width: `${t.total_levels > 0 ? Math.round((t.passed_levels / t.total_levels) * 100) : 0}%`,
                    }}
                  />
                </div>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
}
