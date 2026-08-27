export function StatusBadge({ status }: { status: string }) {
  return <span className={`badge ${status}`} aria-label={`Status: ${status}`}>{status}</span>;
}
