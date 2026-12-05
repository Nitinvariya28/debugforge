import { create } from "zustand";

export type ThemeMode = "dark" | "light";

interface UiPrefsState {
  theme: ThemeMode;
  editorFontSize: number;
  sidebarCollapsed: boolean;
  setTheme: (theme: ThemeMode) => void;
  toggleTheme: () => void;
  setEditorFontSize: (size: number) => void;
  toggleSidebar: () => void;
}

const PREFS_KEY = "df_ui_prefs";

function loadInitialPrefs(): { theme: ThemeMode; editorFontSize: number } {
  try {
    const raw = localStorage.getItem(PREFS_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      return {
        theme: parsed.theme === "light" ? "light" : "dark",
        editorFontSize:
          typeof parsed.editorFontSize === "number" &&
          parsed.editorFontSize >= 12 &&
          parsed.editorFontSize <= 20
            ? parsed.editorFontSize
            : 14,
      };
    }
  } catch {
    // ignore storage errors
  }
  return { theme: "dark", editorFontSize: 14 };
}

function applyThemeToDom(theme: ThemeMode) {
  if (typeof document !== "undefined") {
    document.documentElement.setAttribute("data-theme", theme);
  }
}

const initial = loadInitialPrefs();
applyThemeToDom(initial.theme);

export const useUiPrefsStore = create<UiPrefsState>((set, get) => ({
  theme: initial.theme,
  editorFontSize: initial.editorFontSize,
  sidebarCollapsed: false,
  setTheme: (theme) => {
    applyThemeToDom(theme);
    set({ theme });
    try {
      localStorage.setItem(PREFS_KEY, JSON.stringify({ theme, editorFontSize: get().editorFontSize }));
    } catch {
      // ignore
    }
  },
  toggleTheme: () => {
    const next = get().theme === "dark" ? "light" : "dark";
    get().setTheme(next);
  },
  setEditorFontSize: (size) => {
    const clamped = Math.min(20, Math.max(12, size));
    set({ editorFontSize: clamped });
    try {
      localStorage.setItem(PREFS_KEY, JSON.stringify({ theme: get().theme, editorFontSize: clamped }));
    } catch {
      // ignore
    }
  },
  toggleSidebar: () => set((s) => ({ sidebarCollapsed: !s.sidebarCollapsed })),
}));
