import { useEffect, useState } from "react";
import { AlertTriangle, Clock } from "lucide-react";
import { evaluateTimerState, formatCountdown, RemainingTimerState } from "@/lib/timerSync";

interface TimerBarProps {
  startedAtIso: string | null;
  deadlineAtIso: string | null;
  graceSeconds: number;
  serverOffsetMs: number;
  isProjectLevel: boolean;
  onResyncRequested?: () => void;
  onExpired?: () => void;
}

export function TimerBar({
  startedAtIso,
  deadlineAtIso,
  graceSeconds,
  serverOffsetMs,
  isProjectLevel,
  onResyncRequested,
  onExpired,
}: TimerBarProps) {
  const [state, setState] = useState<RemainingTimerState>(() =>
    evaluateTimerState({
      startedAtIso,
      deadlineAtIso,
      graceSeconds,
      serverOffsetMs,
      isProjectLevel,
    })
  );

  useEffect(() => {
    const tick = () => {
      const next = evaluateTimerState({
        startedAtIso,
        deadlineAtIso,
        graceSeconds,
        serverOffsetMs,
        isProjectLevel,
      });
      setState(next);
      if (next.expired && onExpired) {
        onExpired();
      }
    };
    tick();
    const timer = window.setInterval(tick, 1000);
    return () => window.clearInterval(timer);
  }, [startedAtIso, deadlineAtIso, graceSeconds, serverOffsetMs, isProjectLevel, onExpired]);

  useEffect(() => {
    if (!onResyncRequested) return;
    const syncTimer = window.setInterval(() => {
      onResyncRequested();
    }, 30000);
    return () => window.clearInterval(syncTimer);
  }, [onResyncRequested]);

  const badgeStyles: Record<RemainingTimerState["urgency"], string> = {
    NORMAL: "border-accent/45 bg-accent-soft text-accent shadow-glowCyan",
    WARNING_50: "border-accent-gold/55 bg-accent-goldSoft text-accent-gold shadow-glowGold",
    URGENT: "border-sev-critical/70 bg-accent-crimsonSoft text-sev-critical shadow-glowCrimson",
    GRACE: "border-sev-critical bg-accent-crimsonSoft text-sev-critical animate-pulse shadow-glowCrimson",
    EXPIRED: "border-sev-critical bg-accent-crimsonSoft text-sev-critical",
  };

  return (
    <div
      className={`hud-chamfer-sm inline-flex items-center gap-2.5 border px-3.5 py-1.5 text-xs font-medium transition-colors ${badgeStyles[state.urgency]}`}
      role="timer"
      aria-live="polite"
    >
      {state.urgency === "URGENT" || state.urgency === "GRACE" || state.urgency === "EXPIRED" ? (
        <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
      ) : (
        <Clock className="h-3.5 w-3.5 shrink-0" />
      )}
      <span className="font-mono tabular-nums text-[14px] font-bold tracking-wider">
        {state.expired ? "00:00" : formatCountdown(state.remainingSeconds)}
      </span>
      <span className="font-mono text-[10px] font-bold uppercase tracking-widest opacity-90">
        {state.inGraceWindow ? "GRACE" : state.expired ? "TIME UP" : "MISSION CLOCK"}
      </span>
    </div>
  );
}
