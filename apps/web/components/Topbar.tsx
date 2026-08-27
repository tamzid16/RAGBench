import { Activity, CircleDot } from "lucide-react";

export function Topbar({ title, subtitle }: { title: string; subtitle: string }) {
  return <header className="topbar">
    <div><h1>{title}</h1><p>{subtitle}</p></div>
    <div className="status" aria-label="Environment status">
      <CircleDot size={14} aria-hidden="true" /> local lab
      <span className="divider" aria-hidden="true" />
      <Activity size={14} aria-hidden="true" /> reproducible runs
    </div>
  </header>;
}
