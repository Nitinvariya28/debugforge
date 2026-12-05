import type { HTMLAttributes, ReactNode } from "react";

interface CardProps extends HTMLAttributes<HTMLDivElement> {
  elevated?: boolean;
  accent?: boolean;
  interactive?: boolean;
  children: ReactNode;
}

export function Card({
  elevated = false,
  accent = false,
  interactive = false,
  className = "",
  children,
  ...rest
}: CardProps) {
  return (
    <div
      className={`relative rounded-md border p-4 sm:p-5 shadow-card transition-all duration-200 ${
        elevated ? "bg-elevated" : "bg-surface"
      } ${
        accent
          ? "border-accent-violet/55 shadow-glowViolet"
          : "border-borderSubtle"
      } ${
        interactive
          ? "hover:-translate-y-0.5 hover:border-accent/65 hover:shadow-glowCyan"
          : ""
      } ${className}`}
      {...rest}
    >
      <span className="pointer-events-none absolute top-0 left-0 h-2.5 w-2.5 rounded-tl-md border-t-2 border-l-2 border-accent-violet/65" />
      <span className="pointer-events-none absolute top-0 right-0 h-2.5 w-2.5 rounded-tr-md border-t-2 border-r-2 border-accent/65" />
      <span className="pointer-events-none absolute bottom-0 left-0 h-2.5 w-2.5 rounded-bl-md border-b-2 border-l-2 border-accent/40" />
      <span className="pointer-events-none absolute bottom-0 right-0 h-2.5 w-2.5 rounded-br-md border-b-2 border-r-2 border-accent-violet/40" />
      {children}
    </div>
  );
}
