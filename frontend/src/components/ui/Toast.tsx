import { create } from "zustand";
import { CheckCircle2, AlertTriangle, Info, X } from "lucide-react";

export type ToastKind = "success" | "error" | "info";

export interface ToastItem {
  id: string;
  kind: ToastKind;
  title: string;
  message?: string;
}

interface ToastState {
  items: ToastItem[];
  push: (kind: ToastKind, title: string, message?: string) => void;
  dismiss: (id: string) => void;
}

export const useToastStore = create<ToastState>((set) => ({
  items: [],
  push: (kind, title, message) => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
    set((s) => ({ items: [...s.items.slice(-4), { id, kind, title, message }] }));
    setTimeout(() => {
      set((s) => ({ items: s.items.filter((i) => i.id !== id) }));
    }, 4500);
  },
  dismiss: (id) => set((s) => ({ items: s.items.filter((i) => i.id !== id) })),
}));

export function ToastViewport() {
  const { items, dismiss } = useToastStore();
  if (items.length === 0) return null;

  return (
    <div className="fixed bottom-4 right-4 z-50 flex w-full max-w-sm flex-col gap-2 px-4 sm:px-0">
      {items.map((t) => {
        const icon =
          t.kind === "success" ? (
            <CheckCircle2 className="h-4 w-4 text-status-pass shrink-0" />
          ) : t.kind === "error" ? (
            <AlertTriangle className="h-4 w-4 text-sev-critical shrink-0" />
          ) : (
            <Info className="h-4 w-4 text-accent shrink-0" />
          );
        const border =
          t.kind === "success"
            ? "border-status-pass/50 shadow-glowPass"
            : t.kind === "error"
              ? "border-sev-critical/50 shadow-glowCrimson"
              : "border-accent/50 shadow-glowCyan";
        return (
          <div
            key={t.id}
            role="status"
            className={`hud-chamfer-sm flex items-start gap-3 border ${border} bg-surface p-3.5`}
          >
            {icon}
            <div className="min-w-0 flex-1">
              <p className="font-display text-xs font-bold uppercase tracking-wide text-txt-primary">
                {t.title}
              </p>
              {t.message && <p className="mt-0.5 text-xs text-txt-secondary">{t.message}</p>}
            </div>
            <button
              onClick={() => dismiss(t.id)}
              className="text-txt-muted hover:text-txt-primary"
              aria-label="Close notification"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        );
      })}
    </div>
  );
}
