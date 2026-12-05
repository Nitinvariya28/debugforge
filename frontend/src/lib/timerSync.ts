export function computeServerOffsetMs(serverNowIso: string, clientNowMs: number = Date.now()): number {
  const serverMs = Date.parse(serverNowIso);
  if (Number.isNaN(serverMs)) return 0;
  return serverMs - clientNowMs;
}

export interface RemainingTimerState {
  remainingSeconds: number;
  inGraceWindow: boolean;
  expired: boolean;
  elapsedRatio: number;
  urgency: "NORMAL" | "WARNING_50" | "URGENT" | "GRACE" | "EXPIRED";
}

export function evaluateTimerState({
  startedAtIso,
  deadlineAtIso,
  graceSeconds,
  serverOffsetMs,
  isProjectLevel,
  clientNowMs = Date.now(),
}: {
  startedAtIso: string | null;
  deadlineAtIso: string | null;
  graceSeconds: number;
  serverOffsetMs: number;
  isProjectLevel: boolean;
  clientNowMs?: number;
}): RemainingTimerState {
  if (!deadlineAtIso) {
    return { remainingSeconds: 0, inGraceWindow: false, expired: false, elapsedRatio: 0, urgency: "NORMAL" };
  }
  const serverNow = clientNowMs + serverOffsetMs;
  const deadlineMs = Date.parse(deadlineAtIso);
  const startedMs = startedAtIso ? Date.parse(startedAtIso) : deadlineMs;
  const totalMs = Math.max(1, deadlineMs - startedMs);
  const elapsedRatio = Math.min(1, Math.max(0, (serverNow - startedMs) / totalMs));

  const diffSec = Math.floor((deadlineMs - serverNow) / 1000);
  if (diffSec <= -graceSeconds) {
    return { remainingSeconds: 0, inGraceWindow: false, expired: true, elapsedRatio: 1, urgency: "EXPIRED" };
  }
  if (diffSec < 0) {
    return {
      remainingSeconds: graceSeconds + diffSec,
      inGraceWindow: true,
      expired: false,
      elapsedRatio: 1,
      urgency: "GRACE",
    };
  }

  const urgentCutoff = isProjectLevel ? 900 : 120; // 15m for L11-15, 2m for L1-10
  const warnCutoff = isProjectLevel ? 3600 : 600; // 1h for L11-15, 10m for L1-10
  let urgency: RemainingTimerState["urgency"] = "NORMAL";
  if (diffSec <= urgentCutoff) {
    urgency = "URGENT";
  } else if (diffSec <= warnCutoff || elapsedRatio >= 0.5) {
    urgency = "WARNING_50";
  }

  return {
    remainingSeconds: diffSec,
    inGraceWindow: false,
    expired: false,
    elapsedRatio,
    urgency,
  };
}

export function formatCountdown(totalSeconds: number): string {
  const sec = Math.max(0, Math.floor(totalSeconds));
  const h = Math.floor(sec / 3600);
  const m = Math.floor((sec % 3600) / 60);
  const s = sec % 60;
  const pad = (n: number) => String(n).padStart(2, "0");
  return h > 0 ? `${pad(h)}:${pad(m)}:${pad(s)}` : `${pad(m)}:${pad(s)}`;
}
