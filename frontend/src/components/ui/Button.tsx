import type { ButtonHTMLAttributes, ReactNode } from "react";

type Variant = "primary" | "secondary" | "ghost" | "danger" | "gold";
type Size = "sm" | "md" | "lg";

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  size?: Size;
  loading?: boolean;
  children: ReactNode;
}

const VARIANT_CLASSES: Record<Variant, string> = {
  primary:
    "hud-chamfer-sm btn-arena-gradient text-cta-text font-display font-bold uppercase tracking-wider hover:brightness-110 shadow-glowViolet border border-transparent",
  secondary:
    "hud-chamfer-sm bg-elevated text-txt-primary font-display font-semibold uppercase tracking-wide border border-borderDefault hover:border-accent hover:text-accent hover:shadow-glowCyan",
  ghost:
    "rounded-xs bg-transparent text-txt-secondary hover:text-accent hover:bg-elevated/70 border border-transparent font-medium",
  danger:
    "hud-chamfer-sm bg-accent-crimsonSoft text-sev-critical border border-sev-critical/50 hover:bg-accent-crimson/25 font-display font-semibold uppercase tracking-wide",
  gold:
    "hud-chamfer-sm bg-accent-goldSoft text-accent-gold border border-accent-gold/55 hover:bg-accent-gold/25 font-display font-bold uppercase tracking-wide shadow-glowGold",
};

const SIZE_CLASSES: Record<Size, string> = {
  sm: "h-8 px-3.5 text-[11px] gap-1.5",
  md: "h-9 px-4 text-xs gap-2",
  lg: "h-11 px-6 text-[13px] gap-2",
};

export function Button({
  variant = "primary",
  size = "md",
  loading = false,
  disabled,
  className = "",
  children,
  ...rest
}: ButtonProps) {
  return (
    <button
      disabled={disabled || loading}
      className={`inline-flex items-center justify-center whitespace-nowrap transition-all duration-150 active:scale-[0.97] disabled:opacity-65 disabled:cursor-not-allowed ${VARIANT_CLASSES[variant]} ${SIZE_CLASSES[size]} ${className}`}
      {...rest}
    >
      {loading && (
        <span className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-current border-t-transparent" />
      )}
      {children}
    </button>
  );
}
