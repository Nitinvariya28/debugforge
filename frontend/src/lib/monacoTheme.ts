import type * as Monaco from "monaco-editor";

export function defineDebugForgeThemes(monaco: typeof Monaco): void {
  monaco.editor.defineTheme("debugforge-dark", {
    base: "vs-dark",
    inherit: true,
    rules: [
      { token: "comment", foreground: "64779E", fontStyle: "italic" },
      { token: "keyword", foreground: "00E5FF" },
      { token: "string", foreground: "00E676" },
      { token: "number", foreground: "FFB800" },
      { token: "type", foreground: "FF7A2F" },
      { token: "identifier", foreground: "E2ECFF" },
    ],
    colors: {
      "editor.background": "#080B14",
      "editor.foreground": "#E2ECFF",
      "editorGutter.background": "#06080F",
      "editorLineNumber.foreground": "#3B5184",
      "editorLineNumber.activeForeground": "#00E5FF",
      "editor.lineHighlightBackground": "#101626",
      "editor.selectionBackground": "#00E5FF30",
      "editorCursor.foreground": "#00E5FF",
    },
  });

  monaco.editor.defineTheme("debugforge-light", {
    base: "vs",
    inherit: true,
    rules: [
      { token: "comment", foreground: "64748B", fontStyle: "italic" },
      { token: "keyword", foreground: "0284C7" },
      { token: "string", foreground: "059669" },
      { token: "number", foreground: "D97706" },
    ],
    colors: {
      "editor.background": "#F1F5FC",
      "editorGutter.background": "#E5ECF8",
      "editorLineNumber.foreground": "#64748B",
      "editor.lineHighlightBackground": "#D3DDF066",
      "editor.selectionBackground": "#0284C726",
    },
  });
}
