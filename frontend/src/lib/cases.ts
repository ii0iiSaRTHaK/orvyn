export type CheckResult = "resolved" | "improved" | "unchanged";
export interface StepCheck { step: number; result: CheckResult; time: string }
export interface SavedCase {
  id: string;
  playbook: string;
  step: number;
  checks: StepCheck[];
  outcome: boolean | null;
  before?: string;
  updated: string;
}

const key = "orvyn-saved-cases-v1";
const results: CheckResult[] = ["resolved", "improved", "unchanged"];

export function readCases(): SavedCase[] {
  try {
    const raw: unknown = JSON.parse(localStorage.getItem(key) ?? "[]");
    if (!Array.isArray(raw)) return [];
    return raw.filter((item): item is SavedCase => item && typeof item.id === "string" &&
      typeof item.playbook === "string" && Number.isInteger(item.step) && item.step >= 0 &&
      typeof item.updated === "string" && (item.before === undefined || typeof item.before === "string") &&
      (item.outcome === null || typeof item.outcome === "boolean") &&
      Array.isArray(item.checks) && item.checks.every((check: StepCheck) => check &&
        Number.isInteger(check.step) && check.step >= 0 && results.includes(check.result) && typeof check.time === "string")).slice(0, 20);
  } catch { return []; }
}

export function writeCases(cases: SavedCase[]) {
  localStorage.setItem(key, JSON.stringify(cases.slice(0, 20)));
}

export function reportText(title: string, checks: StepCheck[], outcome: boolean | null, titles: string[], before = "") {
  return [
    "Orvyn troubleshooting report", `Issue category: ${title}`,
    `Before: ${before.trim() || "Issue reported by the user."}`,
    ...checks.map(check => `Step ${check.step + 1} · ${titles[check.step] ?? "Guide step"}: ${check.result}`),
    `After: ${outcome === true ? "Resolved by user" : outcome === false ? "Still happening" : "Not yet confirmed"}`,
    "Results are user-reported. No screenshots or conversation text are included.",
  ].join("\n");
}

export function downloadReport(text: string) {
  const url = URL.createObjectURL(new Blob([text], { type: "text/plain;charset=utf-8" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = "orvyn-troubleshooting-report.txt";
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
