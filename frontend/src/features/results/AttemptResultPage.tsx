import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { motion } from "framer-motion";
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  EyeOff,
  Flag,
  Lock,
  ShieldAlert,
  Sparkles,
  Trophy,
  Unlock,
  XCircle,
} from "lucide-react";
import {
  PolarAngleAxis,
  PolarGrid,
  Radar,
  RadarChart,
  ResponsiveContainer,
  Tooltip,
} from "recharts";
import { apiFetch, ApiClientError } from "@/lib/apiClient";
import type { AttemptResult } from "@/lib/types";
import { Card } from "@/components/ui/Card";
import { Badge, SeverityPill } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Textarea } from "@/components/ui/Input";
import { Modal, Skeleton } from "@/components/ui/Modal";
import { useToastStore } from "@/components/ui/Toast";

export function AttemptResultPage() {
  const { id } = useParams<{ id: string }>();
  const pushToast = useToastStore((s) => s.push);
  const [result, setResult] = useState<AttemptResult | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [disputeOpen, setDisputeOpen] = useState(false);
  const [disputeReason, setDisputeReason] = useState("");
  const [disputing, setDisputing] = useState(false);
  const [telemetryView, setTelemetryView] = useState<"BARS" | "RADAR">("BARS");

  useEffect(() => {
    if (!id) return;
    setLoading(true);
    apiFetch<AttemptResult>(`/attempts/${id}/result`)
      .then((res) => setResult(res))
      .catch((err) => {
        setError(err instanceof ApiClientError ? err.message : "Could not load evaluation result.");
      })
      .finally(() => setLoading(false));
  }, [id]);

  const handleSubmitDispute = async () => {
    if (!result || disputeReason.trim().length < 10) return;
    setDisputing(true);
    try {
      await apiFetch(`/evaluations/${result.evaluation_id}/dispute`, {
        method: "POST",
        body: { reason_md: disputeReason.trim() },
      });
      pushToast("success", "Dispute filed for review.");
      setDisputeOpen(false);
      setResult((prev) => (prev ? { ...prev, can_dispute: false } : prev));
    } catch (err) {
      pushToast("error", err instanceof ApiClientError ? err.message : "Failed to file dispute.");
    } finally {
      setDisputing(false);
    }
  };

  if (loading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-32 w-full" />
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          <Skeleton className="h-64" />
          <Skeleton className="h-64" />
        </div>
      </div>
    );
  }

  if (error || !result) {
    return (
      <Card>
        <p className="text-sm font-medium text-sev-critical">{error || "Result unavailable."}</p>
        <Link to="/tracks" className="mt-4 inline-block">
          <Button variant="secondary">Back to Skill Trees</Button>
        </Link>
      </Card>
    );
  }

  const criteriaEntries = Object.entries(result.criteria_marks || {});
  const numericScore = Math.min(100, Math.max(0, Number(result.total_score) || 0));
  const circumference = 2 * Math.PI * 34;
  const matchRatioPct =
    result.matched_summary.total_reference_count > 0
      ? Math.round((result.matched_summary.matched_count / result.matched_summary.total_reference_count) * 100)
      : 0;
  const radarCriteriaData = criteriaEntries.map(([criterion, pct]) => ({
    criterion: criterion.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase()).slice(0, 14),
    pct: Number(Number(pct).toFixed(1)),
  }));

  return (
    <div className="space-y-6">
      {/* Animated Mission Verdict Banner */}
      <motion.div
        initial={{ opacity: 0, scale: 0.98 }}
        animate={{ opacity: 1, scale: 1 }}
        className={`hud-chamfer border p-6 ${
          result.passed
            ? "border-status-pass/60 bg-surface shadow-glowPass"
            : "border-sev-critical/60 bg-surface shadow-glowCrimson"
        }`}
      >
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex flex-wrap items-center gap-5">
            {/* Circular Verdict Score Ring */}
            <div className="flex flex-col items-center justify-center rounded-md border border-borderDefault bg-codeBg px-4 py-3">
              <div className="relative flex h-20 w-20 items-center justify-center">
                <svg viewBox="0 0 80 80" className="h-20 w-20 -rotate-90">
                  <circle
                    cx="40"
                    cy="40"
                    r="34"
                    fill="none"
                    stroke="var(--df-border-default)"
                    strokeWidth="6"
                  />
                  <motion.circle
                    cx="40"
                    cy="40"
                    r="34"
                    fill="none"
                    stroke={result.passed ? "var(--df-status-pass)" : "var(--df-sev-critical)"}
                    strokeWidth="6"
                    strokeLinecap="round"
                    strokeDasharray={circumference}
                    initial={{ strokeDashoffset: circumference }}
                    animate={{ strokeDashoffset: circumference * (1 - Math.max(0.03, numericScore / 100)) }}
                    transition={{ duration: 0.85, ease: "easeOut" }}
                  />
                </svg>
                <span
                  className={`absolute font-display text-lg font-bold tabular-nums ${
                    result.passed ? "text-status-pass" : "text-sev-critical"
                  }`}
                >
                  {Math.round(numericScore)}%
                </span>
              </div>
              <span className="mt-1 font-mono text-[10px] text-txt-muted">
                MATCHED {matchRatioPct}%
              </span>
            </div>

            <div className="space-y-2">
              <div className="flex flex-wrap items-center gap-2">
                <Badge tone={result.passed ? "pass" : "critical"}>
                  {result.passed ? <Trophy className="h-3 w-3" /> : <ShieldAlert className="h-3 w-3" />}
                  {result.passed ? "MISSION CLEARED // PASSED" : "MISSION FAILED // NEEDS RETRY"}
                </Badge>
                <span className="font-mono text-xs text-txt-muted">
                  ID {result.attempt_id.slice(0, 8).toUpperCase()}
                </span>
                {result.xp_awarded > 0 && (
                  <Badge tone="medium">
                    <Sparkles className="mr-1 h-3 w-3" />+{result.xp_awarded} XP EARNED
                  </Badge>
                )}
              </div>
              <h1 className="font-display text-3xl font-bold uppercase tracking-wide text-txt-primary">
                Final Score:{" "}
                <span className={`font-mono tabular-nums ${result.passed ? "text-status-pass" : "text-sev-critical"}`}>
                  {result.total_score}%
                </span>{" "}
                <span className="text-sm font-normal text-txt-muted">
                  (Pass Threshold {result.pass_mark}%)
                </span>
              </h1>
              <p className="font-mono text-xs text-txt-secondary">
                CONFIRMED TARGETS:{" "}
                <strong className="text-accent">
                  {result.matched_summary.matched_count} / {result.matched_summary.total_reference_count}
                </strong>{" "}
                reference findings matched
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            {result.can_dispute && (
              <Button variant="secondary" onClick={() => setDisputeOpen(true)}>
                <Flag className="h-4 w-4" /> Appeal Grade
              </Button>
            )}
            <Link to="/tracks">
              <Button variant={result.passed ? "primary" : "secondary"}>
                <ArrowLeft className="h-4 w-4" /> Skill Trees
              </Button>
            </Link>
          </div>
        </div>

        {result.gate_applied && (
          <div className="hud-chamfer-sm mt-4 flex items-start gap-2.5 border border-accent-gold/55 bg-accent-goldSoft p-3.5 text-xs text-accent-gold">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
            <div>
              <p className="font-display font-bold uppercase">Critical Finding Gate Applied</p>
              <p className="text-txt-secondary">
                A mandatory Critical/blocker finding was missed, capping total score below the pass mark.
              </p>
            </div>
          </div>
        )}
      </motion.div>

      {/* Rubric Breakdown & Tactical Debrief */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        <Card className="lg:col-span-6 space-y-4">
          <div className="flex items-center justify-between gap-2">
            <h2 className="font-display text-base font-bold uppercase tracking-wide text-txt-primary">
              Rubric Telemetry
            </h2>
            {criteriaEntries.length >= 3 && (
              <div className="flex items-center rounded-sm border border-borderDefault bg-codeBg p-0.5 font-mono text-[10px]">
                <button
                  type="button"
                  onClick={() => setTelemetryView("BARS")}
                  className={`rounded-xs px-2 py-0.5 font-semibold ${
                    telemetryView === "BARS" ? "bg-accent-soft text-accent" : "text-txt-muted hover:text-txt-primary"
                  }`}
                >
                  BARS
                </button>
                <button
                  type="button"
                  onClick={() => setTelemetryView("RADAR")}
                  className={`rounded-xs px-2 py-0.5 font-semibold ${
                    telemetryView === "RADAR" ? "bg-accent-soft text-accent" : "text-txt-muted hover:text-txt-primary"
                  }`}
                >
                  RADAR
                </button>
              </div>
            )}
          </div>
          {criteriaEntries.length === 0 ? (
            <p className="text-xs text-txt-muted">No criterion breakdown recorded.</p>
          ) : telemetryView === "RADAR" && criteriaEntries.length >= 3 ? (
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <RadarChart data={radarCriteriaData} outerRadius="64%" margin={{ top: 10, right: 20, bottom: 10, left: 20 }}>
                  <PolarGrid stroke="var(--df-border-default)" />
                  <PolarAngleAxis
                    dataKey="criterion"
                    tick={{ fill: "var(--df-text-secondary)", fontSize: 10 }}
                  />
                  <Radar
                    dataKey="pct"
                    stroke={result.passed ? "#34D399" : "#8B5CF6"}
                    strokeWidth={2}
                    fill={result.passed ? "#34D399" : "#22D3EE"}
                    fillOpacity={0.25}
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
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="space-y-3">
              {criteriaEntries.map(([criterion, pct]) => (
                <div key={criterion} className="space-y-1">
                  <div className="flex items-center justify-between font-mono text-xs">
                    <span className="uppercase text-txt-secondary">{criterion.replace(/_/g, " ")}</span>
                    <span className="font-bold text-txt-primary">{Number(pct).toFixed(1)}%</span>
                  </div>
                  <div className="h-2.5 w-full overflow-hidden rounded-xs border border-borderSubtle bg-codeBg p-0.5">
                    <div
                      className={`h-full transition-all ${
                        Number(pct) >= 75
                          ? "bg-status-pass"
                          : Number(pct) >= 50
                            ? "bg-accent-gold"
                            : "bg-sev-critical"
                      }`}
                      style={{ width: `${Math.min(100, Math.max(0, Number(pct)))}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card className="lg:col-span-6 space-y-4">
          <h2 className="font-display text-base font-bold uppercase tracking-wide text-txt-primary">
            After-Action Debrief
          </h2>

          {result.feedback?.notes && (
            <p className="rounded-sm border border-borderDefault bg-codeBg p-3 text-xs leading-relaxed text-txt-secondary">
              {result.feedback.notes}
            </p>
          )}

          {result.feedback?.strengths?.length > 0 && (
            <div>
              <p className="mb-1.5 font-mono text-[11px] font-bold uppercase tracking-wider text-status-pass">
                Confirmed Strengths
              </p>
              <ul className="space-y-1 text-xs text-txt-secondary">
                {result.feedback.strengths.map((s, idx) => (
                  <li key={idx} className="flex items-start gap-1.5">
                    <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-status-pass" />
                    <span>{s}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {result.missed_categories?.length > 0 && (
            <div>
              <p className="mb-1.5 font-mono text-[11px] font-bold uppercase tracking-wider text-accent-gold">
                Missed Intel Categories
              </p>
              <div className="flex flex-wrap gap-1.5">
                {result.missed_categories.map((cat) => (
                  <Badge key={cat} tone="medium">
                    {cat}
                  </Badge>
                ))}
              </div>
            </div>
          )}

          {result.false_positives?.length > 0 && (
            <div>
              <p className="mb-1.5 font-mono text-[11px] font-bold uppercase tracking-wider text-sev-critical">
                False Positives Flagged
              </p>
              <ul className="space-y-1.5 text-xs text-txt-secondary">
                {result.false_positives.map((fp, idx) => (
                  <li key={idx} className="flex items-start gap-1.5">
                    <XCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-sev-critical" />
                    <span>
                      <strong>{fp.learner_finding || "Finding"}:</strong> {fp.reason || "Unsupported by evidence"}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </Card>
      </div>

      {/* Classified Reference Vault (Strictly Gated Behind Pass) */}
      {result.passed && result.reference_reveal ? (
        <Card className="space-y-4 border-status-pass/50 shadow-glowPass">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Unlock className="h-4 w-4 text-status-pass" />
              <h2 className="font-display text-base font-bold uppercase tracking-wide text-txt-primary">
                Reference Solution & Ground-Truth Findings
              </h2>
            </div>
            <Badge tone="pass">DECLASSIFIED</Badge>
          </div>

          {result.reference_reveal.reference_solution_md && (
            <div className="rounded-sm border border-borderDefault bg-codeBg p-4 text-xs leading-relaxed whitespace-pre-wrap text-txt-secondary">
              {result.reference_reveal.reference_solution_md}
            </div>
          )}

          <div className="space-y-3">
            {result.reference_reveal.reference_findings.map((rf) => (
              <div
                key={rf.finding_key}
                className="hud-chamfer-sm border border-borderDefault bg-codeBg p-4 space-y-2"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-xs font-bold text-accent">{rf.finding_key}</span>
                    <span className="font-display text-sm font-bold text-txt-primary">{rf.title}</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <Badge tone="neutral">{rf.category}</Badge>
                    <SeverityPill severity={rf.severity} />
                  </div>
                </div>
                <p className="text-xs text-txt-secondary">
                  <strong className="text-txt-primary">Root Cause: </strong>
                  {rf.root_cause_md}
                </p>
                <p className="text-xs text-txt-secondary">
                  <strong className="text-txt-primary">Accepted Fixes: </strong>
                  {rf.accepted_fixes_md}
                </p>
              </div>
            ))}
          </div>
        </Card>
      ) : (
        <Card className="flex items-center gap-4 border-dashed border-sev-critical/45 bg-codeBg">
          <div className="hud-chamfer-sm bg-elevated p-3 text-sev-critical">
            {result.passed ? <EyeOff className="h-5 w-5" /> : <Lock className="h-5 w-5" />}
          </div>
          <div>
            <p className="font-display text-sm font-bold uppercase text-txt-primary">
              Reference Solution Locked
            </p>
            <p className="mt-0.5 text-xs text-txt-secondary">
              Exact line citations, root-cause walkthroughs, and fixes remain encrypted until you pass this mission.
            </p>
          </div>
        </Card>
      )}

      {/* Dispute Modal */}
      <Modal
        open={disputeOpen}
        onClose={() => setDisputeOpen(false)}
        title="Appeal Evaluation Verdict"
      >
        <div className="space-y-4">
          <p className="text-xs text-txt-secondary">
            Cite your exact finding # and file:line evidence. Reviewers inspect appeals within the 7-day window.
          </p>
          <Textarea
            label="Appeal Justification"
            rows={4}
            placeholder="Cite finding # and exact file:line evidence..."
            value={disputeReason}
            onChange={(e) => setDisputeReason(e.target.value)}
          />
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setDisputeOpen(false)}>
              Cancel
            </Button>
            <Button
              loading={disputing}
              disabled={disputeReason.trim().length < 10}
              onClick={handleSubmitDispute}
            >
              Transmit Appeal
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
