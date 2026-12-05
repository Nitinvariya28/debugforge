import type { ReactNode } from "react";

export type BadgeTone =
  | "neutral"
  | "pass"
  | "cyan"
  | "blue"
  | "critical"
  | "high"
  | "medium"
  | "low"
  | "locked";

const TONE_MAP: Record<BadgeTone, string> = {
  neutral: "bg-elevated text-txt-secondary border-borderDefault",
  pass: "bg-emerald-500/12 text-status-pass border-status-pass/40",
  cyan: "bg-accent-soft text-accent border-accent/45",
  blue: "bg-blue-500/12 text-accent-blue border-accent-blue/40",
  critical: "bg-accent-crimsonSoft text-sev-critical border-sev-critical/45",
  high: "bg-orange-500/14 text-sev-high border-sev-high/45",
  medium: "bg-accent-goldSoft text-sev-medium border-sev-medium/45",
  low: "bg-sky-500/12 text-sev-low border-sev-low/40",
  locked: "bg-canvas text-txt-muted border-borderSubtle",
};

export function Badge({
  tone = "neutral",
  className = "",
  children,
}: {
  tone?: BadgeTone;
  className?: string;
  children: ReactNode;
}) {
  return (
    <span
      className={`hud-chamfer-sm inline-flex items-center gap-1 border px-2.5 py-0.5 font-mono text-[10px] font-semibold uppercase tracking-wider leading-4 ${TONE_MAP[tone]} ${className}`}
    >
      {children}
    </span>
  );
}

export function SeverityPill({ severity }: { severity: string }) {
  const norm = severity.toLowerCase();
  const tone: BadgeTone =
    norm === "critical"
      ? "critical"
      : norm === "high"
        ? "high"
        : norm === "medium"
          ? "medium"
          : "low";
  return <Badge tone={tone}>{severity}</Badge>;
}
