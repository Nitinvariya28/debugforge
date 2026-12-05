import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { apiFetch } from "@/lib/apiClient";
import { useAuthStore } from "@/lib/authStore";
import { computeServerOffsetMs, evaluateTimerState, formatCountdown } from "@/lib/timerSync";
import { computePlayerRank } from "@/lib/rankSystem";
import { AttemptResultPage } from "@/features/results/AttemptResultPage";
import { LoginPage } from "@/features/auth/AuthPages";
import { LandingPage } from "@/features/landing/LandingPage";
import { buildReportMarkdownTemplate } from "@/features/attempts/ReportForm";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("DebugForge Frontend Unit & Component Suite", () => {
  beforeEach(() => {
    useAuthStore.setState({ accessToken: null, user: null, bootstrapped: true });
    vi.restoreAllMocks();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("single-flight refreshes on parallel 401 responses", async () => {
    useAuthStore.getState().setSession("expired-token", {
      id: 1,
      email: "dev@debugforge.test",
      role: "LEARNER",
      display_name: "Dev",
    });

    let refreshCount = 0;
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/auth/refresh")) {
        refreshCount += 1;
        return jsonResponse({ access: "fresh-token" }, 200);
      }
      const headers = (init?.headers || {}) as Record<string, string>;
      if (headers.Authorization === "Bearer expired-token") {
        return jsonResponse({ detail: "Expired" }, 401);
      }
      if (headers.Authorization === "Bearer fresh-token") {
        return jsonResponse({ ok: true, endpoint: url }, 200);
      }
      return jsonResponse({ detail: "Unauthorized" }, 401);
    });
    vi.stubGlobal("fetch", fetchMock);

    const [a, b] = await Promise.all([
      apiFetch<{ ok: boolean }>("/me/progress"),
      apiFetch<{ ok: boolean }>("/me/analytics"),
    ]);

    expect(a.ok).toBe(true);
    expect(b.ok).toBe(true);
    expect(refreshCount).toBe(1);
    expect(useAuthStore.getState().accessToken).toBe("fresh-token");
  });

  it("evaluates UTC countdown urgency and grace window transitions", () => {
    const start = "2026-12-05T10:00:00.000Z";
    const deadline = "2026-12-05T10:30:00.000Z"; // 1800s window
    const offset = computeServerOffsetMs("2026-12-05T10:05:00.000Z", Date.parse("2026-12-05T10:05:00.000Z"));
    expect(offset).toBe(0);

    const normal = evaluateTimerState({
      startedAtIso: start,
      deadlineAtIso: deadline,
      graceSeconds: 30,
      serverOffsetMs: 0,
      isProjectLevel: false,
      clientNowMs: Date.parse("2026-12-05T10:05:00.000Z"), // 25m left (<50% elapsed)
    });
    expect(normal.urgency).toBe("NORMAL");
    expect(formatCountdown(normal.remainingSeconds)).toBe("25:00");

    const warn50 = evaluateTimerState({
      startedAtIso: start,
      deadlineAtIso: deadline,
      graceSeconds: 30,
      serverOffsetMs: 0,
      isProjectLevel: false,
      clientNowMs: Date.parse("2026-12-05T10:22:00.000Z"), // 8m left (<=10m cutoff)
    });
    expect(warn50.urgency).toBe("WARNING_50");

    const urgent = evaluateTimerState({
      startedAtIso: start,
      deadlineAtIso: deadline,
      graceSeconds: 30,
      serverOffsetMs: 0,
      isProjectLevel: false,
      clientNowMs: Date.parse("2026-12-05T10:29:00.000Z"), // 1m left
    });
    expect(urgent.urgency).toBe("URGENT");

    const grace = evaluateTimerState({
      startedAtIso: start,
      deadlineAtIso: deadline,
      graceSeconds: 30,
      serverOffsetMs: 0,
      isProjectLevel: false,
      clientNowMs: Date.parse("2026-12-05T10:30:10.000Z"), // 10s past deadline, 20s grace left
    });
    expect(grace.urgency).toBe("GRACE");
    expect(grace.inGraceWindow).toBe(true);
    expect(grace.remainingSeconds).toBe(20);

    const expired = evaluateTimerState({
      startedAtIso: start,
      deadlineAtIso: deadline,
      graceSeconds: 30,
      serverOffsetMs: 0,
      isProjectLevel: false,
      clientNowMs: Date.parse("2026-12-05T10:30:35.000Z"), // past 30s grace
    });
    expect(expired.urgency).toBe("EXPIRED");
    expect(expired.expired).toBe(true);
  });

  it("enforces strict pre-pass isolation on AttemptResultPage", async () => {
    const failedPayload = {
      evaluation_id: 10,
      attempt_id: "11111111-1111-1111-1111-111111111111",
      status: "EVALUATED",
      total_score: "48.0",
      pass_mark: "70.0",
      passed: false,
      gate_applied: true,
      matched_summary: { matched_count: 1, total_reference_count: 3 },
      criteria_marks: { accuracy: 40, root_cause: 50 },
      missed_categories: ["concurrency"],
      false_positives: [],
      feedback: { strengths: ["Correct symptom summary"], notes: "Check lock scope." },
      xp_awarded: 0,
      can_dispute: true,
      reference_reveal: null,
    };

    vi.stubGlobal(
      "fetch",
      vi.fn(async () => jsonResponse(failedPayload, 200))
    );

    render(
      <MemoryRouter initialEntries={["/attempts/11111111-1111-1111-1111-111111111111/result"]}>
        <Routes>
          <Route path="/attempts/:id/result" element={<AttemptResultPage />} />
        </Routes>
      </MemoryRouter>
    );

    expect(await screen.findByText(/Critical Finding Gate Applied/i)).toBeInTheDocument();
    expect(screen.getByText(/Reference Solution Locked/i)).toBeInTheDocument();
    expect(screen.queryByText(/Reference Solution & Ground-Truth Findings/i)).not.toBeInTheDocument();
  });

  it("reveals reference findings on AttemptResultPage only when passed", async () => {
    const passedPayload = {
      evaluation_id: 11,
      attempt_id: "22222222-2222-2222-2222-222222222222",
      status: "EVALUATED",
      total_score: "88.0",
      pass_mark: "70.0",
      passed: true,
      gate_applied: false,
      matched_summary: { matched_count: 2, total_reference_count: 2 },
      criteria_marks: { accuracy: 90, fix_quality: 85 },
      missed_categories: [],
      false_positives: [],
      feedback: { strengths: ["Exact line citation"], notes: "Well diagnosed." },
      xp_awarded: 120,
      can_dispute: true,
      reference_reveal: {
        reference_solution_md: "Use SELECT FOR UPDATE on stock row.",
        reference_findings: [
          {
            finding_key: "F-01",
            title: "Missing row lock allows double decrement",
            category: "concurrency",
            severity: "CRITICAL",
            evidence: { path: "orders.py", start_line: 42 },
            root_cause_md: "Read-then-write runs outside transaction lock.",
            accepted_fixes_md: "Wrap query in select_for_update().",
          },
        ],
        finding_chains: [],
      },
    };

    vi.stubGlobal(
      "fetch",
      vi.fn(async () => jsonResponse(passedPayload, 200))
    );

    render(
      <MemoryRouter initialEntries={["/attempts/22222222-2222-2222-2222-222222222222/result"]}>
        <Routes>
          <Route path="/attempts/:id/result" element={<AttemptResultPage />} />
        </Routes>
      </MemoryRouter>
    );

    expect(await screen.findByText(/Reference Solution & Ground-Truth Findings/i)).toBeInTheDocument();
    expect(screen.getByText(/Missing row lock allows double decrement/i)).toBeInTheDocument();
  });

  it("validates LoginPage fields before calling login API", async () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();

    render(
      <MemoryRouter initialEntries={["/login"]}>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
        </Routes>
      </MemoryRouter>
    );

    await user.click(screen.getByRole("button", { name: /sign in/i }));
    await waitFor(() => {
      expect(screen.getByText(/Enter a valid email address/i)).toBeInTheDocument();
    });
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("computes gaming rank tiers and runs LandingPage interactive bug-hunt", async () => {
    const recruit = computePlayerRank(120);
    expect(recruit.tier).toBe("RECRUIT");
    expect(recruit.level).toBe(1);

    const hunter = computePlayerRank(1850);
    expect(hunter.tier).toBe("BUG HUNTER");
    expect(hunter.level).toBe(8);

    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <LandingPage />
      </MemoryRouter>
    );

    await user.click(screen.getByRole("button", { name: /Fire Evaluation/i }));
    expect(await screen.findByText(/MISSION CLEARED/i)).toBeInTheDocument();

    const tpl = buildReportMarkdownTemplate("css", 1, false);
    expect(tpl).toContain("## Case Summary");
    expect(tpl).toContain("### Finding 1:");
    expect(tpl).toContain("- **Location:**");
    expect(tpl).not.toContain("## Finding Chains");

    const masterTpl = buildReportMarkdownTemplate("cs-09", 15, true);
    expect(masterTpl).toContain("## Finding Chains");
  });
});
