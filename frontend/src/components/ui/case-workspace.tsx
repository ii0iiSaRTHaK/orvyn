import { useState } from "react";
import { Download, FolderOpen, Save, Trash2 } from "lucide-react";
import type { SupportController } from "@/hooks/use-support-session";
import { downloadReport, readCases, reportText, writeCases, type SavedCase } from "@/lib/cases";

export function CaseWorkspace({ controller, resume }: { controller: SupportController; resume: () => void }) {
  const { session, config, locked } = controller;
  const [cases, setCases] = useState(readCases);
  const [before, setBefore] = useState(() => readCases().find(item => item.id === session.id)?.before ?? "");
  const [notice, setNotice] = useState("");
  const item = session.item;
  const report = () => reportText(item?.category ?? "Support session", session.checks,
    session.outcome, item?.steps.map(step => step.title) ?? [], before);

  function persist(next: SavedCase[], message: string) {
    try { writeCases(next); setCases(next); setNotice(message); }
    catch { setNotice("Browser storage is unavailable. You can still download the report."); }
  }
  function save() {
    if (!item || locked) return;
    const saved: SavedCase = { id: session.id, playbook: item.id, step: session.step,
      checks: session.checks, outcome: session.outcome, before: before.trim(), updated: new Date().toISOString() };
    persist([saved, ...cases.filter(entry => entry.id !== saved.id)].slice(0, 20), "Case saved in this browser.");
  }

  return <div className="gd-panel case-workspace">
    <h2>Case reports</h2>
    <p>Save guide progress on this browser or export a before and after report.</p>
    {item && <>
      <label className="case-field">Before you started (optional)
        <textarea rows={2} maxLength={500} value={before} onChange={event => setBefore(event.target.value)} />
      </label>
      <p className="target-note">This note is included when you save or export. Screenshots and chat messages are excluded.</p>
      <div className="flex flex-wrap gap-2">
        <button className="gd-primary" type="button" disabled={locked} onClick={save}><Save aria-hidden="true" /> Save case</button>
        <button className="gd-secondary" type="button" onClick={() => downloadReport(report())}>
          <Download aria-hidden="true" /> Download report
        </button>
      </div>
    </>}
    <h3>Saved cases</h3>
    {!cases.length && <p>No saved cases yet.</p>}
    {cases.map(saved => {
      const book = config?.playbooks.find(entry => entry.id === saved.playbook);
      return <div className="saved-case" key={saved.id}>
        <span><strong>{book?.category ?? "Unavailable playbook"}</strong><small>
          {saved.outcome === true ? "Resolved" : saved.outcome === false ? "Still open" : "In progress"} · {new Date(saved.updated).toLocaleDateString()}
        </small></span>
        <button className="gd-secondary" type="button" disabled={locked || !book} onClick={() => {
          controller.restore(saved); resume();
        }}><FolderOpen aria-hidden="true" /> Resume</button>
        <button className="gd-icon-button" type="button" aria-label={`Delete ${book?.category ?? "saved"} case`}
          onClick={() => persist(cases.filter(entry => entry.id !== saved.id), "Case removed from this browser.")}>
          <Trash2 aria-hidden="true" />
        </button>
      </div>;
    })}
    <p className="gd-feedback" role="status">{notice}</p>
  </div>;
}
