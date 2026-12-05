import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  Archive,
  CheckCircle2,
  Database,
  Edit3,
  FileArchive,
  FolderGit2,
  Gavel,
  ListChecks,
  Plus,
  RefreshCw,
  Search,
  ShieldAlert,
  Sliders,
  Sparkles,
  Upload,
  Users,
} from "lucide-react";
import { apiFetch, ApiClientError } from "@/lib/apiClient";
import { useAuthStore } from "@/lib/authStore";
import type { PaginatedResponse, UserRole } from "@/lib/types";
import { Card } from "@/components/ui/Card";
import { Badge, SeverityPill } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Input, Select, Textarea } from "@/components/ui/Input";
import { Modal, Skeleton } from "@/components/ui/Modal";
import { useToastStore } from "@/components/ui/Toast";

type AdminTab =
  | "users"
  | "attempts"
  | "disputes"
  | "integrity"
  | "cases"
  | "projects"
  | "rules"
  | "telemetry";

interface AdminOverview {
  counts: {
    users: number;
    learners: number;
    tracks: number;
    levels: number;
    llm_cases_active: number;
    llm_cases_reserve: number;
    projects_validated: number;
    attempts_total: number;
    attempts_active: number;
    attempts_eval_error: number;
    evaluations_total: number;
    open_disputes: number;
    open_flags: number;
    llm_calls_failed: number;
    vector_outbox_pending: number;
  };
  consistency: {
    missing_profiles: number;
    xp_drifts: { user_id: number; email: string; profile_xp: number; ledger_xp: number }[];
    expired_active_attempts: number;
    stale_attempt_locks: number;
    track_project_count_mismatches: number;
    healthy: boolean;
  };
}

interface AdminUserItem {
  id: number;
  email: string;
  display_name: string;
  role: UserRole;
  is_active: boolean;
  total_xp: number;
  ledger_xp: number;
  xp_consistent: boolean;
  current_streak: number;
  longest_streak: number;
  active_accommodation_multiplier: string;
  attempts_count: number;
  passed_levels_count: number;
  date_joined: string;
}

interface AdminAttemptItem {
  id: string;
  user_id: number;
  user_email: string;
  display_name: string;
  track: string;
  level_number: number;
  case_kind: string;
  status: string;
  counted: boolean;
  started_at: string | null;
  deadline_at: string | null;
  submitted_at: string | null;
  total_score: string | null;
  passed: boolean | null;
  created_at: string;
}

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

interface LlmLogItem {
  id: number;
  attempt_id: string | null;
  purpose: string;
  model: string;
  status: string;
  latency_ms: number;
  tokens_in: number;
  tokens_out: number;
  error_message: string;
  created_at: string;
}

interface AuditLogItem {
  id: number;
  actor_email: string;
  action: string;
  target_type: string;
  target_id: string;
  after_json: Record<string, unknown> | null;
  created_at: string;
}

export function AdminConsolePage() {
  const user = useAuthStore((s) => s.user);
  const isAdmin = user?.role === "ADMIN";
  const pushToast = useToastStore((s) => s.push);

  const [tab, setTab] = useState<AdminTab>(isAdmin ? "users" : "disputes");
  const [loading, setLoading] = useState(false);
  const [overview, setOverview] = useState<AdminOverview | null>(null);
  const [reconciling, setReconciling] = useState(false);

  // Users
  const [usersList, setUsersList] = useState<AdminUserItem[]>([]);
  const [userSearch, setUserSearch] = useState("");
  const [userRoleFilter, setUserRoleFilter] = useState("ALL");
  const [accommTarget, setAccommTarget] = useState<AdminUserItem | null>(null);
  const [accommMult, setAccommMult] = useState("1.50");
  const [accommReason, setAccommReason] = useState("");

  // Attempts
  const [attemptsList, setAttemptsList] = useState<AdminAttemptItem[]>([]);
  const [attemptStatusFilter, setAttemptStatusFilter] = useState("ALL");

  // Disputes
  const [disputes, setDisputes] = useState<DisputeItem[]>([]);
  const [disputeStatusFilter, setDisputeStatusFilter] = useState("OPEN");
  const [resolvingDispute, setResolvingDispute] = useState<DisputeItem | null>(null);
  const [disputeDecision, setDisputeDecision] = useState<"UPHELD" | "OVERRIDDEN" | "VOIDED" | "REJECTED">("UPHELD");
  const [disputeNotes, setDisputeNotes] = useState("");

  // Integrity
  const [flags, setFlags] = useState<IntegrityItem[]>([]);
  const [flagFilter, setFlagFilter] = useState("OPEN");

  // Cases
  const [cases, setCases] = useState<LlmCaseItem[]>([]);
  const [caseStatusFilter, setCaseStatusFilter] = useState("ACTIVE");

  // Projects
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

  // Rule Configs
  const [rules, setRules] = useState<RuleConfigItem[]>([]);
  const [editingRule, setEditingRule] = useState<RuleConfigItem | null>(null);
  const [editingRuleJson, setEditingRuleJson] = useState("");

  // Telemetry
  const [llmLogs, setLlmLogs] = useState<LlmLogItem[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditLogItem[]>([]);

  const loadOverview = useCallback(async () => {
    try {
      const ov = await apiFetch<AdminOverview>("/admin/overview");
      setOverview(ov);
    } catch {
      // ignore initial non-blocking error
    }
  }, []);

  const fetchTab = useCallback(async () => {
    setLoading(true);
    try {
      if (tab === "users" && isAdmin) {
        const params = new URLSearchParams({ page_size: "50" });
        if (userSearch.trim()) params.set("search", userSearch.trim());
        if (userRoleFilter !== "ALL") params.set("role", userRoleFilter);
        const res = await apiFetch<PaginatedResponse<AdminUserItem>>(`/admin/users?${params.toString()}`);
        setUsersList(res.results);
      } else if (tab === "attempts") {
        const params = new URLSearchParams({ page_size: "50" });
        if (attemptStatusFilter !== "ALL") params.set("status", attemptStatusFilter);
        const res = await apiFetch<PaginatedResponse<AdminAttemptItem>>(`/admin/attempts?${params.toString()}`);
        setAttemptsList(res.results);
      } else if (tab === "disputes") {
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
      } else if (tab === "telemetry") {
        const [llmRes, auditRes] = await Promise.all([
          apiFetch<PaginatedResponse<LlmLogItem>>("/admin/llm-logs?page_size=30"),
          isAdmin
            ? apiFetch<PaginatedResponse<AuditLogItem>>("/admin/audit-logs?page_size=30")
            : Promise.resolve({ count: 0, next: null, previous: null, results: [] }),
        ]);
        setLlmLogs(llmRes.results);
        setAuditLogs(auditRes.results);
      }
    } catch (err) {
      pushToast("error", err instanceof ApiClientError ? err.message : "Failed to load admin data.");
    } finally {
      setLoading(false);
    }
  }, [
    tab,
    isAdmin,
    userSearch,
    userRoleFilter,
    attemptStatusFilter,
    disputeStatusFilter,
    flagFilter,
    caseStatusFilter,
    pushToast,
  ]);

  useEffect(() => {
    void loadOverview();
  }, [loadOverview]);

  useEffect(() => {
    void fetchTab();
  }, [fetchTab]);

  const handleReconcileDb = async () => {
    setReconciling(true);
    try {
      const res = await apiFetch<{ total_repairs: number }>("/admin/consistency/reconcile", {
        method: "POST",
      });
      pushToast("success", `Database reconciled (${res.total_repairs} repairs applied).`);
      void loadOverview();
      void fetchTab();
    } catch (err) {
      pushToast("error", err instanceof ApiClientError ? err.message : "Reconciliation failed.");
    } finally {
      setReconciling(false);
    }
  };

  const handleUserRoleChange = async (u: AdminUserItem, nextRole: UserRole) => {
    try {
      await apiFetch(`/admin/users/${u.id}`, { method: "PATCH", body: { role: nextRole } });
      pushToast("success", `${u.email} updated to ${nextRole}.`);
      void fetchTab();
    } catch (err) {
      pushToast("error", err instanceof ApiClientError ? err.message : "Role update failed.");
    }
  };

  const handleToggleUserActive = async (u: AdminUserItem) => {
    try {
      await apiFetch(`/admin/users/${u.id}`, {
        method: "PATCH",
        body: { is_active: !u.is_active },
      });
      pushToast("success", `${u.email} ${!u.is_active ? "activated" : "deactivated"}.`);
      void fetchTab();
    } catch (err) {
      pushToast("error", err instanceof ApiClientError ? err.message : "Status update failed.");
    }
  };

  const handleGrantAccommodation = async () => {
    if (!accommTarget) return;
    try {
      await apiFetch(`/admin/users/${accommTarget.id}/accommodation`, {
        method: "POST",
        body: {
          multiplier: accommMult,
          reason: accommReason.trim() || "Admin accommodation grant",
          is_active: true,
        },
      });
      pushToast("success", `Granted ${accommMult}x multiplier to ${accommTarget.email}.`);
      setAccommTarget(null);
      setAccommReason("");
      void fetchTab();
    } catch (err) {
      pushToast("error", err instanceof ApiClientError ? err.message : "Failed to update accommodation.");
    }
  };

  const handleVoidAttemptRow = async (attemptId: string) => {
    try {
      await apiFetch(`/admin/attempts/${attemptId}/void`, {
        method: "POST",
        body: { reason: "Admin voided attempt from console" },
      });
      pushToast("success", `Attempt ${attemptId.slice(0, 8)} voided & XP reversed cleanly.`);
      void loadOverview();
      void fetchTab();
    } catch (err) {
      pushToast("error", err instanceof ApiClientError ? err.message : "Failed to void attempt.");
    }
  };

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
      void loadOverview();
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
      void loadOverview();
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
      pushToast("success", `ZIP packaged: ${res.files_count} files, ${res.chunks_queued} chunks queued.`);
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

  const handleSaveRuleConfig = async () => {
    if (!editingRule) return;
    try {
      const parsed = JSON.parse(editingRuleJson);
      await apiFetch(`/admin/rule-config/${editingRule.id}`, {
        method: "PATCH",
        body: { value_json: parsed },
      });
      pushToast("success", `Updated ${editingRule.key}.`);
      setEditingRule(null);
      void fetchTab();
    } catch (err) {
      pushToast("error", err instanceof Error ? err.message : "Invalid JSON value.");
    }
  };

  const navItems: { id: AdminTab; label: string; icon: typeof Users; adminOnly?: boolean }[] = [
    { id: "users", label: "Users", icon: Users, adminOnly: true },
    { id: "attempts", label: "Attempts", icon: ListChecks },
    { id: "disputes", label: "Disputes", icon: Gavel },
    { id: "integrity", label: "Integrity Flags", icon: ShieldAlert },
    { id: "cases", label: "LLM Cases", icon: Sparkles },
    { id: "projects", label: "Project Bank", icon: FolderGit2, adminOnly: true },
    { id: "rules", label: "Rule Configs", icon: Sliders, adminOnly: true },
    { id: "telemetry", label: "Telemetry & Audit", icon: Activity },
  ];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <span className="font-mono text-[11px] uppercase tracking-widest text-accent-gold">
            // STAFF COMMAND OPS
          </span>
          <h1 className="mt-1 font-display text-2xl font-bold uppercase tracking-wide text-txt-primary">
            Operations, Database & User Control
          </h1>
          <p className="text-xs text-txt-secondary">
            Clearance: <strong className="font-mono text-accent-gold">{user?.role}</strong> — full inspection across users, attempts, disputes, anti-cheat signals, and DB consistency.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {isAdmin && (
            <Button
              variant={overview?.consistency.healthy === false ? "gold" : "secondary"}
              size="sm"
              loading={reconciling}
              onClick={handleReconcileDb}
            >
              <Database className="h-3.5 w-3.5" />
              Reconcile DB
            </Button>
          )}
          <Button
            variant="secondary"
            size="sm"
            onClick={() => {
              void loadOverview();
              void fetchTab();
            }}
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </Button>
        </div>
      </div>

      {/* Live Database Overview & Consistency Telemetry */}
      {overview && (
        <Card className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="font-mono text-xs font-bold uppercase text-txt-secondary">
              LIVE DATABASE TELEMETRY
            </span>
            <Badge tone={overview.consistency.healthy ? "pass" : "medium"}>
              {overview.consistency.healthy
                ? "ALL INVARIANTS CONSISTENT"
                : `DRIFT DETECTED (${overview.consistency.xp_drifts.length} XP · ${overview.consistency.expired_active_attempts} EXPIRED)`}
            </Badge>
          </div>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-6 font-mono text-xs">
            <div className="rounded-sm border border-borderSubtle bg-codeBg p-2.5">
              <span className="text-[10px] text-txt-muted">USERS</span>
              <p className="text-lg font-bold text-txt-primary">{overview.counts.users}</p>
            </div>
            <div className="rounded-sm border border-borderSubtle bg-codeBg p-2.5">
              <span className="text-[10px] text-txt-muted">ATTEMPTS</span>
              <p className="text-lg font-bold text-txt-primary">
                {overview.counts.attempts_total}{" "}
                <span className="text-[10px] text-sev-medium">({overview.counts.attempts_eval_error} ERR)</span>
              </p>
            </div>
            <div className="rounded-sm border border-borderSubtle bg-codeBg p-2.5">
              <span className="text-[10px] text-txt-muted">TRACKS / LVLS</span>
              <p className="text-lg font-bold text-txt-primary">
                {overview.counts.tracks} / {overview.counts.levels}
              </p>
            </div>
            <div className="rounded-sm border border-borderSubtle bg-codeBg p-2.5">
              <span className="text-[10px] text-txt-muted">LLM CASES</span>
              <p className="text-lg font-bold text-accent">
                {overview.counts.llm_cases_active}A / {overview.counts.llm_cases_reserve}R
              </p>
            </div>
            <div className="rounded-sm border border-borderSubtle bg-codeBg p-2.5">
              <span className="text-[10px] text-txt-muted">DISPUTES / FLAGS</span>
              <p className="text-lg font-bold text-accent-gold">
                {overview.counts.open_disputes} / {overview.counts.open_flags}
              </p>
            </div>
            <div className="rounded-sm border border-borderSubtle bg-codeBg p-2.5">
              <span className="text-[10px] text-txt-muted">LLM FAILED CALLS</span>
              <p className="text-lg font-bold text-sev-critical">{overview.counts.llm_calls_failed}</p>
            </div>
          </div>
        </Card>
      )}

      {/* Navigation Tabs */}
      <div className="flex flex-wrap gap-2 border-b border-borderDefault pb-3">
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
                className={`hud-chamfer-sm inline-flex items-center gap-2 border px-3 py-1.5 font-display text-xs font-bold uppercase tracking-wide transition-all ${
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

      {loading && (
        <div className="space-y-3">
          <Skeleton className="h-24" />
          <Skeleton className="h-24" />
        </div>
      )}

      {/* USERS TAB */}
      {!loading && tab === "users" && isAdmin && (
        <div className="space-y-4">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex flex-wrap gap-1.5">
              {(["ALL", "LEARNER", "REVIEWER", "ADMIN"] as const).map((r) => (
                <Button
                  key={r}
                  size="sm"
                  variant={userRoleFilter === r ? "primary" : "secondary"}
                  onClick={() => setUserRoleFilter(r)}
                >
                  {r}
                </Button>
              ))}
            </div>
            <div className="relative w-full sm:w-72">
              <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-txt-muted" />
              <input
                value={userSearch}
                onChange={(e) => setUserSearch(e.target.value)}
                placeholder="Search email or name..."
                className="hud-chamfer-sm h-9 w-full border border-borderDefault bg-codeBg pl-9 pr-3 font-mono text-xs text-txt-primary placeholder:text-txt-muted focus:border-accent"
              />
            </div>
          </div>

          <div className="space-y-3">
            {usersList.map((u) => (
              <Card key={u.id} className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
                <div className="space-y-1.5 min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs text-txt-muted">#{u.id}</span>
                    <span className="font-display text-sm font-bold text-txt-primary">{u.display_name}</span>
                    <span className="font-mono text-xs text-accent truncate">{u.email}</span>
                    <Badge tone={u.role === "ADMIN" ? "critical" : u.role === "REVIEWER" ? "medium" : "cyan"}>
                      {u.role}
                    </Badge>
                    <Badge tone={u.is_active ? "pass" : "locked"}>{u.is_active ? "ACTIVE" : "DISABLED"}</Badge>
                    {!u.xp_consistent && (
                      <Badge tone="medium">
                        XP DRIFT ({u.total_xp} vs {u.ledger_xp})
                      </Badge>
                    )}
                  </div>
                  <div className="flex flex-wrap gap-4 font-mono text-xs text-txt-secondary">
                    <span>XP: <strong className="text-txt-primary">{u.total_xp}</strong></span>
                    <span>Streak: {u.current_streak}d (max {u.longest_streak}d)</span>
                    <span>Attempts: {u.attempts_count}</span>
                    <span>Passed Levels: {u.passed_levels_count}</span>
                    <span>Timer Shield: {u.active_accommodation_multiplier}x</span>
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-2 shrink-0">
                  <select
                    value={u.role}
                    onChange={(e) => void handleUserRoleChange(u, e.target.value as UserRole)}
                    aria-label={`Role for ${u.email}`}
                    className="h-8 rounded-xs border border-borderDefault bg-codeBg px-2 font-mono text-xs text-txt-primary"
                  >
                    <option value="LEARNER">LEARNER</option>
                    <option value="REVIEWER">REVIEWER</option>
                    <option value="ADMIN">ADMIN</option>
                  </select>
                  <Button size="sm" variant="secondary" onClick={() => setAccommTarget(u)}>
                    Time Shield
                  </Button>
                  <Button
                    size="sm"
                    variant={u.is_active ? "danger" : "secondary"}
                    onClick={() => void handleToggleUserActive(u)}
                  >
                    {u.is_active ? "Disable" : "Enable"}
                  </Button>
                </div>
              </Card>
            ))}
          </div>
        </div>
      )}

      {/* ATTEMPTS TAB */}
      {!loading && tab === "attempts" && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center gap-1.5">
            {(["ALL", "ACTIVE", "EVALUATED", "EVAL_ERROR", "VOIDED", "SUBMITTED"] as const).map((st) => (
              <Button
                key={st}
                size="sm"
                variant={attemptStatusFilter === st ? "primary" : "secondary"}
                onClick={() => setAttemptStatusFilter(st)}
              >
                {st}
              </Button>
            ))}
          </div>

          {attemptsList.length === 0 ? (
            <Card><p className="text-xs text-txt-muted">No attempts match filter.</p></Card>
          ) : (
            <div className="space-y-2.5">
              {attemptsList.map((a) => (
                <Card key={a.id} className="flex flex-wrap items-center justify-between gap-4">
                  <div className="space-y-1 min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge
                        tone={
                          a.status === "EVALUATED"
                            ? a.passed ? "pass" : "high"
                            : a.status === "ACTIVE"
                              ? "cyan"
                              : a.status === "EVAL_ERROR"
                                ? "critical"
                                : "neutral"
                        }
                      >
                        {a.status}
                      </Badge>
                      <span className="font-mono text-xs font-bold text-txt-primary">
                        {a.track.toUpperCase()} · L{a.level_number}
                      </span>
                      <span className="font-mono text-xs text-accent">{a.user_email}</span>
                      {a.total_score && (
                        <Badge tone={a.passed ? "pass" : "critical"}>
                          {a.total_score}% {a.passed ? "PASS" : "FAIL"}
                        </Badge>
                      )}
                    </div>
                    <p className="font-mono text-[11px] text-txt-muted">
                      ID: {a.id} · Mode: {a.case_kind} · Counted: {a.counted ? "Yes" : "No"}
                    </p>
                  </div>

                  <div className="flex items-center gap-2 shrink-0">
                    {a.status === "EVALUATED" && (
                      <Link to={`/attempts/${a.id}/result`}>
                        <Button size="sm" variant="secondary">Inspect Result</Button>
                      </Link>
                    )}
                    {isAdmin && a.status !== "VOIDED" && (
                      <Button size="sm" variant="danger" onClick={() => void handleVoidAttemptRow(a.id)}>
                        Void
                      </Button>
                    )}
                  </div>
                </Card>
              ))}
            </div>
          )}
        </div>
      )}

      {/* DISPUTES TAB */}
      {!loading && tab === "disputes" && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center gap-2">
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
              <p className="text-sm text-txt-muted">No {disputeStatusFilter} disputes.</p>
            </Card>
          ) : (
            <div className="space-y-3">
              {disputes.map((d) => (
                <Card key={d.id} className="flex flex-wrap items-start justify-between gap-4">
                  <div className="space-y-1.5 max-w-2xl">
                    <div className="flex items-center gap-2">
                      <Badge tone={d.status === "OPEN" ? "medium" : "neutral"}>{d.status}</Badge>
                      <span className="text-sm font-semibold text-txt-primary">
                        Dispute #{d.id} · Score {d.total_score}%
                      </span>
                      <span className="font-mono text-xs text-txt-muted">{d.raised_by}</span>
                    </div>
                    <p className="text-xs text-txt-secondary">{d.reason_md}</p>
                    <p className="font-mono text-[11px] text-txt-muted">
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

      {/* INTEGRITY FLAGS TAB */}
      {!loading && tab === "integrity" && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center gap-2">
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
              <p className="text-sm text-txt-muted">No {flagFilter} integrity flags.</p>
            </Card>
          ) : (
            <div className="space-y-3">
              {flags.map((f) => (
                <Card key={f.id} className="flex flex-wrap items-center justify-between gap-4">
                  <div className="space-y-1">
                    <div className="flex items-center gap-2">
                      <AlertTriangle className="h-4 w-4 text-accent-gold" />
                      <span className="text-sm font-semibold text-txt-primary">{f.flag_type}</span>
                      <Badge tone={f.status === "OPEN" ? "medium" : "neutral"}>{f.status}</Badge>
                      {f.similarity_score && (
                        <span className="font-mono text-xs text-sev-critical">
                          Similarity: {f.similarity_score}
                        </span>
                      )}
                    </div>
                    <p className="text-xs text-txt-secondary">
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

      {/* LLM CASES TAB */}
      {!loading && tab === "cases" && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center gap-2">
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
                    <span className="font-mono text-xs text-txt-muted">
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
                <p className="text-xs text-txt-secondary line-clamp-2">{c.scenario_md}</p>
                <div className="flex flex-wrap gap-1.5">
                  {c.findings.map((rf) => (
                    <div
                      key={rf.finding_key}
                      className="inline-flex items-center gap-1 rounded border border-borderSubtle px-2 py-0.5 text-[11px]"
                    >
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

      {/* PROJECT BANK TAB */}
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
                    <span className="font-mono text-xs text-accent">{p.code} v{p.version}</span>
                    <span className="text-sm font-semibold text-txt-primary">{p.title}</span>
                    <Badge tone={p.status === "VALIDATED" ? "pass" : "neutral"}>{p.status}</Badge>
                    {p.is_master && <Badge tone="cyan">MASTER L15</Badge>}
                  </div>
                  <p className="text-xs text-txt-muted">
                    Tracks: {p.eligible_tracks_json.join(", ") || "None"} · Pass mark {p.pass_mark}%
                    {p.storage_key ? ` · ZIP: ${p.storage_key}` : " · No ZIP uploaded"}
                  </p>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-sm border border-borderDefault bg-elevated px-3 py-1.5 text-xs font-medium text-txt-primary hover:border-accent">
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

      {/* RULE CONFIGS TAB */}
      {!loading && tab === "rules" && isAdmin && (
        <div className="space-y-3">
          {rules.map((r) => (
            <Card key={r.id} className="space-y-2">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <span className="font-mono text-sm font-semibold text-txt-primary">{r.key}</span>
                  <Badge tone={r.is_active ? "pass" : "neutral"}>v{r.version}</Badge>
                </div>
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => {
                    setEditingRule(r);
                    setEditingRuleJson(JSON.stringify(r.value_json, null, 2));
                  }}
                >
                  <Edit3 className="h-3.5 w-3.5" /> Edit JSON
                </Button>
              </div>
              <p className="text-xs text-txt-secondary">{r.description}</p>
              <pre className="overflow-x-auto rounded border border-borderSubtle bg-codeBg p-2.5 font-mono text-xs text-txt-secondary">
                {JSON.stringify(r.value_json, null, 2)}
              </pre>
            </Card>
          ))}
        </div>
      )}

      {/* TELEMETRY & AUDIT TAB */}
      {!loading && tab === "telemetry" && (
        <div className="grid gap-6 lg:grid-cols-2">
          <Card className="space-y-3">
            <h2 className="font-display text-base font-bold uppercase">Recent LLM Call Logs</h2>
            <div className="space-y-2 max-h-[520px] overflow-y-auto">
              {llmLogs.map((log) => (
                <div key={log.id} className="rounded-sm border border-borderSubtle bg-codeBg p-2.5 text-xs space-y-1">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-mono font-bold text-txt-primary">
                      {log.purpose} · {log.model}
                    </span>
                    <Badge tone={log.status === "SUCCESS" ? "pass" : log.status === "FAILED" ? "critical" : "medium"}>
                      {log.status} · {log.latency_ms}ms
                    </Badge>
                  </div>
                  {log.error_message && (
                    <p className="font-mono text-[11px] text-sev-critical break-all">{log.error_message}</p>
                  )}
                </div>
              ))}
            </div>
          </Card>

          {isAdmin && (
            <Card className="space-y-3">
              <h2 className="font-display text-base font-bold uppercase">Immutable Audit Trail</h2>
              <div className="space-y-2 max-h-[520px] overflow-y-auto">
                {auditLogs.map((al) => (
                  <div key={al.id} className="rounded-sm border border-borderSubtle bg-codeBg p-2.5 text-xs space-y-1">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-mono font-bold text-accent">{al.action}</span>
                      <span className="font-mono text-[10px] text-txt-muted">
                        {new Date(al.created_at).toLocaleString()}
                      </span>
                    </div>
                    <p className="font-mono text-[11px] text-txt-secondary">
                      Actor: {al.actor_email} · Target: {al.target_type}#{al.target_id}
                    </p>
                  </div>
                ))}
              </div>
            </Card>
          )}
        </div>
      )}

      {/* Time Shield Accommodation Modal */}
      <Modal
        open={Boolean(accommTarget)}
        onClose={() => setAccommTarget(null)}
        title={`Time Shield for ${accommTarget?.email ?? ""}`}
      >
        <div className="space-y-3">
          <Select label="Multiplier" value={accommMult} onChange={(e) => setAccommMult(e.target.value)}>
            <option value="1.00">1.00x (Standard)</option>
            <option value="1.25">1.25x (+25%)</option>
            <option value="1.50">1.50x (+50%)</option>
            <option value="2.00">2.00x (+100%)</option>
          </Select>
          <Input
            label="Reason"
            placeholder="Verified accommodation grant"
            value={accommReason}
            onChange={(e) => setAccommReason(e.target.value)}
          />
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setAccommTarget(null)}>Cancel</Button>
            <Button onClick={handleGrantAccommodation}>Save Shield</Button>
          </div>
        </div>
      </Modal>

      {/* Edit RuleConfig Modal */}
      <Modal
        open={Boolean(editingRule)}
        onClose={() => setEditingRule(null)}
        title={`Edit RuleConfig: ${editingRule?.key ?? ""}`}
      >
        <div className="space-y-3">
          <Textarea
            label="value_json"
            rows={6}
            className="font-mono text-xs"
            value={editingRuleJson}
            onChange={(e) => setEditingRuleJson(e.target.value)}
          />
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setEditingRule(null)}>Cancel</Button>
            <Button onClick={handleSaveRuleConfig}>Save Config</Button>
          </div>
        </div>
      </Modal>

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
          <label className="flex items-center gap-2 text-xs text-txt-secondary">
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
