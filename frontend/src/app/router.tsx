import { useEffect } from "react";
import { BrowserRouter, Navigate, Outlet, Route, Routes } from "react-router-dom";
import { bootstrapSession } from "@/lib/apiClient";
import { useAuthStore } from "@/lib/authStore";
import { useUiPrefsStore } from "@/lib/themeStore";
import { AppShell } from "@/app/layout/AppShell";
import { ToastViewport } from "@/components/ui/Toast";
import { Skeleton } from "@/components/ui/Modal";
import { LandingPage } from "@/features/landing/LandingPage";
import { LoginPage, RegisterPage } from "@/features/auth/AuthPages";
import { DashboardPage } from "@/features/dashboard/DashboardPage";
import { TracksPage } from "@/features/tracks/TracksPage";
import { TrackLevelsPage } from "@/features/tracks/TrackLevelsPage";
import { AnalyticsPage } from "@/features/analytics/AnalyticsPage";
import { ActivityPage, ProfilePage, SettingsPage } from "@/features/profile/ProfilePages";
import { AttemptWorkspacePage } from "@/features/attempts/AttemptWorkspacePage";
import { AttemptResultPage } from "@/features/results/AttemptResultPage";
import { AdminConsolePage } from "@/features/admin/AdminPages";

function AuthLoadingScreen() {
  return (
    <div className="flex min-h-screen items-center justify-center bg-[var(--df-bg-base)] p-6">
      <div className="w-full max-w-md space-y-3">
        <Skeleton className="h-8 w-40 mx-auto" />
        <Skeleton className="h-32 w-full" />
      </div>
    </div>
  );
}

function ProtectedRoute() {
  const { user, bootstrapped } = useAuthStore();
  if (!bootstrapped) return <AuthLoadingScreen />;
  if (!user) return <Navigate to="/login" replace />;
  return <Outlet />;
}

function StaffRoute() {
  const { user, bootstrapped } = useAuthStore();
  if (!bootstrapped) return <AuthLoadingScreen />;
  if (!user) return <Navigate to="/login" replace />;
  if (user.role !== "ADMIN" && user.role !== "REVIEWER") {
    return <Navigate to="/dashboard" replace />;
  }
  return <Outlet />;
}

function PublicOnlyRoute() {
  const { user, bootstrapped } = useAuthStore();
  if (!bootstrapped) return <AuthLoadingScreen />;
  if (user) return <Navigate to="/dashboard" replace />;
  return <Outlet />;
}

function ShellLayout() {
  return (
    <AppShell>
      <Outlet />
    </AppShell>
  );
}

export function AppRouter() {
  const theme = useUiPrefsStore((s) => s.theme);

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
  }, [theme]);

  useEffect(() => {
    void bootstrapSession();
  }, []);

  return (
    <BrowserRouter>
      <ToastViewport />
      <Routes>
        {/* Public Marketing & Auth */}
        <Route path="/" element={<LandingPage />} />
        <Route element={<PublicOnlyRoute />}>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
        </Route>

        {/* Learner Shell Routes */}
        <Route element={<ProtectedRoute />}>
          <Route element={<ShellLayout />}>
            <Route path="/dashboard" element={<DashboardPage />} />
            <Route path="/tracks" element={<TracksPage />} />
            <Route path="/tracks/:slug" element={<TrackLevelsPage />} />
            <Route path="/analytics" element={<AnalyticsPage />} />
            <Route path="/activity" element={<ActivityPage />} />
            <Route path="/profile" element={<ProfilePage />} />
            <Route path="/settings" element={<SettingsPage />} />
            <Route path="/attempts/:id/result" element={<AttemptResultPage />} />
          </Route>

          {/* Distraction-Free Attempt IDE Workspace */}
          <Route path="/attempts/:id" element={<AttemptWorkspacePage />} />
        </Route>

        {/* Staff / Admin Console */}
        <Route element={<StaffRoute />}>
          <Route element={<ShellLayout />}>
            <Route path="/admin/*" element={<AdminConsolePage />} />
          </Route>
        </Route>

        {/* Fallback */}
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
}
