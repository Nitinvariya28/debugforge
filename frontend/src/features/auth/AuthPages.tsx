import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { ArrowLeft, Shield } from "lucide-react";

import { apiFetch, ApiClientError } from "@/lib/apiClient";
import { useAuthStore } from "@/lib/authStore";
import { loginSchema, registerSchema, type LoginFormValues, type RegisterFormValues } from "@/lib/schemas";
import type { UserSummary } from "@/lib/types";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { BrandMark } from "@/components/ui/BrandMark";

interface AuthResponse {
  access: string;
  user: UserSummary;
}

export function LoginPage() {
  const navigate = useNavigate();
  const setSession = useAuthStore((s) => s.setSession);
  const [serverError, setServerError] = useState("");

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginFormValues>({ resolver: zodResolver(loginSchema) });

  const onSubmit = async (values: LoginFormValues) => {
    setServerError("");
    try {
      const res = await apiFetch<AuthResponse>("/auth/login", { method: "POST", body: values });
      setSession(res.access, res.user);
      navigate("/dashboard");
    } catch (err) {
      setServerError(err instanceof ApiClientError ? err.message : "Unable to sign in.");
    }
  };

  return (
    <div className="flex min-h-screen flex-col justify-between bg-canvas arena-bg px-4 py-8">
      <div className="mx-auto w-full max-w-md">
        <Link
          to="/"
          className="inline-flex items-center gap-1.5 font-mono text-xs text-txt-muted hover:text-accent"
        >
          <ArrowLeft className="h-3.5 w-3.5" /> EXIT TO ARENA LOBBY
        </Link>
      </div>

      <div className="hud-chamfer mx-auto w-full max-w-md border border-accent/45 bg-surface p-7 shadow-modal space-y-6">
        <div className="space-y-2 border-b border-borderSubtle pb-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <BrandMark className="h-8 w-8" />
              <span className="font-display text-base font-bold uppercase tracking-wider">
                DebugForge
              </span>
            </div>
            <span className="inline-flex items-center gap-1 font-mono text-[10px] uppercase text-accent">
              <Shield className="h-3 w-3" /> AUTH TERMINAL
            </span>
          </div>
          <h1 className="font-display text-xl font-bold uppercase text-txt-primary pt-1">
            Operator Sign In
          </h1>
          <p className="text-xs text-txt-secondary">
            Authenticate to enter your active debugging campaigns and ranked ledger.
          </p>
        </div>

        {serverError && (
          <div className="hud-chamfer-sm border border-sev-critical/50 bg-accent-crimsonSoft px-3 py-2 text-xs text-sev-critical">
            {serverError}
          </div>
        )}

        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
          <Input
            label="Operator Email"
            type="email"
            placeholder="operator@debugforge.dev"
            error={errors.email?.message}
            {...register("email")}
          />
          <Input
            label="Passkey"
            type="password"
            placeholder="••••••••"
            error={errors.password?.message}
            {...register("password")}
          />
          <Button type="submit" className="w-full" size="lg" loading={isSubmitting}>
            Sign In
          </Button>
        </form>

        <p className="border-t border-borderSubtle pt-4 text-center text-xs text-txt-secondary">
          New recruit?{" "}
          <Link to="/register" className="font-semibold text-accent hover:underline">
            Register Operator Account
          </Link>
        </p>
      </div>

      <div />
    </div>
  );
}

export function RegisterPage() {
  const navigate = useNavigate();
  const setSession = useAuthStore((s) => s.setSession);
  const [serverError, setServerError] = useState("");

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<RegisterFormValues>({ resolver: zodResolver(registerSchema) });

  const onSubmit = async (values: RegisterFormValues) => {
    setServerError("");
    try {
      const res = await apiFetch<AuthResponse>("/auth/register", { method: "POST", body: values });
      setSession(res.access, res.user);
      navigate("/dashboard");
    } catch (err) {
      setServerError(err instanceof ApiClientError ? err.message : "Registration failed.");
    }
  };

  return (
    <div className="flex min-h-screen flex-col justify-between bg-canvas arena-bg px-4 py-8">
      <div className="mx-auto w-full max-w-md">
        <Link
          to="/"
          className="inline-flex items-center gap-1.5 font-mono text-xs text-txt-muted hover:text-accent"
        >
          <ArrowLeft className="h-3.5 w-3.5" /> EXIT TO ARENA LOBBY
        </Link>
      </div>

      <div className="hud-chamfer mx-auto w-full max-w-md border border-accent/45 bg-surface p-7 shadow-modal space-y-6">
        <div className="space-y-2 border-b border-borderSubtle pb-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <BrandMark className="h-8 w-8" />
              <span className="font-display text-base font-bold uppercase tracking-wider">
                DebugForge
              </span>
            </div>
            <span className="font-mono text-[10px] uppercase text-accent-gold">RANK: RECRUIT</span>
          </div>
          <h1 className="font-display text-xl font-bold uppercase text-txt-primary pt-1">
            Enlist In The Arena
          </h1>
          <p className="text-xs text-txt-secondary">
            Start at Level 1 across 25 engineering tracks and earn ranked XP.
          </p>
        </div>

        {serverError && (
          <div className="hud-chamfer-sm border border-sev-critical/50 bg-accent-crimsonSoft px-3 py-2 text-xs text-sev-critical">
            {serverError}
          </div>
        )}

        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
          <Input
            label="Callsign / Display Name"
            placeholder="Nia Sharma"
            error={errors.display_name?.message}
            {...register("display_name")}
          />
          <Input
            label="Email"
            type="email"
            placeholder="you@example.com"
            error={errors.email?.message}
            {...register("email")}
          />
          <Input
            label="Passkey"
            type="password"
            placeholder="At least 8 characters"
            error={errors.password?.message}
            {...register("password")}
          />
          <Button type="submit" className="w-full" size="lg" loading={isSubmitting}>
            Create Account
          </Button>
        </form>

        <p className="border-t border-borderSubtle pt-4 text-center text-xs text-txt-secondary">
          Already enlisted?{" "}
          <Link to="/login" className="font-semibold text-accent hover:underline">
            Sign in
          </Link>
        </p>
      </div>

      <div />
    </div>
  );
}
