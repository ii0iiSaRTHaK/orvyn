import { useState } from "react";
import { Monitor, MousePointer2, Volume2, Activity } from "lucide-react";
import type { SupportController } from "@/hooks/use-support-session";
import { post } from "@/lib/support-api";

type Kind = "crashes" | "audio" | "displays" | "target";
interface Observation { label: string; detail?: string; time?: string; index?: number }
const options = [
  { id: "crashes", label: "Crash timeline", icon: Activity },
  { id: "audio", label: "Audio devices", icon: Volume2 },
  { id: "displays", label: "Displays", icon: Monitor },
  { id: "target", label: "Find guide target", icon: MousePointer2 },
] as const;
const samples: Record<Kind, Observation[]> = {
  crashes: [{ label: "ExampleApp.exe", detail: "Application error", time: "2026-01-01T12:00:00Z" }],
  audio: [{ label: "Example speakers", detail: "OK" }, { label: "Example headphones", detail: "OK" }],
  displays: [{ label: "Example display", detail: "1920 × 1080 · Primary" }],
  target: [],
};

export function DeviceInsights({ controller }: { controller: SupportController }) {
  const { config, session, locked } = controller;
  const [kind, setKind] = useState<Kind>("crashes");
  const [result, setResult] = useState<Observation[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const target = session.item?.steps[session.step]?.target ?? "";

  async function inspect() {
    if (!config || busy || locked) return;
    setBusy(true); setError(""); setResult(null);
    try {
      if (session.device === "demo") { setResult(samples[kind]); return; }
      const response = await post<{ items: Observation[] }>(config.token, "/api/diagnose", { observation: kind, target });
      setResult(response.items);
    } catch (failure) { setError(failure instanceof Error ? failure.message : "Couldn’t inspect this PC."); }
    finally { setBusy(false); }
  }

  return <section className="device-insights" aria-label="Device observations">
    <h3>Device observations</h3>
    <p>Inspect recent application crashes, audio endpoints, displays, or the current guide target.</p>
    <div className="insight-options" role="group" aria-label="Observation type">
      {options.map(({ id, label, icon: Icon }) => <button type="button" className="gd-secondary" key={id}
        aria-pressed={kind === id} disabled={busy || (id === "target" && !target)}
        onClick={() => { setKind(id); setResult(null); setError(""); }}><Icon aria-hidden="true" />{label}</button>)}
    </div>
    {kind === "target" && <p>Target · <strong>{target}</strong>. On Windows, focus the relevant window within 5 seconds of inspecting.</p>}
    <button type="button" className="gd-primary" disabled={busy || locked} onClick={() => void inspect()}>
      {busy ? "Inspecting…" : session.device === "demo" ? "Show example" : "Inspect this PC"}
    </button>
    {session.device === "demo" && <p className="target-note">Examples are simulated. Connect this PC for live observations.</p>}
    {result && <div role="status">
      {result.length ? <ol className="observation-list">{result.map((item, index) =>
        <li key={index}><strong>{item.label || "Unnamed device"}</strong> · {item.detail}
          {item.time && <time dateTime={item.time}> · {new Date(item.time).toLocaleString()}</time>}
          {kind === "displays" && session.device === "windows" && item.index && <button className="gd-secondary" type="button"
            disabled={busy || locked} onClick={async () => {
              if (!config) return;
              setBusy(true); setError("");
              try {
                const shot = await post<{ name: string; data: string }>(config.token, "/api/diagnose",
                  { observation: "capture_display", target: String(item.index) });
                if (!controller.attachObserved(shot)) throw new Error("The display image could not be attached.");
              } catch (failure) { setError(failure instanceof Error ? failure.message : "Display capture failed."); }
              finally { setBusy(false); }
            }}>Attach this display</button>}
        </li>)}</ol> : <p>{kind === "target" ? "No matching visible control was found. Check the window and try again."
          : "No entries were reported. This does not rule out a problem."}</p>}
    </div>}
    {error && <p className="gd-error" role="alert">{error}</p>}
  </section>;
}
