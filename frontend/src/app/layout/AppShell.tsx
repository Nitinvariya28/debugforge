import { useEffect, useState, type ReactNode } from "react";
import { NavLink, useNavigate } from "react-router-dom";
import {
  Activity,
  ChevronLeft,
  ChevronRight,
  Flame,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  Network,
  Radar,
  Shield,
  ShieldCheck,
  SlidersHorizontal,
  Sun,
  Swords,
  X,
  Zap,
} from "lucide-react";

import { useAuthStore } from "@/lib/authStore";
import { useUiPrefsStore } from "@/lib/themeStore";
import { apiFetch } from "@/lib/apiClient";
import { computePlayerRank } from "@/lib/rankSystem";
import type { MeProfile } from "@/lib/types";
import { Badge } from "@/components/ui/Badge";
import { BrandMark } from "@/components/ui/BrandMark";

const NAV_ITEMS = [
  { to: "/dashboard", label: "Arena HQ", icon: LayoutDashboard },
  { to: "/tracks", label: "Skill Tree", icon: Network },
  { to: "/analytics", label: "Skill Graph", icon: Radar },
  { to: "/activity", label: "Battle Log", icon: Activity },
  { to: "/profile", label: "Armory", icon: Shield },
  { to: "/settings", label: "HUD Config", icon: SlidersHorizontal },
];

export function AppShell({ children }: { children: ReactNode }) {
  const navigate = useNavigate();
  const { user, clearSession } = useAuthStore();
  const { theme, toggleTheme, sidebarCollapsed, toggleSidebar } = useUiPrefsStore();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [hudStats, setHudStats] = useState<{ xp: number; streak: number }>({ xp: 0, streak: 0 });

  useEffect(() => {
    let active = true;
    if (user) {
      apiFetch<MeProfile>("/me")
        .then((m) => {
          if (active) {
            setHudStats({ xp: m.total_xp || 0, streak: m.current_streak || 0 });
          }
        })
        .catch(() => {});
    }
    return () => {
      active = false;
    };
  }, [user]);

  const handleLogout = async () => {
    try {
      await apiFetch("/auth/logout", { method: "POST" });
    } catch {
      // ignore logout transport error
    } finally {
      clearSession();
      navigate("/login");
    }
  };

  const isStaff = user?.role === "ADMIN" || user?.role === "REVIEWER";
  const rank = computePlayerRank(hudStats.xp);

  const navContent = (
    <div className="flex flex-1 flex-col justify-between overflow-y-auto px-2.5 py-4">
      <nav className="flex flex-col gap-1">
        {!sidebarCollapsed && (
          <span className="mb-1.5 px-2.5 font-mono text-[10px] uppercase tracking-widest text-txt-muted">
            // LAUNCHER
          </span>
        )}
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              onClick={() => setMobileOpen(false)}
              className={({ isActive }) =>
                `hud-chamfer-sm relative flex items-center gap-3 border px-3 py-2.5 text-xs font-display font-bold uppercase tracking-wide transition-all ${
                  isActive
                    ? "border-accent-violet/60 bg-accent-violetSoft text-txt-primary shadow-glowViolet"
                    : "border-transparent text-txt-secondary hover:bg-elevated hover:text-txt-primary"
                }`
              }
            >
              {({ isActive }) => (
                <>
                  <Icon className={`h-4 w-4 shrink-0 ${isActive ? "text-accent" : "text-txt-muted"}`} />
                  {!sidebarCollapsed && <span>{item.label}</span>}
                </>
              )}
            </NavLink>
          );
        })}

        {isStaff && (
          <div className="mt-3 border-t border-borderSubtle pt-3">
            <NavLink
              to="/admin"
              onClick={() => setMobileOpen(false)}
              className={({ isActive }) =>
                `hud-chamfer-sm relative flex items-center gap-3 border px-3 py-2.5 text-xs font-display font-bold uppercase tracking-wide transition-all ${
                  isActive
                    ? "border-accent-gold/60 bg-accent-goldSoft text-accent-gold shadow-glowGold"
                    : "border-transparent text-txt-secondary hover:bg-elevated hover:text-accent-gold"
                }`
              }
            >
              <ShieldCheck className="h-4 w-4 shrink-0 text-accent-gold" />
              {!sidebarCollapsed && <span>Command Ops</span>}
            </NavLink>
          </div>
        )}
      </nav>

      {/* Bottom Persistent Player Level & XP Bar Widget (Launcher HUD) */}
      {user && !sidebarCollapsed && (
        <div className="mt-4 rounded-md border border-borderDefault bg-surface p-3 space-y-2.5 shadow-card">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full border-2 border-accent-violet bg-accent-violetSoft font-display text-sm font-bold text-accent-neon shadow-glowViolet">
              {rank.rankLetter}
            </div>
            <div className="min-w-0">
              <p className="truncate font-display text-xs font-bold uppercase text-txt-primary">
                Level {rank.level} · {rank.tier}
              </p>
              <p className="font-mono text-[10px] text-accent">
                {hudStats.xp.toLocaleString()} / {rank.nextRankXp.toLocaleString()} XP
              </p>
            </div>
          </div>
          <div className="h-1.5 w-full overflow-hidden rounded-full bg-codeBg">
            <div
              className="h-full btn-arena-gradient transition-all duration-500"
              style={{ width: `${Math.max(8, rank.progressPct)}%` }}
            />
          </div>
        </div>
      )}
    </div>
  );

  return (
    <div className="min-h-screen bg-canvas text-txt-primary arena-bg flex flex-col">
      {/* 56px Gaming Launcher Top Bar */}
      <header className="sticky top-0 z-30 flex h-14 items-center justify-between border-b border-borderDefault bg-primaryBg/90 px-4 backdrop-blur-md">
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={() => setMobileOpen(!mobileOpen)}
            className="rounded-xs border border-borderDefault p-1.5 text-txt-secondary hover:border-accent hover:text-accent md:hidden"
            aria-label="Toggle navigation"
          >
            {mobileOpen ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
          </button>
          <NavLink to="/dashboard" className="flex items-center gap-2.5">
            <BrandMark className="h-8 w-8" />
            <span className="font-display text-base font-bold uppercase tracking-wider text-txt-primary">
              DebugForge
            </span>
          </NavLink>
        </div>

        <div className="flex items-center gap-2.5">
          {user && (
            <div className="hidden md:flex items-center gap-3 hud-chamfer-sm border border-borderDefault bg-surface px-3 py-1">
              <Badge tone={rank.badgeTone}>
                {rank.rankLetter}-RANK · LVL {rank.level}
              </Badge>
              <span className="flex items-center gap-1 font-mono text-[11px] font-bold text-accent">
                <Zap className="h-3.5 w-3.5" /> {hudStats.xp} XP
              </span>
              <span className="flex items-center gap-1 font-mono text-[11px] font-bold text-sev-high">
                <Flame className="h-3.5 w-3.5" /> {hudStats.streak}d
              </span>
            </div>
          )}

          <NavLink to="/tracks" className="hidden sm:block">
            <span className="hud-chamfer-sm btn-arena-gradient inline-flex h-8 items-center gap-1.5 px-3 font-display text-[11px] font-bold uppercase tracking-wider text-white shadow-glowViolet hover:brightness-110">
              <Swords className="h-3.5 w-3.5" /> Enter Arena
            </span>
          </NavLink>

          <button
            type="button"
            onClick={toggleTheme}
            className="flex h-8 w-8 items-center justify-center rounded-sm border border-borderDefault bg-surface text-txt-secondary hover:border-accent hover:text-accent"
            aria-label="Toggle color theme"
          >
            {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          </button>

          {user && (
            <div className="hidden lg:flex items-center gap-2 rounded-sm border border-borderDefault bg-surface px-2.5 py-1">
              <span className="h-2 w-2 rounded-full bg-status-pass" />
              <span className="text-xs font-medium text-txt-primary">
                {user.display_name || user.email}
              </span>
              {user.role !== "LEARNER" && <Badge tone="medium">{user.role}</Badge>}
            </div>
          )}

          <button
            type="button"
            onClick={handleLogout}
            className="inline-flex h-8 items-center gap-1.5 rounded-sm border border-borderDefault bg-surface px-2.5 font-mono text-[11px] font-semibold uppercase text-txt-secondary hover:border-sev-critical hover:text-sev-critical"
          >
            <LogOut className="h-3.5 w-3.5" />
            <span className="hidden sm:inline">Logout</span>
          </button>
        </div>
      </header>

      <div className="flex flex-1">
        {/* Desktop Collapsible Launcher Sidebar */}
        <aside
          className={`hidden md:flex flex-col border-r border-borderDefault bg-primaryBg/95 transition-all duration-150 ${
            sidebarCollapsed ? "w-16" : "w-60"
          }`}
        >
          {navContent}
          <div className="border-t border-borderSubtle p-2.5">
            <button
              type="button"
              onClick={toggleSidebar}
              className="flex w-full items-center justify-center gap-2 rounded-xs py-2 font-mono text-[11px] uppercase text-txt-muted hover:bg-elevated hover:text-accent"
              aria-label="Collapse sidebar"
            >
              {sidebarCollapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
              {!sidebarCollapsed && <span>Minimize HUD</span>}
            </button>
          </div>
        </aside>

        {/* Mobile Drawer */}
        {mobileOpen && (
          <div className="fixed inset-0 top-14 z-40 flex md:hidden">
            <div className="w-64 border-r border-borderDefault bg-primaryBg flex flex-col">
              {navContent}
            </div>
            <div className="flex-1 bg-black/70" onClick={() => setMobileOpen(false)} />
          </div>
        )}

        {/* Main Content Viewport */}
        <main className="flex-1 overflow-x-hidden">
          <div className="mx-auto max-w-7xl px-4 py-6 sm:px-6">{children}</div>
        </main>
      </div>
    </div>
  );
}
