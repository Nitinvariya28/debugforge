import type { ReactNode } from "react";
import { X } from "lucide-react";

export function Modal({
  open,
  title,
  onClose,
  children,
  maxWidth = "max-w-lg",
}: {
  open: boolean;
  title: string;
  onClose: () => void;
  children: ReactNode;
  maxWidth?: string;
}) {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
      <div
        role="dialog"
        aria-modal="true"
        className={`hud-chamfer w-full ${maxWidth} border border-accent/40 bg-surface shadow-modal`}
      >
        <div className="flex items-center justify-between border-b border-borderSubtle bg-primaryBg px-5 py-3.5">
          <h3 className="font-display text-sm font-bold uppercase tracking-wider text-txt-primary">
            {title}
          </h3>
          <button
            onClick={onClose}
            className="rounded-xs p-1 text-txt-muted hover:bg-elevated hover:text-accent"
            aria-label="Close modal"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
        <div className="max-h-[80vh] overflow-y-auto p-5">{children}</div>
      </div>
    </div>
  );
}

export function Skeleton({ className = "h-4 w-full" }: { className?: string }) {
  return <div className={`animate-pulse rounded-sm bg-elevated/80 ${className}`} />;
}
