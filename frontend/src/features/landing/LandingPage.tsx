import { useState } from "react";
import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import {
  ArrowRight,
  CheckCircle2,
  ChevronsRight,
  Crosshair,
  Flame,
  Lock,
  Moon,
  ShieldAlert,
  Skull,
  Sparkles,
  Sun,
  Swords,
  Target,
  Trophy,
  Zap,
} from "lucide-react";

import { useAuthStore } from "@/lib/authStore";
import { useUiPrefsStore } from "@/lib/themeStore";
import { Button } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { BrandMark } from "@/components/ui/BrandMark";

const SNIPPET_LINES = [
  "def refund_order(order_id: int, gateway) -> dict:",
  "    order = Order.objects.get(pk=order_id)",
  "    if order.status == 'REFUNDED':",
  "        return {'status': 'already_refunded'}",
  "",
  "    tx = gateway.refund(order.charge_id, amount=order.total)",
  "    order.status = 'REFUNDED'",
  "    order.save(update_fields=['status'])",
  "    return {'status': 'ok', 'tx': tx.id}",
];

const HYPOTHESES = [
  { id: "toctou", label: "TOCTOU / Missing Row Lock", correct: true },
  { id: "sqli", label: "SQL Injection in lookup", correct: false },
  { id: "nplus1", label: "N+1 Query Loop", correct: false },
] as const;

const HEX_TIERS = [
  {
    id: 0,
    num: "01",
    code: "SKIRMISH",
    levels: "L1 – L5",
    count: "5 / 5",
    color: "from-cyan-500/30 to-blue-600/30 border-accent text-accent",
    ring: "border-accent/50",
    title: "Foundation Hunts & Trace Triage",
    summary: "15–30m static single-file mysteries with AI Hint Drones to hone root-cause precision.",
    xp: "+80 to +140 XP",
  },
  {
    id: 1,
    num: "02",
    code: "TACTICAL OPS",
    levels: "L6 – L10",
    count: "5 / 5",
    color: "from-violet-600/35 to-fuchsia-600/30 border-accent-neon text-accent-neon",
    ring: "border-accent-violet/60",
    title: "Concurrency, Auth & Slow Queries",
    summary: "Multi-file deadlock traps, IDORs, N+1 loops, and mandatory Critical Gate checks.",
    xp: "+180 to +300 XP",
  },
  {
    id: 2,
    num: "03",
    code: "RAID BOSS",
    levels: "L11 – L15",
    count: "BOSS TIER",
    color: "from-rose-600/35 to-amber-500/30 border-accent-crimson text-accent-crimson",
    ring: "border-accent-crimson/60",
    title: "Watermarked Repos & L15 Chains",
    summary: "4–10h full-project audits scored via 3-pass median consensus and causal finding chains.",
    xp: "+500 to +1200 XP",
  },
];

const SKILL_GRAPH_PREVIEW = [
  { name: "Python", pct: 94, status: "MASTERED" },
  { name: "PostgreSQL", pct: 86, status: "PROFICIENT" },
  { name: "Django DRF", pct: 78, status: "PROFICIENT" },
  { name: "React / TS", pct: 64, status: "LEARNING" },
  { name: "CS-09 Fullstack", pct: 0, status: "LOCKED" },
];

export function LandingPage() {
  const { user } = useAuthStore();
  const { theme, toggleTheme } = useUiPrefsStore();

  const [selectedLine, setSelectedLine] = useState<number>(6);
  const [selectedHypothesis, setSelectedHypothesis] = useState<string>("toctou");
  const [simResult, setSimResult] = useState<"IDLE" | "WIN" | "MISS">("IDLE");
  const [activeTierIdx, setActiveTierIdx] = useState<number>(1);

  const runSimulation = () => {
    const lineHit = selectedLine >= 5 && selectedLine <= 8;
    const hypHit = selectedHypothesis === "toctou";
    setSimResult(lineHit && hypHit ? "WIN" : "MISS");
  };

  const activeTier = HEX_TIERS[activeTierIdx];

  return (
    <div className="min-h-screen bg-canvas text-txt-primary arena-bg">
      {/* 60px Cosmic Arena Header */}
      <header className="sticky top-0 z-30 border-b border-borderDefault bg-primaryBg/90 backdrop-blur-md">
        <div className="mx-auto flex h-[60px] max-w-7xl items-center justify-between px-4 sm:px-6">
          <Link to="/" className="flex items-center gap-3">
            <BrandMark className="h-8 w-8" />
            <div className="flex flex-col">
              <span className="font-display text-base font-bold uppercase tracking-wider leading-none">
                DebugForge
              </span>
              <span className="mt-0.5 flex items-center gap-1.5 font-mono text-[10px] text-accent">
                <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-status-pass" />
                SKILL ARENA // 25 TRACKS
              </span>
            </div>
          </Link>

          <div className="flex items-center gap-2.5">
            <button
              type="button"
              onClick={toggleTheme}
              className="flex h-8 w-8 items-center justify-center rounded-sm border border-borderDefault bg-surface text-txt-secondary hover:border-accent hover:text-accent"
              aria-label="Toggle theme"
            >
              {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
            {user ? (
              <Link to="/dashboard">
                <Button size="sm">Enter HQ</Button>
              </Link>
            ) : (
              <>
                <Link to="/login">
                  <Button variant="secondary" size="sm">
                    Player Login
                  </Button>
                </Link>
                <Link to="/register">
                  <Button size="sm">
                    Enter Arena <ArrowRight className="h-3.5 w-3.5" />
                  </Button>
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      {/* Hero: Monumental Typography + Playable Live Code Simulator */}
      <section className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:py-16 overflow-x-hidden">
        <div className="grid items-center gap-8 lg:gap-10 lg:grid-cols-12">
          <motion.div
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.4 }}
            className="min-w-0 space-y-6 lg:col-span-5"
          >
            <div className="inline-flex items-center gap-2 hud-chamfer-sm border border-accent-violet/50 bg-accent-violetSoft px-3 py-1.5 shadow-glowViolet">
              <Swords className="h-3.5 w-3.5 text-accent" />
              <span className="font-mono text-[11px] font-semibold uppercase tracking-wider text-txt-primary">
                Competitive Debugging Arena
              </span>
            </div>

            <h1 className="font-display text-4xl font-bold uppercase tracking-wide text-txt-primary sm:text-5xl sm:leading-[1.06]">
              Hunt Real Bugs.
              <br />
              <span className="bg-gradient-to-r from-violet-400 via-cyan-300 to-emerald-400 bg-clip-text text-transparent">
                Level Up Your Rank.
              </span>
            </h1>

            <p className="text-sm leading-relaxed text-txt-secondary sm:text-[15px]">
              Conquer interactive Skill Trees, unlock hexagonal Campaign Maps, and audit live
              production incidents under authoritative server clocks—with zero test-runner shortcuts.
            </p>

            <div className="flex flex-wrap items-center gap-3 pt-1">
              <Link to={user ? "/tracks" : "/register"}>
                <Button size="lg">
                  <Zap className="h-4 w-4" /> Start Campaign
                </Button>
              </Link>
              <a href="#hex-progression">
                <Button variant="secondary" size="lg">
                  <Trophy className="h-4 w-4 text-accent-gold" /> Explore Map
                </Button>
              </a>
            </div>

            <div className="grid grid-cols-3 gap-2.5 pt-2">
              <div className="hud-chamfer-sm border border-borderDefault bg-surface/90 p-3">
                <span className="font-mono text-[10px] uppercase text-txt-muted">Tech Trees</span>
                <p className="font-display text-xl font-bold text-accent">25 TRACKS</p>
              </div>
              <div className="hud-chamfer-sm border border-borderDefault bg-surface/90 p-3">
                <span className="font-mono text-[10px] uppercase text-txt-muted">Tiers</span>
                <p className="font-display text-xl font-bold text-accent-neon">LVL 1–15</p>
              </div>
              <div className="hud-chamfer-sm border border-borderDefault bg-surface/90 p-3">
                <span className="font-mono text-[10px] uppercase text-txt-muted">Boss Mode</span>
                <p className="font-display text-xl font-bold text-accent-gold">ZIP RAIDS</p>
              </div>
            </div>
          </motion.div>

          {/* Right: Playable Code & Test Simulator */}
          <motion.div
            initial={{ opacity: 0, scale: 0.98 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ duration: 0.45, delay: 0.08 }}
            className="min-w-0 lg:col-span-7"
          >
            <div className="hud-chamfer border border-accent-violet/55 bg-surface shadow-modal">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-borderDefault bg-primaryBg px-4 py-2.5">
                <div className="flex items-center gap-2">
                  <Crosshair className="h-4 w-4 animate-pulse text-accent-crimson" />
                  <span className="font-display text-xs font-bold uppercase tracking-wider text-txt-primary">
                    orders/refund.py // Interactive Bug Hunt
                  </span>
                </div>
                <Badge tone="cyan">CLICK A SUSPECT LINE</Badge>
              </div>

              <div className="border-b border-borderDefault bg-codeBg py-3 font-mono text-xs leading-6">
                {SNIPPET_LINES.map((line, idx) => {
                  const lineNo = idx + 1;
                  const targeted = selectedLine === lineNo;
                  return (
                    <button
                      key={lineNo}
                      type="button"
                      onClick={() => {
                        setSelectedLine(lineNo);
                        setSimResult("IDLE");
                      }}
                      className={`group flex w-full items-center gap-3 px-4 text-left transition-colors ${
                        targeted
                          ? "border-l-2 border-accent bg-accent-soft text-txt-primary"
                          : "border-l-2 border-transparent text-txt-secondary hover:bg-elevated/60 hover:text-txt-primary"
                      }`}
                    >
                      <span
                        className={`w-5 select-none text-right tabular-nums ${
                          targeted ? "font-bold text-accent" : "text-txt-muted"
                        }`}
                      >
                        {lineNo}
                      </span>
                      <span className="flex-1 whitespace-pre overflow-x-auto">{line || " "}</span>
                      {targeted && (
                        <span className="inline-flex items-center gap-1 font-mono text-[10px] font-bold uppercase text-accent">
                          <Target className="h-3 w-3" /> LOCKED
                        </span>
                      )}
                    </button>
                  );
                })}
              </div>

              <div className="space-y-3 bg-surface p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-mono text-[11px] uppercase tracking-wider text-txt-muted">
                    Target: <strong className="text-accent">orders/refund.py:{selectedLine}</strong>
                  </span>
                  <span className="font-mono text-[11px] text-accent-gold">BOUNTY: +150 XP</span>
                </div>

                <div className="grid gap-2 sm:grid-cols-3">
                  {HYPOTHESES.map((h) => {
                    const active = selectedHypothesis === h.id;
                    return (
                      <button
                        key={h.id}
                        type="button"
                        onClick={() => {
                          setSelectedHypothesis(h.id);
                          setSimResult("IDLE");
                        }}
                        className={`hud-chamfer-sm border px-3 py-2 text-left font-mono text-[11px] transition-all ${
                          active
                            ? "border-accent-violet bg-accent-violetSoft text-txt-primary shadow-glowViolet"
                            : "border-borderDefault bg-codeBg text-txt-secondary hover:border-accent/60"
                        }`}
                      >
                        {h.label}
                      </button>
                    );
                  })}
                </div>

                <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
                  <Button onClick={runSimulation} size="md">
                    <Sparkles className="h-3.5 w-3.5" /> Fire Evaluation
                  </Button>

                  {simResult === "WIN" && (
                    <motion.div
                      initial={{ opacity: 0, x: 10 }}
                      animate={{ opacity: 1, x: 0 }}
                      className="flex items-center gap-2 font-mono text-xs font-bold text-status-pass"
                    >
                      <CheckCircle2 className="h-4 w-4" />
                      MISSION CLEARED · 96.5% · +150 XP!
                    </motion.div>
                  )}
                  {simResult === "MISS" && (
                    <motion.div
                      initial={{ opacity: 0, x: 10 }}
                      animate={{ opacity: 1, x: 0 }}
                      className="flex items-center gap-2 font-mono text-xs font-bold text-sev-critical"
                    >
                      <ShieldAlert className="h-4 w-4" />
                      CRITICAL GATE MISSED (42%) — Inspect line 6!
                    </motion.div>
                  )}
                </div>
              </div>
            </div>
          </motion.div>
        </div>
      </section>

      {/* Concept from Reference Image #2: Interactive 3-Hex Connected Progression Carousel */}
      <section id="hex-progression" className="relative overflow-hidden border-t border-borderDefault bg-primaryBg/80 py-14">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 space-y-8">
          <div className="text-center space-y-2">
            <span className="font-mono text-xs uppercase tracking-widest text-accent">
              // PROGRESSION CORES
            </span>
            <h2 className="font-display text-2xl font-bold uppercase tracking-wide sm:text-3xl">
              Three Connected Combat Tiers
            </h2>
          </div>

          {/* Interactive Connected Hex Nodes */}
          <div className="relative flex flex-col items-center justify-center gap-6 py-4 md:flex-row md:gap-4">
            {HEX_TIERS.map((tier, idx) => {
              const selected = activeTierIdx === idx;
              return (
                <div key={tier.id} className="flex flex-col items-center md:flex-row">
                  <button
                    type="button"
                    onClick={() => setActiveTierIdx(idx)}
                    className="group relative flex flex-col items-center focus:outline-none"
                  >
                    {/* Concentric Reactor Rings behind Active Hex */}
                    {selected && (
                      <motion.span
                        layoutId="hex-reactor-ring"
                        className={`absolute -inset-4 rounded-full border-2 border-dashed ${tier.ring} opacity-60 animate-spin`}
                        style={{ animationDuration: "18s" }}
                      />
                    )}
                    <div
                      className={`hud-hex relative flex h-36 w-36 flex-col items-center justify-center border-2 bg-gradient-to-br p-4 transition-all duration-300 ${
                        tier.color
                      } ${selected ? "scale-110 shadow-glowViolet" : "opacity-75 hover:opacity-100"}`}
                    >
                      <span className="font-mono text-[10px] font-bold text-txt-muted">
                        ACT {tier.num}
                      </span>
                      {idx === 0 && <Zap className="my-1.5 h-7 w-7" />}
                      {idx === 1 && <Flame className="my-1.5 h-7 w-7" />}
                      {idx === 2 && <Skull className="my-1.5 h-7 w-7" />}
                      <span className="font-display text-xs font-bold uppercase tracking-wider">
                        {tier.code}
                      </span>
                      <span className="mt-0.5 font-mono text-[10px] text-txt-primary">
                        {tier.levels}
                      </span>
                    </div>
                  </button>

                  {idx < HEX_TIERS.length - 1 && (
                    <div className="hidden md:flex items-center px-3 text-accent/70">
                      <div className="h-1 w-8 bg-gradient-to-r from-accent-violet to-accent" />
                      <ChevronsRight className="h-5 w-5 animate-pulse" />
                      <div className="h-1 w-8 bg-gradient-to-r from-accent to-accent-violet" />
                    </div>
                  )}
                </div>
              );
            })}
          </div>

          {/* Active Hex Tier Intel Readout */}
          <div className="hud-chamfer mx-auto max-w-3xl border border-accent-violet/50 bg-surface p-6 text-center shadow-glowViolet space-y-2">
            <div className="flex items-center justify-center gap-3">
              <Badge tone="cyan">{activeTier.levels}</Badge>
              <Badge tone="medium">{activeTier.xp}</Badge>
            </div>
            <h3 className="font-display text-xl font-bold uppercase text-txt-primary">
              {activeTier.title}
            </h3>
            <p className="text-sm text-txt-secondary">{activeTier.summary}</p>
          </div>

          {/* Concept from Reference Image #9: Skill Node Preview */}
          <div className="hud-chamfer border border-borderDefault bg-surface p-6 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <span className="font-mono text-[10px] uppercase tracking-widest text-accent-neon">
                  // YOUR TECH TREE PREVIEW
                </span>
                <h3 className="font-display text-lg font-bold uppercase">
                  Interactive Skill Graph & Mastery Rings
                </h3>
              </div>
              <Link to={user ? "/tracks" : "/register"}>
                <Button size="sm" variant="secondary">
                  Open Full Skill Map
                </Button>
              </Link>
            </div>

            <div className="flex flex-wrap items-center justify-around gap-4 py-2">
              {SKILL_GRAPH_PREVIEW.map((node) => {
                const ringStyle =
                  node.status === "MASTERED"
                    ? "border-status-pass text-status-pass shadow-glowPass"
                    : node.status === "PROFICIENT"
                      ? "border-accent text-accent shadow-glowCyan"
                      : node.status === "LEARNING"
                        ? "border-accent-gold text-accent-gold shadow-glowGold"
                        : "border-borderDefault text-txt-muted opacity-65";
                return (
                  <div key={node.name} className="flex flex-col items-center gap-1.5">
                    <div
                      className={`flex h-16 w-16 items-center justify-center rounded-full border-2 bg-codeBg font-mono text-sm font-bold ${ringStyle}`}
                    >
                      {node.status === "LOCKED" ? <Lock className="h-4 w-4" /> : `${node.pct}%`}
                    </div>
                    <span className="font-mono text-xs text-txt-primary">{node.name}</span>
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
