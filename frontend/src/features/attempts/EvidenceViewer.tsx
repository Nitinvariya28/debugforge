import { lazy, Suspense, useMemo, useState } from "react";
import { Check, Copy, FileCode2, WrapText } from "lucide-react";
import type { EvidenceFile } from "@/lib/types";
import { defineDebugForgeThemes } from "@/lib/monacoTheme";
import { useUiPrefsStore } from "@/lib/themeStore";
import { Skeleton } from "@/components/ui/Modal";

const MonacoEditor = lazy(() => import("@monaco-editor/react"));

function inferLanguage(path: string, explicitLang?: string): string {
  if (explicitLang && explicitLang !== "text") return explicitLang;
  const ext = path.split(".").pop()?.toLowerCase() ?? "";
  const map: Record<string, string> = {
    py: "python",
    js: "javascript",
    jsx: "javascript",
    ts: "typescript",
    tsx: "typescript",
    sql: "sql",
    json: "json",
    yml: "yaml",
    yaml: "yaml",
    md: "markdown",
    html: "html",
    css: "css",
    go: "go",
    rs: "rust",
    java: "java",
    sh: "shell",
    log: "plaintext",
  };
  return map[ext] ?? "plaintext";
}

interface EvidenceViewerProps {
  files: EvidenceFile[];
  selectedPath: string | null;
  onSelectPath: (path: string) => void;
}

export function EvidenceViewer({ files, selectedPath, onSelectPath }: EvidenceViewerProps) {
  const { theme, editorFontSize } = useUiPrefsStore();
  const [wordWrap, setWordWrap] = useState(true);
  const [copied, setCopied] = useState(false);

  const activeFile = useMemo(
    () => files.find((f) => f.path === selectedPath) ?? files[0] ?? null,
    [files, selectedPath]
  );

  const handleCopy = async () => {
    if (!activeFile) return;
    try {
      await navigator.clipboard.writeText(activeFile.content);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      // Clipboard API unavailable in non-HTTPS contexts
    }
  };

  if (!activeFile) {
    return (
      <div className="flex h-full flex-col items-center justify-center p-6 text-center text-sm text-[var(--df-text-muted)]">
        <FileCode2 className="mb-2 h-8 w-8 text-[var(--df-border-strong)]" />
        <p>Select an evidence file or project brief from the explorer.</p>
      </div>
    );
  }

  return (
    <div className="flex h-full min-h-0 flex-col bg-[var(--df-bg-base)]">
      <div className="flex items-center justify-between border-b border-[var(--df-border)] bg-[var(--df-bg-surface)] px-2">
        <div className="flex items-center gap-1 overflow-x-auto py-1">
          {files.map((f) => {
            const active = f.path === activeFile.path;
            return (
              <button
                key={f.path}
                type="button"
                onClick={() => onSelectPath(f.path)}
                className={`shrink-0 rounded-md px-2.5 py-1 font-mono text-xs transition-colors ${
                  active
                    ? "bg-[var(--df-bg-base)] text-[var(--df-text-primary)] border border-[var(--df-border)]"
                    : "text-[var(--df-text-muted)] hover:text-[var(--df-text-primary)]"
                }`}
              >
                {f.path.split("/").pop()}
              </button>
            );
          })}
        </div>

        <div className="flex shrink-0 items-center gap-1 pl-2">
          <button
            type="button"
            onClick={() => setWordWrap((v) => !v)}
            title="Toggle word wrap"
            className={`rounded p-1.5 text-xs ${
              wordWrap
                ? "bg-[var(--df-accent)]/15 text-[var(--df-accent)]"
                : "text-[var(--df-text-muted)] hover:bg-[var(--df-bg-elevated)]"
            }`}
          >
            <WrapText className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            onClick={handleCopy}
            title="Copy file content"
            className="rounded p-1.5 text-xs text-[var(--df-text-muted)] hover:bg-[var(--df-bg-elevated)] hover:text-[var(--df-text-primary)]"
          >
            {copied ? <Check className="h-3.5 w-3.5 text-[var(--df-success)]" /> : <Copy className="h-3.5 w-3.5" />}
          </button>
        </div>
      </div>

      <div className="flex items-center justify-between border-b border-[var(--df-border)] bg-[var(--df-bg-surface)]/50 px-3 py-1 font-mono text-[11px] text-[var(--df-text-muted)]">
        <span>{activeFile.path}</span>
        <span>{activeFile.content.split("\n").length} lines · Ctrl+F to search</span>
      </div>

      <div className="min-h-0 flex-1">
        <Suspense
          fallback={
            <div className="space-y-2 p-4">
              <Skeleton className="h-4 w-3/4" />
              <Skeleton className="h-4 w-5/6" />
              <Skeleton className="h-4 w-2/3" />
              <Skeleton className="h-4 w-4/5" />
            </div>
          }
        >
          <MonacoEditor
            height="100%"
            language={inferLanguage(activeFile.path, activeFile.language)}
            value={activeFile.content}
            theme={theme === "light" ? "debugforge-light" : "debugforge-dark"}
            beforeMount={(monaco) => {
              defineDebugForgeThemes(monaco);
            }}
            options={{
              readOnly: true,
              fontSize: editorFontSize,
              fontFamily: "var(--df-font-mono)",
              minimap: { enabled: false },
              wordWrap: wordWrap ? "on" : "off",
              lineNumbers: "on",
              scrollBeyondLastLine: false,
              renderLineHighlight: "line",
              automaticLayout: true,
            }}
          />
        </Suspense>
      </div>
    </div>
  );
}
