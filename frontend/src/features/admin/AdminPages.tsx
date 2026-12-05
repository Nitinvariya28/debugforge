import { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  Archive,
  CheckCircle2,
  FileArchive,
  FolderGit2,
  Gavel,
  Plus,
  RefreshCw,
  ShieldAlert,
  Sliders,
  Sparkles,
  Upload,
  UserCog,
} from "lucide-react";
import { apiFetch, ApiClientError } from "@/lib/apiClient";
import { useAuthStore } from "@/lib/authStore";
import type { PaginatedResponse } from "@/lib/types";
import { Card } from "@/components/ui/Card";
import { Badge, SeverityPill } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Input, Select, Textarea } from "@/components/ui/Input";
import { Modal, Skeleton } from "@/components/ui/Modal";
import { useToastStore } from "@/components/ui/Toast";

type AdminTab = "disputes" | "integrity" | "cases" | "projects" | "rules" | "users";

interface DisputeItem {
  id: number;
  evaluation_id: number;
  attempt_id: string;
  raised_by: string;
  reason_md: string;
  status: string;
  total_score: string;
  passed: boolean;
  created_at: string;
}

interface IntegrityItem {
  id: number;
  attempt_id: string;
  user: string;
  flag_type: string;
  similarity_score: string | null;
  details_json: Record<string, unknown>;
  status: string;
  created_at: string;
}

interface LlmCaseItem {
  id: number;
  track: string;
  level_number: number;
  status: string;
  scenario_md: string;
  generator_model: string;
  findings: { finding_key: string; title: string; severity: string }[];
  created_at: string;
}

interface AdminProjectItem {
  id: number;
  code: string;
  version: number;
  folder_id: string;
  title: string;
  is_master: boolean;
  eligible_tracks_json: string[];
  time_limit_hours: number;
  pass_mark: string;
  storage_key: string;
  checksum: string;
  status: string;
}

interface RuleConfigItem {
  id: number;
  key: string;
  version: number;
  value_json: Record<string, unknown>;
  description: string;
  is_active: boolean;
}

export function AdminConsolePage() {
  const user = useAuthStore((s) => s.user);
  const isAdmin = user?.role === "ADMIN";
  const pushToast = useToastStore((s) => s.push);

  const [tab, setTab] = useState<AdminTab>("disputes");
  const [loading, setLoading] = useState(false);

  const [disputes, setDisputes] = useState<DisputeItem[]>([]);
  const [disputeStatusFilter, setDisputeStatusFilter] = useState("OPEN");
  const [resolvingDispute, setResolvingDispute] = useState<DisputeItem | null>(null);
  const [disputeDecision, setDisputeDecision] = useState<"UPHELD" | "OVERRIDDEN" | "VOIDED" | "REJECTED">("UPHELD");
  const [disputeNotes, setDisputeNotes] = useState("");

  const [flags, setFlags] = useState<IntegrityItem[]>([]);
  const [flagFilter, setFlagFilter] = useState("OPEN");

  const [cases, setCases] = useState<LlmCaseItem[]>([]);
  const [caseStatusFilter, setCaseStatusFilter] = useState("ACTIVE");

  const [projects, setProjects] = useState<AdminProjectItem[]>([]);
  const [newProjectOpen, setNewProjectOpen] = useState(false);
  const [newProjCode, setNewProjCode] = useState("");
  const [newProjTitle, setNewProjTitle] = useState("");
  const [newProjTracks, setNewProjTracks] = useState("python-backend");
  const [newProjMaster, setNewProjMaster] = useState(false);

  const [findingProject, setFindingProject] = useState<AdminProjectItem | null>(null);
  const [findingKey, setFindingKey] = useState("F-01");
  const [findingTitle, setFindingTitle] = useState("");
  const [findingPath, setFindingPath] = useState("app/main.py");
  const [findingLine, setFindingLine] = useState("1");
  const [findingSeverity, setFindingSeverity] = useState("HIGH");
  const [findingCategory, setFindingCategory] = useState("logic");
  const [findingRootCause, setFindingRootCause] = useState("");
  const [findingFixes, setFindingFixes] = useState("");

  const [rules, setRules] = useState<RuleConfigItem[]>([]);

  const [voidAttemptId, setVoidAttemptId] = useState("");
  const [voidReason, setVoidReason] = useState("");
  const [accommUserId, setAccommUserId] = useState("");
  const [accommMult, setAccommMult] = useState("1.50");
  const [accommReason, setAccommReason] = useState("");

  const fetchTab = useCallback(async () => {
    setLoading(true);
    try {
      if (tab === "disputes") {
        const res = await apiFetch<PaginatedResponse<DisputeItem>>(
          `/admin/disputes?status=${encodeURIComponent(disputeStatusFilter)}`
        );
        setDisputes(res.results);
      } else if (tab === "integrity") {
        const res = await apiFetch<PaginatedResponse<IntegrityItem>>(
          `/admin/integrity-flags?status=${encodeURIComponent(flagFilter)}`
        );
        setFlags(res.results);
      } else if (tab === "cases") {
        const res = await apiFetch<PaginatedResponse<LlmCaseItem>>(
          `/admin/cases?status=${encodeURIComponent(caseStatusFilter)}`
        );
        setCases(res.results);
      } else if (tab === "projects" && isAdmin) {
        const res = await apiFetch<PaginatedResponse<AdminProjectItem>>("/admin/projects");
        setProjects(res.results);
      } else if (tab === "rules" && isAdmin) {
        const res = await apiFetch<PaginatedResponse<RuleConfigItem>>("/admin/rule-config");
        setRules(res.results);
      }
    } catch (err) {
      pushToast("error", err instanceof ApiClientError ? err.message : "Failed to load admin data.");
    } finally {
      setLoading(false);
    }
  }, [tab, disputeStatusFilter, flagFilter, caseStatusFilter, isAdmin, pushToast]);

  useEffect(() => {
    if (tab !== "users") {
      void fetchTab();
    }
  }, [fetchTab, tab]);

  const handleResolveDispute = async () => {
    if (!resolvingDispute) return;
    try {
      await apiFetch(`/admin/disputes/${resolvingDispute.id}/resolve`, {
        method: "POST",
        body: {
          decision: disputeDecision,
          resolution_notes: disputeNotes,
        },
      });
      pushToast("success", `Dispute #${resolvingDispute.id} marked ${disputeDecision}.`);
      setResolvingDispute(null);
      setDisputeNotes("");
      void fetchTab();
    } catch (err) {
      pushToast("error", err instanceof ApiClientError ? err.message : "Could not resolve dispute.");
    }
  };

  const handleReviewFlag = async (flagId: number, status: "CLEARED" | "CONFIRMED") => {
    try {
      await apiFetch(`/admin/integrity-flags/${flagId}/review`, {
        method: "POST",
        body: { status, notes: `Marked ${status} via console` },
      });
      pushToast("success", `Flag #${flagId} marked ${status}.`);
      void fetchTab();
    } catch (err) {
      pushToast("error", err instanceof ApiClientError ? err.message : "Review failed.");
    }
  };

  const handlePromoteCase = async (caseId: number, targetStatus: "RESERVE" | "RETIRED") => {
    try {
      await apiFetch(`/admin/cases/${caseId}/promote`, {
        method: "POST",
        body: { target_status: targetStatus },
      });
      pushToast("success", `Case #${caseId} moved to ${targetStatus}.`);
      void fetchTab();
    } catch (err) {
      pushToast("error", err instanceof ApiClientError ? err.message : "Promotion failed.");
    }
  };

  const handleCreateProject = async () => {
    try {
      await apiFetch("/admin/projects", {
        method: "POST",
        body: {
          code: newProjCode.trim(),
          version: 1,
          folder_id: newProjCode.trim(),
          title: newProjTitle.trim(),
          is_master: newProjMaster,
          tech_tags_json: [],
          eligible_tracks_json: newProjTracks
            .split(",")
            .map((s) => s.trim())
            .filter(Boolean),
          stack_slugs_json: [],
          framework_levels_json: [],
          time_limit_hours: newProjMaster ? 6 : 4,
          pass_mark: "70.00",
          storage_key: "",
          checksum: "",
          finding_chains_json: [],
          status: "DRAFT",
        },
      });
      pushToast("success", `Created project ${newProjCode}. Upload source ZIP next.`);
      setNewProjectOpen(false);
      setNewProjCode("");
      setNewProjTitle("");
      void fetchTab();
    } catch (err) {
      pushToast("error", err instanceof ApiClientError ? err.message : "Failed to create project.");
    }
  };

  const handleUploadProjectZip = async (projectId: number, file: File) => {
    const form = new FormData();
    form.append("file", file);
    try {
      const res = await apiFetch<{ files_count: number; chunks_queued: number }>(
        `/admin/projects/${projectId}/upload-zip`,
        { method: "POST", body: form, isMultipart: true }
      );
      pushToast(
        "success",
        `ZIP packaged: ${res.files_count} files, ${res.chunks_queued} chunks queued.`
      );
      void fetchTab();
    } catch (err) {
      pushToast("error", err instanceof ApiClientError ? err.message : "ZIP upload failed.");
    }
  };

  const handleAddProjectFinding = async () => {
    if (!findingProject) return;
    const lineNum = Number(findingLine) || 1;
    try {
      await apiFetch(`/admin/projects/${findingProject.id}/findings`, {
        method: "POST",
        body: {
          finding_key: findingKey.trim(),
          brief_levels_json: [11, 12, 13, 14, 15],
          track_scope_json: findingProject.eligible_tracks_json,
          title: findingTitle.trim(),
          category: findingCategory.trim(),
          severity: findingSeverity,
          weight: "1.00",
          evidence_json: {
            path: findingPath.trim(),
            start_line: lineNum,
            end_line: lineNum,
          },
          root_cause_md: findingRootCause.trim(),
          accepted_fixes_md: findingFixes.trim(),
          is_ambiguity_item: false,
          acceptable_hypotheses_json: [],
        },
      });
      pushToast("success", `Finding ${findingKey} saved on ${findingProject.code}.`);
      setFindingProject(null);
      setFindingTitle("");
      setFindingRootCause("");
      setFindingFixes("");
    } catch (err) {
      pushToast("error", err instanceof ApiClientError ? err.message : "Could not add finding.");
    }
  };

  const handlePublishProject = async (projectId: number) => {
    try {
      await apiFetch(`/admin/projects/${projectId}/publish`, {
        method: "POST",
        body: { target_status: "VALIDATED" },
      });
      pushToast("success", "Project published to VALIDATED status.");
      void fetchTab();
    } catch (err) {
      pushToast("error", err instanceof ApiClientError ? err.message : "Publish failed.");
    }
  };

  const handleVoidAttempt = async () => {
    if (!voidAttemptId.trim()) return;
    try {
      await apiFetch(`/admin/attempts/${voidAttemptId.trim()}/void`, {
        method: "POST",
        body: { reason: voidReason.trim() || "Admin void" },
      });
      pushToast("success", "Attempt voided and XP reversed cleanly.");
      setVoidAttemptId("");
      setVoidReason("");
    } catch (err) {
      pushToast("error", err instanceof ApiClientError ? err.message : "Failed to void attempt.");
    }
  };

  const handleGrantAccommodation = async () => {
    if (!accommUserId.trim()) return;
    try {
      await apiFetch(`/admin/users/${accommUserId.trim()}/accommodation`, {
        method: "POST",
        body: {
          multiplier: accommMult,
          reason: accommReason.trim() || "Admin accommodation grant",
          is_active: true,
        },
      });
      pushToast("success", `Granted ${accommMult}x timer accommodation.`);
      setAccommUserId("");
      setAccommReason("");
    } catch (err) {
      pushToast("error", err instanceof ApiClientError ? err.message : "Failed to update accommodation.");
    }
  };

  const navItems: { id: AdminTab; label: string; icon: typeof Gavel; adminOnly?: boolean }[] = [
    { id: "disputes", label: "Disputes", icon: Gavel },
    { id: "integrity", label: "Integrity Flags", icon: ShieldAlert },
    { id: "cases", label: "LLM Cases", icon: Sparkles },
    { id: "projects", label: "Project Bank", icon: FolderGit2, adminOnly: true },
    { id: "rules", label: "Rule Configs", icon: Sliders, adminOnly: true },
    { id: "users", label: "Users & Attempts", icon: UserCog, adminOnly: true },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <span className="font-mono text-[11px] uppercase tracking-widest text-accent-gold">
            // STAFF COMMAND OPS
          </span>
          <h1 className="mt-1 font-display text-2xl font-bold uppercase tracking-wide text-txt-primary">
            Operations & Moderation Center
          </h1>
          <p className="text-xs text-txt-secondary">
            Clearance: <strong className="font-mono text-accent-gold">{user?.role}</strong> — review appeals, anti-cheat signals, L1-L10 reserve pool{isAdmin ? ", and raid project bank" : ""}.
          </p>
        </div>
        {tab !== "users" && (
          <Button variant="secondary" size="sm" onClick={fetchTab}>
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </Button>
        )}
      </div>

      {/* Tabs */}
      <div className="flex flex-wrap gap-2 border-b border-[var(--df-border)] pb-3">
        {navItems
          .filter((item) => !item.adminOnly || isAdmin)
          .map((item) => {
            const Icon = item.icon;
            const active = tab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => setTab(item.id)}
                className={`hud-chamfer-sm inline-flex items-center gap-2 border px-3.5 py-2 font-display text-xs font-bold uppercase tracking-wide transition-all ${
                  active
                    ? "border-accent bg-accent-soft text-accent shadow-glowCyan"
                    : "border-borderSubtle bg-surface text-txt-secondary hover:border-borderDefault hover:text-txt-primary"
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                {item.label}
              </button>
            );
          })}
      </div>

      {loading ? (
        <div className="space-y-3">
          <Skeleton className="h-24" />
          <Skeleton className="h-24" />
        </div>
      ) : null}

      {/* Disputes Tab */}
      {!loading && tab === "disputes" && (
        <div className="space-y-4">
          <div className="flex items-center gap-2">
            {(["OPEN", "UPHELD", "OVERRIDDEN", "VOIDED", "REJECTED"] as const).map((st) => (
              <Button
                key={st}
                size="sm"
                variant={disputeStatusFilter === st ? "primary" : "secondary"}
                onClick={() => setDisputeStatusFilter(st)}
              >
                {st}
              </Button>
            ))}
          </div>

          {disputes.length === 0 ? (
            <Card>
              <p className="text-sm text-[var(--df-text-muted)]">No {disputeStatusFilter} disputes.</p>
            </Card>
          ) : (
            <div className="space-y-3">
              {disputes.map((d) => (
                <Card key={d.id} className="flex flex-wrap items-start justify-between gap-4">
                  <div className="space-y-1.5 max-w-2xl">
                    <div className="flex items-center gap-2">
                      <Badge tone={d.status === "OPEN" ? "medium" : "neutral"}>{d.status}</Badge>
                      <span className="text-sm font-semibold text-[var(--df-text-primary)]">
                        Dispute #{d.id} · Score {d.total_score}%
                      </span>
                      <span className="font-mono text-xs text-[var(--df-text-muted)]">
                        {d.raised_by}
                      </span>
                    </div>
                    <p className="text-xs text-[var(--df-text-secondary)]">{d.reason_md}</p>
                    <p className="font-mono text-[11px] text-[var(--df-text-muted)]">
                      Attempt: {d.attempt_id} · Eval #{d.evaluation_id}
                    </p>
                  </div>

                  {d.status === "OPEN" && (
                    <Button size="sm" onClick={() => setResolvingDispute(d)}>
                      Resolve
                    </Button>
                  )}
                </Card>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Integrity Flags Tab */}
      {!loading && tab === "integrity" && (
        <div className="space-y-4">
          <div className="flex items-center gap-2">
            {(["OPEN", "CLEARED", "CONFIRMED"] as const).map((st) => (
              <Button
                key={st}
                size="sm"
                variant={flagFilter === st ? "primary" : "secondary"}
                onClick={() => setFlagFilter(st)}
              >
                {st}
              </Button>
            ))}
          </div>

          {flags.length === 0 ? (
            <Card>
              <p className="text-sm text-[var(--df-text-muted)]">No {flagFilter} integrity flags.</p>
            </Card>
          ) : (
            <div className="space-y-3">
              {flags.map((f) => (
                <Card key={f.id} className="flex flex-wrap items-center justify-between gap-4">
                  <div className="space-y-1">
                    <div className="flex items-center gap-2">
                      <AlertTriangle className="h-4 w-4 text-[var(--df-warning)]" />
                      <span className="text-sm font-semibold text-[var(--df-text-primary)]">
                        {f.flag_type}
                      </span>
                      <Badge tone={f.status === "OPEN" ? "medium" : "neutral"}>{f.status}</Badge>
                      {f.similarity_score && (
                        <span className="font-mono text-xs text-[var(--df-danger)]">
                          Similarity: {f.similarity_score}
                        </span>
                      )}
                    </div>
                    <p className="text-xs text-[var(--df-text-secondary)]">
                      User: {f.user} · Attempt: <span className="font-mono">{f.attempt_id}</span>
                    </p>
                  </div>
                  {f.status === "OPEN" && (
                    <div className="flex items-center gap-2">
                      <Button size="sm" variant="secondary" onClick={() => handleReviewFlag(f.id, "CLEARED")}>
                        Clear
                      </Button>
                      <Button size="sm" variant="danger" onClick={() => handleReviewFlag(f.id, "CONFIRMED")}>
                        Confirm
                      </Button>
                    </div>
                  )}
                </Card>
              ))}
            </div>
          )}
        </div>
      )}

      {/* LLM Cases Tab */}
      {!loading && tab === "cases" && (
        <div className="space-y-4">
          <div className="flex items-center gap-2">
            {(["ACTIVE", "RESERVE", "RETIRED"] as const).map((st) => (
              <Button
                key={st}
                size="sm"
                variant={caseStatusFilter === st ? "primary" : "secondary"}
                onClick={() => setCaseStatusFilter(st)}
              >
                {st}
              </Button>
            ))}
          </div>

          <div className="space-y-3">
            {cases.map((c) => (
              <Card key={c.id} className="space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Badge tone="cyan">
                      {c.track} · L{c.level_number}
                    </Badge>
                    <Badge tone="neutral">{c.status}</Badge>
                    <span className="font-mono text-xs text-[var(--df-text-muted)]">
                      #{c.id} · {c.generator_model}
                    </span>
                  </div>
                  <div className="flex items-center gap-2">
                    {c.status !== "RESERVE" && (
                      <Button size="sm" variant="secondary" onClick={() => handlePromoteCase(c.id, "RESERVE")}>
                        Promote to Reserve
                      </Button>
                    )}
                    {c.status !== "RETIRED" && (
                      <Button size="sm" variant="ghost" onClick={() => handlePromoteCase(c.id, "RETIRED")}>
                        <Archive className="h-3.5 w-3.5" /> Retire
                      </Button>
                    )}
                  </div>
                </div>
                <p className="text-xs text-[var(--df-text-secondary)] line-clamp-2">{c.scenario_md}</p>
                <div className="flex flex-wrap gap-1.5">
                  {c.findings.map((rf) => (
                    <div key={rf.finding_key} className="inline-flex items-center gap-1 rounded border border-[var(--df-border)] px-2 py-0.5 text-[11px]">
                      <span className="font-mono">{rf.finding_key}</span>
                      <SeverityPill severity={rf.severity} />
                    </div>
                  ))}
                </div>
              </Card>
            ))}
          </div>
        </div>
      )}

      {/* Project Bank Tab */}
      {!loading && tab === "projects" && isAdmin && (
        <div className="space-y-4">
          <div className="flex justify-end">
            <Button onClick={() => setNewProjectOpen(true)}>
              <Plus className="h-4 w-4" /> Create Project Slot
            </Button>
          </div>

          <div className="space-y-3">
            {projects.map((p) => (
              <Card key={p.id} className="flex flex-wrap items-center justify-between gap-4">
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-xs text-[var(--df-accent)]">{p.code} v{p.version}</span>
                    <span className="text-sm font-semibold text-[var(--df-text-primary)]">{p.title}</span>
                    <Badge tone={p.status === "VALIDATED" ? "pass" : "neutral"}>{p.status}</Badge>
                    {p.is_master && <Badge tone="cyan">MASTER L15</Badge>}
                  </div>
                  <p className="text-xs text-[var(--df-text-muted)]">
                    Tracks: {p.eligible_tracks_json.join(", ") || "None"} · Pass mark {p.pass_mark}%
                    {p.storage_key ? ` · ZIP: ${p.storage_key}` : " · No ZIP uploaded"}
                  </p>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-[var(--df-border-strong)] bg-[var(--df-bg-elevated)] px-3 py-1.5 text-xs font-medium text-[var(--df-text-primary)] hover:bg-[var(--df-border)]">
                    <Upload className="h-3.5 w-3.5" />
                    Upload ZIP
                    <input
                      type="file"
                      accept=".zip"
                      className="hidden"
                      onChange={(e) => {
                        const file = e.target.files?.[0];
                        if (file) void handleUploadProjectZip(p.id, file);
                      }}
                    />
                  </label>
                  <Button size="sm" variant="secondary" onClick={() => setFindingProject(p)}>
                    <FileArchive className="h-3.5 w-3.5" /> Add Finding
                  </Button>
                  {p.status !== "VALIDATED" && (
                    <Button size="sm" onClick={() => handlePublishProject(p.id)}>
                      <CheckCircle2 className="h-3.5 w-3.5" /> Publish
                    </Button>
                  )}
                </div>
              </Card>
            ))}
          </div>
        </div>
      )}

      {/* Rule Configs Tab */}
      {!loading && tab === "rules" && isAdmin && (
        <div className="space-y-3">
          {rules.map((r) => (
            <Card key={r.id} className="space-y-2">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <span className="font-mono text-sm font-semibold text-[var(--df-text-primary)]">{r.key}</span>
                  <Badge tone={r.is_active ? "pass" : "neutral"}>v{r.version}</Badge>
                </div>
              </div>
              <p className="text-xs text-[var(--df-text-secondary)]">{r.description}</p>
              <pre className="overflow-x-auto rounded border border-[var(--df-border)] bg-[var(--df-bg-base)] p-2.5 font-mono text-xs text-[var(--df-text-secondary)]">
                {JSON.stringify(r.value_json, null, 2)}
              </pre>
            </Card>
          ))}
        </div>
      )}

      {/* Users & Attempts Tab */}
      {tab === "users" && isAdmin && (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          <Card className="space-y-3">
            <h2 className="text-base font-semibold text-[var(--df-text-primary)]">
              Void Attempt & Reverse XP
            </h2>
            <Input
              label="Attempt UUID"
              placeholder="e.g. 550e8400-e29b-41d4-a716-446655440000"
              value={voidAttemptId}
              onChange={(e) => setVoidAttemptId(e.target.value)}
            />
            <Input
              label="Audit Reason"
              placeholder="e.g. Provider outage during evaluation"
              value={voidReason}
              onChange={(e) => setVoidReason(e.target.value)}
            />
            <Button variant="danger" onClick={handleVoidAttempt}>
              Void Attempt
            </Button>
          </Card>

          <Card className="space-y-3">
            <h2 className="text-base font-semibold text-[var(--df-text-primary)]">
              Grant Timer Accommodation
            </h2>
            <Input
              label="User ID"
              placeholder="Numeric User ID (e.g. 4)"
              value={accommUserId}
              onChange={(e) => setAccommUserId(e.target.value)}
            />
            <Select
              label="Multiplier"
              value={accommMult}
              onChange={(e) => setAccommMult(e.target.value)}
            >
              <option value="1.00">1.00x (Standard)</option>
              <option value="1.25">1.25x (+25%)</option>
              <option value="1.50">1.50x (+50%)</option>
              <option value="2.00">2.00x (+100%)</option>
            </Select>
            <Input
              label="Reason"
              placeholder="Verified accessibility extension"
              value={accommReason}
              onChange={(e) => setAccommReason(e.target.value)}
            />
            <Button onClick={handleGrantAccommodation}>
              Save Accommodation
            </Button>
          </Card>
        </div>
      )}

      {/* Resolve Dispute Modal */}
      <Modal
        open={Boolean(resolvingDispute)}
        onClose={() => setResolvingDispute(null)}
        title={`Resolve Dispute #${resolvingDispute?.id ?? ""}`}
      >
        <div className="space-y-3">
          <Select
            label="Decision"
            value={disputeDecision}
            onChange={(e) => setDisputeDecision(e.target.value as typeof disputeDecision)}
          >
            <option value="UPHELD">UPHELD (Keep Grade)</option>
            <option value="OVERRIDDEN">OVERRIDDEN (Re-score Attempt)</option>
            <option value="VOIDED">VOIDED (Cancel Attempt & Unlock Retry)</option>
            <option value="REJECTED">REJECTED</option>
          </Select>
          <Textarea
            label="Resolution Notes"
            rows={3}
            value={disputeNotes}
            onChange={(e) => setDisputeNotes(e.target.value)}
          />
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setResolvingDispute(null)}>Cancel</Button>
            <Button onClick={handleResolveDispute}>Apply Decision</Button>
          </div>
        </div>
      </Modal>

      {/* Create Project Modal */}
      <Modal
        open={newProjectOpen}
        onClose={() => setNewProjectOpen(false)}
        title="Create Project Bank Entry"
      >
        <div className="space-y-3">
          <Input
            label="Project Code"
            placeholder="py-checkout-v1"
            value={newProjCode}
            onChange={(e) => setNewProjCode(e.target.value)}
          />
          <Input
            label="Title"
            placeholder="Async Order & Inventory Pipeline"
            value={newProjTitle}
            onChange={(e) => setNewProjTitle(e.target.value)}
          />
          <Input
            label="Eligible Track Slugs (comma-separated)"
            value={newProjTracks}
            onChange={(e) => setNewProjTracks(e.target.value)}
          />
          <label className="flex items-center gap-2 text-xs text-[var(--df-text-secondary)]">
            <input
              type="checkbox"
              checked={newProjMaster}
              onChange={(e) => setNewProjMaster(e.target.checked)}
            />
            Master L15 Project (requires multi-file finding chains)
          </label>
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setNewProjectOpen(false)}>Cancel</Button>
            <Button onClick={handleCreateProject}>Create Project</Button>
          </div>
        </div>
      </Modal>

      {/* Add Reference Finding Modal */}
      <Modal
        open={Boolean(findingProject)}
        onClose={() => setFindingProject(null)}
        title={`Add Reference Finding (${findingProject?.code ?? ""})`}
      >
        <div className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <Input label="Finding Key" value={findingKey} onChange={(e) => setFindingKey(e.target.value)} />
            <Select label="Severity" value={findingSeverity} onChange={(e) => setFindingSeverity(e.target.value)}>
              <option value="CRITICAL">CRITICAL</option>
              <option value="HIGH">HIGH</option>
              <option value="MEDIUM">MEDIUM</option>
              <option value="LOW">LOW</option>
            </Select>
          </div>
          <Input label="Title" value={findingTitle} onChange={(e) => setFindingTitle(e.target.value)} />
          <div className="grid grid-cols-3 gap-3">
            <Input label="Evidence Path" value={findingPath} onChange={(e) => setFindingPath(e.target.value)} />
            <Input label="Line #" value={findingLine} onChange={(e) => setFindingLine(e.target.value)} />
            <Input label="Category" value={findingCategory} onChange={(e) => setFindingCategory(e.target.value)} />
          </div>
          <Textarea label="Root Cause" rows={2} value={findingRootCause} onChange={(e) => setFindingRootCause(e.target.value)} />
          <Textarea label="Accepted Fixes" rows={2} value={findingFixes} onChange={(e) => setFindingFixes(e.target.value)} />
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setFindingProject(null)}>Cancel</Button>
            <Button onClick={handleAddProjectFinding}>Save Finding</Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
