import { useMemo, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  FileDown,
  FileUp,
  GitBranch,
  Plus,
  Save,
  Send,
  Trash2,
  UploadCloud,
} from "lucide-react";
import { Button } from "@/components/ui/Button";
import { Input, Select, Textarea } from "@/components/ui/Input";
import { Modal } from "@/components/ui/Modal";
import type { FindingInputItem, ReportContentJson } from "@/lib/types";
import { apiFetch, ApiClientError } from "@/lib/apiClient";
import { useToastStore } from "@/components/ui/Toast";

export const EMPTY_FINDING: FindingInputItem = {
  title: "",
  status: "Confirmed",
  severity: "High",
  location: "",
  root_cause: "",
  expected_vs_actual: "",
  impact: "",
  correction: "",
  prevention: "",
};

export function countReportWords(content: ReportContentJson): number {
  const parts: string[] = [content.case_summary || ""];
  for (const f of content.findings || []) {
    parts.push(
      f.title,
      f.location,
      f.root_cause,
      f.expected_vs_actual,
      f.impact,
      f.correction,
      f.prevention
    );
  }
  for (const c of content.finding_chains || []) {
    parts.push(c.chain_title || "", c.root_cause || "", c.system_impact || "");
  }
  const text = parts.join(" ").trim();
  return text ? text.split(/\s+/).length : 0;
}

interface ReportFormProps {
  attemptId: string;
  trackSlug?: string;
  levelNumber?: number;
  caseKind: "LLM_CASE" | "PROJECT_BANK" | "MASTER_PROJECT";
  value: ReportContentJson;
  onChange: (next: ReportContentJson) => void;
  limits: {
    max_words: number;
    max_finding_blocks: number;
    hints_allowed: number;
  };
  saveState: "IDLE" | "SAVING" | "SAVED" | "CONFLICT" | "ERROR";
  lastSavedAt: string | null;
  onManualSave: () => Promise<void>;
  onReloadServerDraft: () => Promise<void>;
  onSubmitReport: (source: "FORM" | "UPLOAD", uploadKey?: string) => Promise<void>;
  submitting: boolean;
  submitError: string | null;
}

export function buildReportMarkdownTemplate(
  trackSlug: string,
  levelNumber: number,
  isMaster: boolean
): string {
  const chainsSection = isMaster
    ? `\n## Finding Chains\n### Chain 1: Cross-Module Root Cause Chain\n- **Root Cause:** Explain how multiple findings combine across files.\n- **System Impact:** Describe the cascading failure mode.\n`
    : "";

  return `# DebugForge Incident Report — ${trackSlug.toUpperCase()} Level ${levelNumber}
<!-- Fill this template and upload it via "Upload" in the Report Deck. Concise ~80-150 word answers on focused levels are fully accepted! Keep headings and labels intact. -->

## Case Summary
Summarize the failing behavior and overall root cause in 1-3 crisp sentences.

### Finding 1: Short descriptive defect title
- **Status:** Confirmed
- **Severity:** High
- **Location:** file_path.ext:line_number
- **Root Cause:** Explain why the cited code/config fails statically or at runtime.
- **Expected vs Actual:** Expected behavior vs actual behavior observed in the snippet.
- **Impact:** Functional, security, data, or performance risk if left unfixed.
- **Proposed Correction:** Exact code, query, or CSS/config fix to resolve the bug.
- **Prevention:** Regression test, linter rule, or invariant check to prevent recurrence.

### Finding 2: Optional second finding (delete block if only one defect)
- **Status:** Hypothesis
- **Severity:** Medium
- **Location:** file_path.ext:line_number
- **Root Cause:** Technical explanation...
- **Expected vs Actual:** Expected vs actual...
- **Impact:** Consequence...
- **Proposed Correction:** Fix...
- **Prevention:** Guard...
${chainsSection}`;
}

export function ReportForm({
  attemptId,
  trackSlug = "track",
  levelNumber = 1,
  caseKind,
  value,
  onChange,
  limits,
  saveState,
  lastSavedAt,
  onManualSave,
  onReloadServerDraft,
  onSubmitReport,
  submitting,
  submitError,
}: ReportFormProps) {
  const pushToast = useToastStore((s) => s.push);
  const [expandedIndex, setExpandedIndex] = useState<number>(0);
  const [uploadOpen, setUploadOpen] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadKey, setUploadKey] = useState<string | null>(null);
  const [uploadWarnings, setUploadWarnings] = useState<string[]>([]);
  const [confirmSubmitOpen, setConfirmSubmitOpen] = useState(false);

  const wordCount = useMemo(() => countReportWords(value), [value]);
  const wordPct = Math.min(100, Math.round((wordCount / Math.max(1, limits.max_words)) * 100));
  const overWordCap = wordCount > limits.max_words;
  const canAddFinding = value.findings.length < limits.max_finding_blocks;

  const updateFinding = (idx: number, patch: Partial<FindingInputItem>) => {
    const next = value.findings.map((f, i) => (i === idx ? { ...f, ...patch } : f));
    onChange({ ...value, findings: next });
  };

  const addFinding = () => {
    if (!canAddFinding) return;
    const next = [...value.findings, { ...EMPTY_FINDING }];
    onChange({ ...value, findings: next });
    setExpandedIndex(next.length - 1);
  };

  const removeFinding = (idx: number) => {
    if (value.findings.length <= 1) {
      pushToast("error", "Keep at least one finding block.");
      return;
    }
    const next = value.findings.filter((_, i) => i !== idx);
    onChange({ ...value, findings: next });
    setExpandedIndex(Math.max(0, idx - 1));
  };

  const addChain = () => {
    onChange({
      ...value,
      finding_chains: [
        ...(value.finding_chains || []),
        { chain_title: "", root_cause: "", system_impact: "", steps: [] },
      ],
    });
  };

  const handleUploadFile = async (file: File) => {
    setUploading(true);
    setUploadWarnings([]);
    try {
      const form = new FormData();
      form.append("file", file);
      const res = await apiFetch<{
        upload_key: string;
        word_count: number;
        parsed_content_json: Partial<ReportContentJson>;
        warnings: string[];
      }>(`/attempts/${attemptId}/report-upload`, {
        method: "POST",
        body: form,
        isMultipart: true,
      });

      const parsed = res.parsed_content_json || {};
      const nextFindings =
        Array.isArray(parsed.findings) && parsed.findings.length > 0
          ? parsed.findings.map((f) => ({ ...EMPTY_FINDING, ...f }))
          : value.findings;

      onChange({
        case_summary: parsed.case_summary || value.case_summary,
        findings: nextFindings,
        finding_chains: parsed.finding_chains || value.finding_chains || [],
      });
      setUploadKey(res.upload_key);
      setUploadWarnings(res.warnings || []);
      pushToast("success", `Parsed "${file.name}" (${res.word_count} words) into report form.`);
      setUploadOpen(false);
    } catch (err) {
      const msg = err instanceof ApiClientError ? err.message : "Could not parse uploaded file.";
      pushToast("error", msg);
    } finally {
      setUploading(false);
    }
  };

  const validationError = useMemo(() => {
    if (value.case_summary.trim().length < 10) {
      return "Add a brief Case Summary (at least 10 characters).";
    }
    if (value.findings.length === 0) {
      return "Add at least one finding.";
    }
    const firstInvalid = value.findings.findIndex(
      (f) => f.title.trim().length < 3 || f.location.trim().length < 2 || f.root_cause.trim().length < 5
    );
    if (firstInvalid !== -1) {
      return `Finding #${firstInvalid + 1} needs a Title, File:Line Location, and Root Cause.`;
    }
    if (overWordCap) {
      return `Word count exceeds cap (${wordCount}/${limits.max_words}). Trim report before submitting.`;
    }
    return null;
  }, [value, overWordCap, wordCount, limits.max_words]);

  return (
    <div className="flex h-full min-h-0 flex-col bg-surface">
      {/* Header Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-borderDefault bg-primaryBg px-4 py-2.5">
        <div>
          <h2 className="font-display text-sm font-bold uppercase tracking-wider text-txt-primary">
            Defect Report Deck
          </h2>
          <p className="font-mono text-[10px] text-accent">
            {saveState === "SAVING" && "// SYNCING DRAFT..."}
            {saveState === "SAVED" && (lastSavedAt ? `// SYNCED ${lastSavedAt}` : "// DRAFT SYNCED")}
            {saveState === "CONFLICT" && "// DRAFT VERSION CONFLICT"}
            {saveState === "ERROR" && "// SYNC FAILED — RETRY OR SAVE"}
            {saveState === "IDLE" && "// AUTOSAVE ACTIVE (12S)"}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          <Button
            type="button"
            variant="secondary"
            size="sm"
            onClick={() => {
              const md = buildReportMarkdownTemplate(
                trackSlug,
                levelNumber,
                caseKind === "MASTER_PROJECT"
              );
              const blob = new Blob([md], { type: "text/markdown;charset=utf-8" });
              const url = URL.createObjectURL(blob);
              const a = document.createElement("a");
              a.href = url;
              a.download = `debugforge-${trackSlug}-L${levelNumber}-template.md`;
              document.body.appendChild(a);
              a.click();
              a.remove();
              URL.revokeObjectURL(url);
              pushToast("success", "Empty .md report template downloaded.");
            }}
            title="Download pre-formatted empty Markdown report template"
          >
            <FileDown className="h-3.5 w-3.5" />
            <span className="hidden sm:inline">Template</span>
          </Button>
          <Button
            type="button"
            variant="secondary"
            size="sm"
            onClick={() => setUploadOpen(true)}
            title="Upload .md, .txt, .docx, or .pdf report"
          >
            <FileUp className="h-3.5 w-3.5" />
            Upload
          </Button>
          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={onManualSave}
            loading={saveState === "SAVING"}
          >
            <Save className="h-3.5 w-3.5" />
            Save
          </Button>
        </div>
      </div>

      {/* Banners */}
      {saveState === "CONFLICT" && (
        <div className="flex items-center justify-between gap-2 border-b border-[var(--df-warning)]/30 bg-[var(--df-warning)]/10 px-4 py-2 text-xs text-[var(--df-warning)]">
          <span>Another tab updated this draft on the server.</span>
          <Button size="sm" variant="secondary" onClick={onReloadServerDraft}>
            Reload Server Draft
          </Button>
        </div>
      )}

      {submitError && (
        <div className="flex items-start gap-2 border-b border-[var(--df-danger)]/30 bg-[var(--df-danger)]/10 px-4 py-2.5 text-xs text-[var(--df-danger)]">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <div>
            <p className="font-semibold">Evaluation service could not complete</p>
            <p>{submitError}</p>
          </div>
        </div>
      )}

      {uploadWarnings.length > 0 && (
        <div className="border-b border-[var(--df-info)]/30 bg-[var(--df-info)]/10 px-4 py-2 text-xs text-[var(--df-info)]">
          {uploadWarnings.map((w, i) => (
            <p key={i}>• {w}</p>
          ))}
        </div>
      )}

      {/* Live Report Readiness Checklist (Test-Runner Style Telemetry Strip) */}
      <div className="grid grid-cols-3 gap-2 border-b border-borderSubtle bg-codeBg px-4 py-2 font-mono text-[10px]">
        <div className={`flex items-center gap-1.5 ${value.case_summary.trim().length >= 10 ? "text-status-pass" : "text-txt-muted"}`}>
          <CheckCircle2 className="h-3 w-3 shrink-0" />
          <span>SUMMARY</span>
        </div>
        <div className={`flex items-center gap-1.5 ${value.findings.some((f) => f.title.trim().length >= 3 && f.location.trim().length >= 2) ? "text-status-pass" : "text-txt-muted"}`}>
          <CheckCircle2 className="h-3 w-3 shrink-0" />
          <span>LINE CITATIONS</span>
        </div>
        <div className={`flex items-center gap-1.5 ${!overWordCap && wordCount > 0 ? "text-status-pass" : overWordCap ? "text-sev-critical" : "text-txt-muted"}`}>
          <CheckCircle2 className="h-3 w-3 shrink-0" />
          <span>CAP {wordCount}/{limits.max_words}</span>
        </div>
      </div>

      {/* Scrollable Form Fields */}
      <div className="min-h-0 flex-1 space-y-4 overflow-y-auto p-4">
        <Textarea
          label="Case Summary"
          rows={3}
          placeholder="Summarize the failing subsystem behavior, reproduction path, and high-level diagnosis..."
          value={value.case_summary}
          onChange={(e) => onChange({ ...value, case_summary: e.target.value })}
        />

        <div className="space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-[var(--df-text-muted)]">
              Findings ({value.findings.length} / {limits.max_finding_blocks})
            </span>
            <Button
              type="button"
              variant="secondary"
              size="sm"
              onClick={addFinding}
              disabled={!canAddFinding}
            >
              <Plus className="h-3.5 w-3.5" />
              Add Finding
            </Button>
          </div>

          {value.findings.map((finding, idx) => {
            const isOpen = expandedIndex === idx;
            return (
              <div
                key={idx}
                className="rounded-lg border border-[var(--df-border)] bg-[var(--df-bg-base)]"
              >
                <div
                  role="button"
                  tabIndex={0}
                  onClick={() => setExpandedIndex(isOpen ? -1 : idx)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" || e.key === " ") {
                      e.preventDefault();
                      setExpandedIndex(isOpen ? -1 : idx);
                    }
                  }}
                  className="flex cursor-pointer items-center justify-between gap-2 px-3 py-2.5"
                >
                  <div className="flex min-w-0 items-center gap-2">
                    <span className="font-mono text-xs text-[var(--df-text-muted)]">
                      #{idx + 1}
                    </span>
                    <span className="truncate text-sm font-medium text-[var(--df-text-primary)]">
                      {finding.title.trim() || "Untitled finding"}
                    </span>
                    <span className="rounded bg-[var(--df-bg-surface)] px-1.5 py-0.5 text-[10px] font-medium text-[var(--df-text-secondary)]">
                      {finding.severity}
                    </span>
                    <span className="rounded bg-[var(--df-bg-surface)] px-1.5 py-0.5 text-[10px] text-[var(--df-text-muted)]">
                      {finding.status}
                    </span>
                  </div>
                  <div className="flex items-center gap-1">
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        removeFinding(idx);
                      }}
                      title="Delete finding"
                      className="rounded p-1 text-[var(--df-text-muted)] hover:bg-[var(--df-danger)]/15 hover:text-[var(--df-danger)]"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                    {isOpen ? (
                      <ChevronUp className="h-4 w-4 text-[var(--df-text-muted)]" />
                    ) : (
                      <ChevronDown className="h-4 w-4 text-[var(--df-text-muted)]" />
                    )}
                  </div>
                </div>

                {isOpen && (
                  <div className="space-y-3 border-t border-[var(--df-border)] p-3">
                    <Input
                      label="Finding Title"
                      placeholder="e.g. Missing await allows unauthenticated race on checkout"
                      value={finding.title}
                      onChange={(e) => updateFinding(idx, { title: e.target.value })}
                    />

                    <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                      <div>
                        <label className="mb-1.5 block text-xs font-medium text-[var(--df-text-secondary)]">
                          Verification Status
                        </label>
                        <div className="grid grid-cols-2 rounded-lg border border-[var(--df-border)] bg-[var(--df-bg-surface)] p-0.5 text-xs">
                          {(["Confirmed", "Hypothesis"] as const).map((statusOption) => (
                            <button
                              key={statusOption}
                              type="button"
                              onClick={() => updateFinding(idx, { status: statusOption })}
                              className={`hud-chamfer-sm py-1.5 font-mono font-semibold transition-all ${
                                finding.status === statusOption
                                  ? "bg-accent text-cta-text shadow-glowCyan"
                                  : "text-txt-muted hover:text-txt-primary"
                              }`}
                            >
                              {statusOption}
                            </button>
                          ))}
                        </div>
                      </div>

                      <Select
                        label="Severity"
                        value={finding.severity}
                        onChange={(e) =>
                          updateFinding(idx, {
                            severity: e.target.value as FindingInputItem["severity"],
                          })
                        }
                      >
                        <option value="Critical">Critical</option>
                        <option value="High">High</option>
                        <option value="Medium">Medium</option>
                        <option value="Low">Low</option>
                      </Select>
                    </div>

                    <Input
                      label="File & Line Location"
                      className="font-mono text-xs"
                      placeholder="e.g. layout.css:14 (.page-wrapper) or services/orders.py:84"
                      value={finding.location}
                      onChange={(e) => updateFinding(idx, { location: e.target.value })}
                    />

                    <Textarea
                      label="Root Cause"
                      rows={3}
                      placeholder="Explain why the code/config fails at runtime..."
                      value={finding.root_cause}
                      onChange={(e) => updateFinding(idx, { root_cause: e.target.value })}
                    />

                    <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                      <Textarea
                        label="Expected vs Actual"
                        rows={2}
                        placeholder="Expected atomic rollback vs partial write..."
                        value={finding.expected_vs_actual}
                        onChange={(e) => updateFinding(idx, { expected_vs_actual: e.target.value })}
                      />
                      <Textarea
                        label="Impact"
                        rows={2}
                        placeholder="Data corruption, privilege escalation, timeout..."
                        value={finding.impact}
                        onChange={(e) => updateFinding(idx, { impact: e.target.value })}
                      />
                    </div>

                    <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                      <Textarea
                        label="Correction / Fix"
                        rows={2}
                        placeholder="Exact code/query/config change to resolve..."
                        value={finding.correction}
                        onChange={(e) => updateFinding(idx, { correction: e.target.value })}
                      />
                      <Textarea
                        label="Prevention / Regression Guard"
                        rows={2}
                        placeholder="Test assertion, constraint, linter rule..."
                        value={finding.prevention}
                        onChange={(e) => updateFinding(idx, { prevention: e.target.value })}
                      />
                    </div>
                  </div>
                )}
              </div>
            );
          })}
        </div>

        {/* L15 Cross-File Finding Chains */}
        {caseKind === "MASTER_PROJECT" && (
          <div className="space-y-2.5 rounded-lg border border-[var(--df-accent)]/30 bg-[var(--df-accent)]/5 p-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-1.5 text-xs font-semibold text-[var(--df-text-primary)]">
                <GitBranch className="h-3.5 w-3.5 text-[var(--df-accent)]" />
                Master Finding Chains (L15 Cross-Module Root Causes)
              </div>
              <Button type="button" size="sm" variant="secondary" onClick={addChain}>
                <Plus className="h-3 w-3" /> Add Chain
              </Button>
            </div>
            {(value.finding_chains || []).map((chain, idx) => (
              <div key={idx} className="space-y-2 rounded border border-[var(--df-border)] bg-[var(--df-bg-base)] p-2.5">
                <Input
                  label={`Chain #${idx + 1} Title`}
                  placeholder="e.g. Auth middleware mismatch triggers retry storm in worker"
                  value={chain.chain_title || ""}
                  onChange={(e) => {
                    const next = [...(value.finding_chains || [])];
                    next[idx] = { ...chain, chain_title: e.target.value };
                    onChange({ ...value, finding_chains: next });
                  }}
                />
                <Textarea
                  label="Causal Root Cause & Downstream Impact"
                  rows={2}
                  value={chain.root_cause || ""}
                  onChange={(e) => {
                    const next = [...(value.finding_chains || [])];
                    next[idx] = { ...chain, root_cause: e.target.value };
                    onChange({ ...value, finding_chains: next });
                  }}
                />
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Footer Meter & Submit */}
      <div className="border-t border-[var(--df-border)] bg-[var(--df-bg-base)] px-4 py-3">
        <div className="mb-2 flex flex-wrap items-center justify-between gap-2 text-xs">
          <span className={overWordCap ? "font-semibold text-[var(--df-danger)]" : "text-[var(--df-text-muted)]"}>
            Words:{" "}
            <strong className="font-mono tabular-nums">
              {wordCount} / {limits.max_words} max
            </strong>
            <span className="ml-1.5 text-[11px] opacity-80">
              (concise ~100w accepted)
            </span>
          </span>
          {uploadKey && (
            <span className="inline-flex items-center gap-1 text-[var(--df-success)]">
              <CheckCircle2 className="h-3.5 w-3.5" /> Uploaded file parsed
            </span>
          )}
        </div>
        <div className="mb-3 h-1.5 w-full overflow-hidden rounded-full bg-[var(--df-bg-surface)]">
          <div
            className={`h-full transition-all ${
              overWordCap
                ? "bg-[var(--df-danger)]"
                : wordPct >= 85
                  ? "bg-[var(--df-warning)]"
                  : "bg-[var(--df-accent)]"
            }`}
            style={{ width: `${wordPct}%` }}
          />
        </div>

        <Button
          type="button"
          className="w-full"
          size="lg"
          loading={submitting}
          disabled={Boolean(validationError)}
          onClick={() => setConfirmSubmitOpen(true)}
        >
          <Send className="h-4 w-4" />
          Submit Report for Evaluation
        </Button>
        {validationError && (
          <p className="mt-1.5 text-center text-[11px] text-[var(--df-text-muted)]">
            {validationError}
          </p>
        )}
      </div>

      {/* Upload Modal */}
      <Modal
        open={uploadOpen}
        onClose={() => setUploadOpen(false)}
        title="Upload Report Document"
      >
        <div className="mb-4 flex items-center justify-between gap-2 rounded-sm border border-borderDefault bg-codeBg px-3 py-2.5 text-xs">
          <span className="text-txt-secondary">Need the exact format? Download empty template first:</span>
          <Button
            type="button"
            size="sm"
            variant="secondary"
            onClick={() => {
              const md = buildReportMarkdownTemplate(
                trackSlug,
                levelNumber,
                caseKind === "MASTER_PROJECT"
              );
              const blob = new Blob([md], { type: "text/markdown;charset=utf-8" });
              const url = URL.createObjectURL(blob);
              const a = document.createElement("a");
              a.href = url;
              a.download = `debugforge-${trackSlug}-L${levelNumber}-template.md`;
              document.body.appendChild(a);
              a.click();
              a.remove();
              URL.revokeObjectURL(url);
            }}
          >
            <FileDown className="h-3.5 w-3.5" /> Template (.md)
          </Button>
        </div>
        <p className="mb-3 text-xs text-[var(--df-text-secondary)]">
          Upload a `.md`, `.txt`, `.docx`, or `.pdf` report. DebugForge parses headings and findings into the structured form so you can inspect everything before final submission.
        </p>
        <label className="flex cursor-pointer flex-col items-center justify-center rounded-lg border-2 border-dashed border-[var(--df-border-strong)] bg-[var(--df-bg-base)] px-4 py-8 text-center hover:border-[var(--df-accent)]">
          <UploadCloud className="mb-2 h-8 w-8 text-[var(--df-accent)]" />
          <span className="text-sm font-medium text-[var(--df-text-primary)]">
            {uploading ? "Uploading and parsing..." : "Choose a report file"}
          </span>
          <span className="mt-1 text-xs text-[var(--df-text-muted)]">
            Supported: .md, .txt, .docx, .pdf
          </span>
          <input
            type="file"
            accept=".md,.txt,.docx,.pdf"
            className="hidden"
            disabled={uploading}
            onChange={(e) => {
              const file = e.target.files?.[0];
              if (file) {
                void handleUploadFile(file);
              }
            }}
          />
        </label>
      </Modal>

      {/* Final Submit Confirmation Modal */}
      <Modal
        open={confirmSubmitOpen}
        onClose={() => setConfirmSubmitOpen(false)}
        title="Confirm Final Submission"
      >
        <p className="text-sm text-[var(--df-text-secondary)]">
          Ready to grade your report ({value.findings.length} finding
          {value.findings.length === 1 ? "" : "s"}, {wordCount} words)? Once submitted, the attempt locks and runs through rubric evaluation.
        </p>
        <div className="mt-5 flex justify-end gap-2">
          <Button variant="ghost" onClick={() => setConfirmSubmitOpen(false)}>
            Continue Editing
          </Button>
          <Button
            loading={submitting}
            onClick={async () => {
              setConfirmSubmitOpen(false);
              await onSubmitReport(uploadKey ? "UPLOAD" : "FORM", uploadKey || undefined);
            }}
          >
            Submit Now
          </Button>
        </div>
      </Modal>
    </div>
  );
}
