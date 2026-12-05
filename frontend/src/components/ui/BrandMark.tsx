export function BrandMark({ className = "h-8 w-8" }: { className?: string }) {
  return (
    <span
      className={`hud-chamfer-sm relative inline-flex items-center justify-center border border-accent/50 bg-accent-soft text-accent shadow-glowCyan ${className}`}
      aria-hidden="true"
    >
      <svg viewBox="0 0 24 24" fill="none" className="h-4 w-4">
        <path
          d="M12 2L20 6.5V17.5L12 22L4 17.5V6.5L12 2Z"
          stroke="currentColor"
          strokeWidth="1.6"
          strokeLinejoin="round"
        />
        <path
          d="M9 9.5L12 12L9 14.5M12.5 14.5H15.5"
          stroke="#FFFFFF"
          strokeWidth="1.7"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
    </span>
  );
}
