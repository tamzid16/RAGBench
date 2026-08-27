export function MiniBars({ values, labels }: { values: number[]; labels?: string[] }) {
  const max = Math.max(...values, 1);
  const summary = values.map((value, index) => `${labels?.[index] ?? `series ${index + 1}`}: ${value.toFixed(2)}`).join(", ");
  return <div className="mini-bars" role="img" aria-label={`Bar chart. ${summary}`}>{values.map((value, index) => <div className="bar-col" key={`${labels?.[index] ?? "bar"}-${index}`}><div className="bar" style={{ height: `${Math.max(5, (value / max) * 100)}%` }} aria-hidden="true" /><span>{labels?.[index] ?? ""}</span></div>)}</div>;
}
