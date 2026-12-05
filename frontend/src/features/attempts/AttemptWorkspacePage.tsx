import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  ArrowLeft,
  ChevronRight,
  Download,
  FileText,
  FolderTree,
  Lightbulb,
  Maximize2,
  Minimize2,
  PanelLeftClose,
  PanelLeftOpen,
  Terminal,
} from "lucide-react";
import { apiFetch, ApiClientError } from "@/lib/apiClient";
import { computeServerOffsetMs } from "@/lib/timerSync";
import type { AttemptDetail, EvidenceFile, ReportContentJson } from "@/lib/types";
import { Button } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { Input } from "@/components/ui/Input";
import { Modal, Skeleton } from "@/components/ui/Modal";
import { useToastStore } from "@/components/ui/Toast";
import { TimerBar } from "./TimerBar";
import { EvidenceViewer } from "./EvidenceViewer";
import { EMPTY_FINDING, ReportForm } from "./ReportForm";

function normalizeDraftContent(raw?: Partial<ReportContentJson> | null): ReportContentJson {
  return {
    case_summary: raw?.case_summary ?? "",
    findings:
      Array.isArray(raw?.findings) && raw.findings.length > 0
        ? raw.findings.map((f) => ({ ...EMPTY_FINDING, ...f }))
        : [{ ...EMPTY_FINDING }],
    finding_chains: Array.isArray(raw?.finding_chains) ? raw.finding_chains : [],
  };
}

export function AttemptWorkspacePage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const pushToast = useToastStore((s) => s.push);

  const [attempt, setAttempt] = useState<AttemptDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [serverOffsetMs, setServerOffsetMs] = useState(0);

  const [report, setReport] = useState<ReportContentJson>(() => normalizeDraftContent(null));
  const [draftVersion, setDraftVersion] = useState(1);
  const [dirty, setDirty] = useState(false);
  const [saveState, setSaveState] = useState<"IDLE" | "SAVING" | "SAVED" | "CONFLICT" | "ERROR">("IDLE");
  const [lastSavedAt, setLastSavedAt] = useState<string | null>(null);

  const [selectedPath, setSelectedPath] = useState<string | null>(null);
  const [explorerOpen, setExplorerOpen] = useState(true);
  const [fullscreen, setFullscreen] = useState(false);
  const [mobilePane, setMobilePane] = useState<"EVIDENCE" | "REPORT">("EVIDENCE");

  const [hintDrawerOpen, setHintDrawerOpen] = useState(false);
  const [hintQuestion, setHintQuestion] = useState("");
  const [hintLoading, setHintLoading] = useState(false);

  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);

  const reportRef = useRef(report);
  reportRef.current = report;
  const versionRef = useRef(draftVersion);
  versionRef.current = draftVersion;
  const dirtyRef = useRef(dirty);
  dirtyRef.current = dirty;

  const loadAttempt = useCallback(async (preserveEdits = false) => {
    if (!id) return;
    try {
      const data = await apiFetch<AttemptDetail>(`/attempts/${id}`);
      if (data.status === "EVALUATED" || data.status === "SUBMITTED") {
        navigate(`/attempts/${id}/result`, { replace: true });
        return;
      }
      if (data.status === "EVAL_ERROR") {
        setSubmitError(
          "Previous evaluation did not complete due to an upstream timeout. Your saved draft is intact — click Submit Report below to re-run evaluation."
        );
      }
      setAttempt(data);
      setServerOffsetMs(computeServerOffsetMs(data.server_now));
      if (!preserveEdits) {
        setReport(normalizeDraftContent(data.draft?.content_json));
        setDraftVersion(data.draft?.version ?? 1);
        setDirty(false);
      }
    } catch (err) {
      setLoadError(err instanceof ApiClientError ? err.message : "Could not load attempt workspace.");
    } finally {
      setLoading(false);
    }
  }, [id, navigate]);

  useEffect(() => {
    void loadAttempt(false);
  }, [loadAttempt]);

  // Construct synthetic markdown brief + code files for EvidenceViewer
  const evidenceFiles: EvidenceFile[] = useMemo(() => {
    if (!attempt) return [];
    const list: EvidenceFile[] = [];
    if (attempt.case) {
      list.push({
        path: "CASE_BRIEF.md",
        language: "markdown",
        content: `# ${attempt.case.title}\n\n## Scenario\n\n${attempt.case.scenario_md}\n\n## Investigation Task\n\n${attempt.case.learner_task_md}`,
      });
      for (const f of attempt.case.evidence || []) {
        list.push(f);
      }
    } else if (attempt.project_brief) {
      list.push({
        path: "PROJECT_BRIEF.md",
        language: "markdown",
        content: `# ${attempt.project_brief.title} (${attempt.project_brief.project_code})\n\n${attempt.project_brief.brief_md}\n\n## Manifest Files (${attempt.project_brief.manifest_paths.length})\n${attempt.project_brief.manifest_paths.map((p) => `- ${p}`).join("\n")}`,
      });
    }
    return list;
  }, [attempt]);

  useEffect(() => {
    if (evidenceFiles.length > 0 && !selectedPath) {
      setSelectedPath(evidenceFiles[0].path);
    }
  }, [evidenceFiles, selectedPath]);

  const saveDraft = useCallback(async () => {
    if (!id) return;
    setSaveState("SAVING");
    try {
      const res = await apiFetch<{ version: number; word_count: number; saved_at: string }>(
        `/attempts/${id}/draft`,
        {
          method: "PUT",
          body: {
            version: versionRef.current,
            content_json: reportRef.current,
          },
        }
      );
      setDraftVersion(res.version);
      setDirty(false);
      setSaveState("SAVED");
      setLastSavedAt(new Date(res.saved_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" }));
    } catch (err) {
      if (err instanceof ApiClientError && err.code === "VERSION_CONFLICT") {
        setSaveState("CONFLICT");
      } else {
        setSaveState("ERROR");
        if (err instanceof ApiClientError) {
          pushToast("error", err.message);
        }
      }
    }
  }, [id, pushToast]);

  // Autosave every 12s if dirty
  useEffect(() => {
    const timer = window.setInterval(() => {
      if (dirtyRef.current && saveState !== "CONFLICT" && !submitting) {
        void saveDraft();
      }
    }, 12000);
    return () => window.clearInterval(timer);
  }, [saveDraft, saveState, submitting]);

  const handleDownloadZip = async () => {
    if (!id) return;
    try {
      const blob = await apiFetch<Blob>(`/attempts/${id}/download`);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `debugforge-project-${id}.zip`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      pushToast("success", "Project archive download started.");
    } catch (err) {
      pushToast("error", err instanceof ApiClientError ? err.message : "Download failed.");
    }
  };

  const handleAskHint = async () => {
    if (!id || !hintQuestion.trim()) return;
    setHintLoading(true);
    try {
      const res = await apiFetch<{
        hint_number: number;
        hints_remaining: number;
        xp_penalty_pct: number;
        hint_text: string;
      }>(`/attempts/${id}/hint`, {
        method: "POST",
        body: { question: hintQuestion.trim() },
      });
      setAttempt((prev) =>
        prev
          ? {
              ...prev,
              hints_used: [
                ...prev.hints_used,
                {
                  hint_number: res.hint_number,
                  prompt_question: hintQuestion.trim(),
                  hint_text: res.hint_text,
                  xp_penalty_pct: res.xp_penalty_pct,
                },
              ],
            }
          : prev
      );
      setHintQuestion("");
      pushToast("info", `Hint #${res.hint_number} received (-${res.xp_penalty_pct}% XP penalty).`);
    } catch (err) {
      pushToast("error", err instanceof ApiClientError ? err.message : "Could not request hint.");
    } finally {
      setHintLoading(false);
    }
  };

  const handleSubmit = async (source: "FORM" | "UPLOAD", uploadKey?: string) => {
    if (!id) return;
    setSubmitting(true);
    setSubmitError(null);
    try {
      await apiFetch<{
        attempt_id: string;
        status: string;
        result_url: string;
      }>(`/attempts/${id}/submit`, {
        method: "POST",
        body: {
          source,
          content_json: reportRef.current,
          ...(uploadKey ? { upload_key: uploadKey } : {}),
        },
      });
      pushToast("success", "Evaluation complete!");
      navigate(`/attempts/${id}/result`);
    } catch (err) {
      if (err instanceof ApiClientError && err.code === "EVALUATION_FAILED_NO_PENALTY") {
        setSubmitError(
          "AI evaluator is temporarily unavailable. Your draft and timer penalty were NOT consumed — wait a moment and click Submit again."
        );
      } else {
        const msg = err instanceof ApiClientError ? err.message : "Submission failed.";
        setSubmitError(msg);
      }
    } finally {
      setSubmitting(false);
    }
  };

  const toggleFullscreen = () => {
    if (!document.fullscreenElement) {
      void document.documentElement.requestFullscreen?.();
      setFullscreen(true);
    } else {
      void document.exitFullscreen?.();
      setFullscreen(false);
    }
  };

  if (loading) {
    return (
      <div className="flex h-screen flex-col bg-[var(--df-bg-base)] p-4 gap-3">
        <Skeleton className="h-12 w-full" />
        <div className="grid flex-1 grid-cols-1 gap-3 lg:grid-cols-12">
          <Skeleton className="lg:col-span-2 h-full" />
          <Skeleton className="lg:col-span-5 h-full" />
          <Skeleton className="lg:col-span-5 h-full" />
        </div>
      </div>
    );
  }

  if (loadError || !attempt) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center bg-[var(--df-bg-base)] p-6 text-center">
        <p className="text-base font-semibold text-[var(--df-danger)]">{loadError || "Attempt not found"}</p>
        <Link to="/tracks" className="mt-4">
          <Button variant="secondary">Back to Tracks</Button>
        </Link>
      </div>
    );
  }

  const isProjectLevel = attempt.case_kind !== "LLM_CASE";
  const hintsRemaining = Math.max(0, attempt.limits.hints_allowed - attempt.hints_used.length);

  return (
    <div className="flex h-screen flex-col overflow-hidden bg-[var(--df-bg-base)] text-[var(--df-text-primary)]">
      {/* 56px Tactical Mission Control Bar */}
      <header className="flex h-14 shrink-0 items-center justify-between border-b border-borderDefault bg-primaryBg px-3">
        <div className="flex min-w-0 items-center gap-2.5">
          <Link
            to={`/tracks/${attempt.track}`}
            className="inline-flex items-center gap-1 rounded-xs border border-borderDefault bg-surface px-2.5 py-1 font-mono text-[11px] font-semibold uppercase text-txt-secondary hover:border-accent hover:text-accent"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            <span className="hidden sm:inline">Campaign</span>
          </Link>
          <Badge tone={attempt.level_number >= 11 ? "critical" : "cyan"}>
            {attempt.track} · L{attempt.level_number}
          </Badge>
          <span className="hidden truncate font-display text-xs font-bold uppercase tracking-wide text-txt-primary md:inline">
            {attempt.case?.title || attempt.project_brief?.title}
          </span>
        </div>

        <TimerBar
          startedAtIso={attempt.started_at}
          deadlineAtIso={attempt.deadline_at}
          graceSeconds={attempt.grace_seconds}
          serverOffsetMs={serverOffsetMs}
          isProjectLevel={isProjectLevel}
          onResyncRequested={() => {
            void apiFetch<AttemptDetail>(`/attempts/${attempt.id}`).then((d) =>
              setServerOffsetMs(computeServerOffsetMs(d.server_now))
            );
          }}
        />

        <div className="flex items-center gap-1.5">
          {!isProjectLevel && attempt.limits.hints_allowed > 0 && (
            <Button
              size="sm"
              variant="secondary"
              onClick={() => setHintDrawerOpen(true)}
            >
              <Lightbulb className="h-3.5 w-3.5 text-[var(--df-warning)]" />
              <span className="hidden sm:inline">Hints</span>
              <span className="font-mono text-[11px] text-[var(--df-text-muted)]">
                ({hintsRemaining})
              </span>
            </Button>
          )}
          <Button
            size="sm"
            variant="ghost"
            onClick={() => setExplorerOpen((v) => !v)}
            className="hidden lg:inline-flex"
            title="Toggle File Explorer"
          >
            {explorerOpen ? <PanelLeftClose className="h-4 w-4" /> : <PanelLeftOpen className="h-4 w-4" />}
          </Button>
          <Button
            size="sm"
            variant="ghost"
            onClick={toggleFullscreen}
            title="Toggle Fullscreen"
          >
            {fullscreen ? <Minimize2 className="h-4 w-4" /> : <Maximize2 className="h-4 w-4" />}
          </Button>
        </div>
      </header>

      {/* Mobile Tab Switcher */}
      <div className="grid grid-cols-2 border-b border-[var(--df-border)] bg-[var(--df-bg-surface)] text-xs font-medium lg:hidden">
        <button
          type="button"
          onClick={() => setMobilePane("EVIDENCE")}
          className={`py-2 ${
            mobilePane === "EVIDENCE"
              ? "border-b-2 border-[var(--df-accent)] text-[var(--df-text-primary)]"
              : "text-[var(--df-text-muted)]"
          }`}
        >
          Evidence & Files
        </button>
        <button
          type="button"
          onClick={() => setMobilePane("REPORT")}
          className={`py-2 ${
            mobilePane === "REPORT"
              ? "border-b-2 border-[var(--df-accent)] text-[var(--df-text-primary)]"
              : "text-[var(--df-text-muted)]"
          }`}
        >
          Debugging Report
        </button>
      </div>

      {/* Main Workspace Split */}
      <div className="flex min-h-0 flex-1 overflow-hidden">
        {/* File Explorer (Desktop) */}
        {explorerOpen && (
          <aside className="hidden w-60 shrink-0 flex-col border-r border-[var(--df-border)] bg-[var(--df-bg-surface)] lg:flex">
            <div className="flex items-center gap-1.5 border-b border-[var(--df-border)] px-3 py-2 text-[11px] font-semibold uppercase tracking-wider text-[var(--df-text-muted)]">
              <FolderTree className="h-3.5 w-3.5" />
              Workspace Explorer
            </div>

            <div className="min-h-0 flex-1 overflow-y-auto p-2 space-y-0.5">
              {evidenceFiles.map((file) => {
                const active = file.path === selectedPath;
                return (
                  <button
                    key={file.path}
                    type="button"
                    onClick={() => setSelectedPath(file.path)}
                    className={`flex w-full items-center gap-2 rounded-md px-2.5 py-1.5 text-left font-mono text-xs transition-colors ${
                      active
                        ? "bg-[var(--df-accent)]/15 text-[var(--df-accent)]"
                        : "text-[var(--df-text-secondary)] hover:bg-[var(--df-bg-elevated)] hover:text-[var(--df-text-primary)]"
                    }`}
                  >
                    <FileText className="h-3.5 w-3.5 shrink-0" />
                    <span className="truncate">{file.path}</span>
                  </button>
                );
              })}

              {attempt.project_brief && (
                <div className="mt-3 border-t border-[var(--df-border)] pt-3">
                  <Button
                    size="sm"
                    variant="secondary"
                    className="w-full"
                    onClick={handleDownloadZip}
                  >
                    <Download className="h-3.5 w-3.5" />
                    Download Project ZIP
                  </Button>
                  <p className="mt-2 px-1 text-[11px] font-medium text-[var(--df-text-muted)]">
                    Repository Manifest ({attempt.project_brief.manifest_paths.length})
                  </p>
                  <div className="mt-1 space-y-0.5 max-h-60 overflow-y-auto">
                    {attempt.project_brief.manifest_paths.map((p) => (
                      <div
                        key={p}
                        className="flex items-center gap-1 px-1.5 py-0.5 font-mono text-[11px] text-[var(--df-text-muted)]"
                      >
                        <ChevronRight className="h-3 w-3 shrink-0" />
                        <span className="truncate">{p}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </aside>
        )}

        {/* Center Code/Evidence Pane */}
        <section
          className={`min-h-0 min-w-0 flex-1 border-r border-[var(--df-border)] ${
            mobilePane === "EVIDENCE" ? "flex flex-col" : "hidden lg:flex lg:flex-col"
          }`}
        >
          {attempt.project_brief && (
            <div className="flex items-center justify-between border-b border-borderDefault bg-surface px-3 py-2 lg:hidden">
              <span className="font-mono text-[11px] text-txt-secondary">
                {attempt.project_brief.manifest_paths.length} repo files
              </span>
              <Button size="sm" variant="secondary" onClick={handleDownloadZip}>
                <Download className="h-3.5 w-3.5" /> ZIP
              </Button>
            </div>
          )}
          <EvidenceViewer
            files={evidenceFiles}
            selectedPath={selectedPath}
            onSelectPath={setSelectedPath}
          />
        </section>

        {/* Right Structured Report Editor */}
        <section
          className={`min-h-0 w-full shrink-0 lg:w-[46%] xl:w-[44%] ${
            mobilePane === "REPORT" ? "flex flex-col" : "hidden lg:flex lg:flex-col"
          }`}
        >
          <ReportForm
            attemptId={attempt.id}
            trackSlug={attempt.track}
            levelNumber={attempt.level_number}
            caseKind={attempt.case_kind}
            value={report}
            onChange={(next) => {
              setReport(next);
              setDirty(true);
            }}
            limits={attempt.limits}
            saveState={saveState}
            lastSavedAt={lastSavedAt}
            onManualSave={saveDraft}
            onReloadServerDraft={() => loadAttempt(false)}
            onSubmitReport={handleSubmit}
            submitting={submitting}
            submitError={submitError}
          />
        </section>
      </div>

      {/* 28px Status Bar */}
      <footer className="flex h-7 shrink-0 items-center justify-between border-t border-[var(--df-border)] bg-[var(--df-bg-surface)] px-3 font-mono text-[11px] text-[var(--df-text-muted)]">
        <div className="flex items-center gap-3">
          <span className="inline-flex items-center gap-1 text-[var(--df-success)]">
            <Terminal className="h-3 w-3" />
            ATTEMPT {attempt.id.slice(0, 8)}
          </span>
          <span>DRAFT v{draftVersion}</span>
          <span>MODE: {attempt.case_kind}</span>
        </div>
        <span>UTF-8 · Structured Grading</span>
      </footer>

      {/* Hint Drawer Modal (L1-10) */}
      <Modal
        open={hintDrawerOpen}
        onClose={() => setHintDrawerOpen(false)}
        title={`Contextual Hints (${hintsRemaining} left)`}
        maxWidth="max-w-xl"
      >
        <div className="space-y-4">
          <p className="text-xs text-[var(--df-text-secondary)]">
            Ask a focused debugging question about the evidence. Each hint applies a small XP penalty if you pass, without revealing the answer directly.
          </p>

          {attempt.hints_used.length > 0 && (
            <div className="max-h-60 space-y-2.5 overflow-y-auto rounded-lg border border-[var(--df-border)] bg-[var(--df-bg-base)] p-3">
              {attempt.hints_used.map((h) => (
                <div key={h.hint_number} className="space-y-1 text-xs">
                  <p className="font-semibold text-[var(--df-accent)]">
                    Hint #{h.hint_number} (-{h.xp_penalty_pct}% XP): &ldquo;{h.prompt_question}&rdquo;
                  </p>
                  <p className="text-[var(--df-text-secondary)]">{h.hint_text}</p>
                </div>
              ))}
            </div>
          )}

          {hintsRemaining > 0 ? (
            <div className="flex gap-2">
              <Input
                placeholder="Ask e.g. 'Should I focus on transaction locking in checkout.py?'"
                value={hintQuestion}
                onChange={(e) => setHintQuestion(e.target.value)}
              />
              <Button
                loading={hintLoading}
                disabled={hintQuestion.trim().length < 4}
                onClick={handleAskHint}
              >
                Ask
              </Button>
            </div>
          ) : (
            <p className="text-xs font-medium text-[var(--df-warning)]">
              Maximum hints reached for this attempt.
            </p>
          )}
        </div>
      </Modal>
    </div>
  );
}
