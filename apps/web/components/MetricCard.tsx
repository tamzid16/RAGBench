import type { LucideIcon } from "lucide-react";
export function MetricCard({label,value,hint,icon:Icon}:{label:string;value:string;hint?:string;icon:LucideIcon}) {
  return <div className="card metric"><div className="metric-head"><span>{label}</span><Icon size={17} aria-hidden="true" /></div><strong>{value}</strong>{hint && <small>{hint}</small>}</div>;
}
