import type { Config } from "tailwindcss";

export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  darkMode: ["class", '[data-theme="dark"]'],
  theme: {
    extend: {
      colors: {
        canvas: "var(--df-bg-canvas)",
        primaryBg: "var(--df-bg-primary)",
        surface: "var(--df-bg-surface)",
        elevated: "var(--df-bg-elevated)",
        codeBg: "var(--df-bg-code)",
        borderSubtle: "var(--df-border-subtle)",
        borderDefault: "var(--df-border-default)",
        borderStrong: "var(--df-border-strong)",
        cta: {
          solid: "var(--df-cta-solid)",
          hover: "var(--df-cta-hover)",
          text: "var(--df-cta-text)",
        },
        accent: {
          DEFAULT: "var(--df-accent-cyan)",
          violet: "var(--df-accent-primary)",
          violetHover: "var(--df-accent-primary-hover)",
          violetSoft: "var(--df-accent-primary-soft)",
          soft: "var(--df-accent-cyan-soft)",
          neon: "var(--df-accent-neon)",
          crimson: "var(--df-accent-crimson)",
          crimsonSoft: "var(--df-accent-crimson-soft)",
          gold: "var(--df-accent-gold)",
          goldSoft: "var(--df-accent-gold-soft)",
          cyan: "var(--df-accent-cyan)",
          cyanSoft: "var(--df-accent-cyan-soft)",
          blue: "var(--df-accent-blue)",
        },
        txt: {
          primary: "var(--df-text-primary)",
          secondary: "var(--df-text-secondary)",
          muted: "var(--df-text-muted)",
          inverse: "var(--df-text-inverse)",
        },
        status: {
          pass: "var(--df-status-pass)",
        },
        sev: {
          critical: "var(--df-sev-critical)",
          high: "var(--df-sev-high)",
          medium: "var(--df-sev-medium)",
          low: "var(--df-sev-low)",
        },
      },
      fontFamily: {
        sans: ["Inter", "-apple-system", "BlinkMacSystemFont", "Segoe UI", "sans-serif"],
        display: ["Chakra Petch", "Inter", "sans-serif"],
        mono: ["JetBrains Mono", "Fira Code", "ui-monospace", "SFMono-Regular", "monospace"],
      },
      borderRadius: {
        xs: "4px",
        sm: "6px",
        md: "10px",
        lg: "14px",
      },
      boxShadow: {
        card: "var(--df-shadow-card)",
        modal: "var(--df-shadow-modal)",
        glowCyan: "var(--df-glow-cyan)",
        glowViolet: "var(--df-glow-violet)",
        glowCrimson: "var(--df-glow-crimson)",
        glowGold: "var(--df-glow-gold)",
        glowPass: "var(--df-glow-pass)",
      },
    },
  },
  plugins: [],
} satisfies Config;
