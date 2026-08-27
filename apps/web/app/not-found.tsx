import Link from "next/link";

export default function NotFound() {
  return <div className="page"><section className="card empty"><h2>Page not found</h2><p>The requested RAGBench view does not exist.</p><Link className="button" href="/">Return to overview</Link></section></div>;
}
