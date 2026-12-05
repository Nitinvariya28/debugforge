export type UserRole = "LEARNER" | "REVIEWER" | "ADMIN";

export interface UserSummary {
  id: number;
  email: string;
  role: UserRole;
  display_name: string;
}

export interface MeProfile extends UserSummary {
  preferred_track: string | null;
  total_xp: number;
  current_streak: number;
  longest_streak: number;
  active_accommodation_multiplier: string;
}

export interface PaginatedResponse<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface TrackSummary {
  slug: string;
  name: string;
  family: "LANGUAGE" | "DATABASE" | "FRONTEND" | "FRAMEWORK" | "STACK";
  track_type: string;
  total_levels: number;
  prerequisites: string[];
  unlocked: boolean;
  missing_prerequisites: string[];
  projects_eligible_count: number;
  l11_14_available: boolean;
  completed_levels: number;
  description?: string;
  active_attempt_id?: string | null;
}

export interface LevelItem {
  number: number;
  stage: string;
  title: string;
  case_source: "LLM" | "PROJECT_BANK" | "MASTER_PROJECT";
  time_limit_seconds: number;
  pass_mark: string;
  state: "LOCKED" | "AVAILABLE" | "IN_PROGRESS" | "PASSED";
  best_score: string | null;
  locked_until: string | null;
  can_start: boolean;
  block_reason: string | null;
  active_attempt_id: string | null;
}

export interface ProgressResponse {
  active_attempt: {
    id: string;
    track: string;
    level_number: number;
    status: string;
    deadline_at: string | null;
  } | null;
  tracks: {
    slug: string;
    name: string;
    total_levels: number;
    passed_levels: number;
    current_level: number;
  }[];
  recent_attempts: {
    id: string;
    track: string;
    level_number: number;
    status: string;
    created_at: string;
  }[];
}

export interface AnalyticsResponse {
  category_mastery: Record<string, number>;
  weak_categories: string[];
  three_fail_levels: { track__slug: string; level__number: number }[];
  recommended_notes: { category: string; title: string; summary: string }[];
}

export interface XpLedgerResponse {
  total_xp: number;
  ledger: PaginatedResponse<{
    amount: number;
    reason: string;
    attempt_id: string | null;
    created_at: string;
  }>;
}

export interface AchievementsResponse {
  earned: {
    slug: string;
    title: string;
    description: string;
    badge_icon: string;
    xp_reward: number;
    earned_at: string;
  }[];
  locked: {
    slug: string;
    title: string;
    description: string;
    badge_icon: string;
    xp_reward: number;
  }[];
}

export interface EvidenceFile {
  path: string;
  language: string;
  content: string;
}

export interface FindingInputItem {
  title: string;
  status: "Confirmed" | "Hypothesis";
  severity: "Critical" | "High" | "Medium" | "Low";
  location: string;
  root_cause: string;
  expected_vs_actual: string;
  impact: string;
  correction: string;
  prevention: string;
}

export interface ReportContentJson {
  case_summary: string;
  findings: FindingInputItem[];
  finding_chains: {
    chain_title?: string;
    steps?: string[];
    root_cause?: string;
    system_impact?: string;
  }[];
}

export interface AttemptDetail {
  id: string;
  track: string;
  level_number: number;
  case_kind: "LLM_CASE" | "PROJECT_BANK" | "MASTER_PROJECT";
  status: string;
  server_now: string;
  started_at: string | null;
  deadline_at: string | null;
  grace_seconds: number;
  case: {
    title: string;
    scenario_md: string;
    learner_task_md: string;
    evidence: EvidenceFile[];
  } | null;
  project_brief: {
    project_code: string;
    title: string;
    brief_md: string;
    manifest_paths: string[];
  } | null;
  draft: {
    version: number;
    word_count: number;
    content_json: Partial<ReportContentJson>;
  };
  hints_used: {
    hint_number: number;
    prompt_question: string;
    hint_text: string;
    xp_penalty_pct: number;
  }[];
  limits: {
    max_words: number;
    max_finding_blocks: number;
    hints_allowed: number;
  };
}

export interface AttemptResult {
  evaluation_id: number;
  attempt_id: string;
  status: string;
  total_score: string;
  pass_mark: string;
  passed: boolean;
  gate_applied: boolean;
  matched_summary: {
    matched_count: number;
    total_reference_count: number;
  };
  criteria_marks: Record<string, number>;
  missed_categories: string[];
  false_positives: { learner_finding?: string; reason?: string }[];
  feedback: {
    strengths: string[];
    notes: string;
  };
  xp_awarded: number;
  can_dispute: boolean;
  reference_reveal: {
    reference_solution_md: string | null;
    reference_findings: {
      finding_key: string;
      title: string;
      category: string;
      severity: string;
      evidence: Record<string, unknown>;
      root_cause_md: string;
      accepted_fixes_md: string;
    }[];
    finding_chains: unknown[];
  } | null;
}
