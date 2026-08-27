"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Beaker, Database, FlaskConical, Gauge, GitCompareArrows, SearchCode } from "lucide-react";

const nav = [
  { href: "/", label: "Overview", Icon: Gauge },
  { href: "/datasets", label: "Datasets", Icon: Database },
  { href: "/experiments", label: "Experiments", Icon: FlaskConical },
  { href: "/compare", label: "Compare", Icon: GitCompareArrows },
];

export function Sidebar() {
  const path = usePathname();
  const isActive = (href: string) => (href === "/" ? path === "/" : path.startsWith(href));

  return <>
    <aside className="sidebar" aria-label="Primary navigation">
      <div className="brand">
        <div className="brand-mark"><Beaker size={19} aria-hidden="true" /></div>
        <div><strong>RAGBench</strong><span>Evaluation Lab</span></div>
      </div>
      <nav>{nav.map(({ href, label, Icon }) => <Link
        key={href}
        className={isActive(href) ? "nav active" : "nav"}
        href={href}
        aria-current={isActive(href) ? "page" : undefined}
        title={label}
      ><Icon size={17} aria-hidden="true" /><span>{label}</span></Link>)}</nav>
      <div className="sidebar-note"><SearchCode size={16} aria-hidden="true" /><div><b>Inspect every run</b><span>retrieval → rerank → context → answer</span></div></div>
    </aside>
    <nav className="mobile-nav" aria-label="Mobile navigation">
      {nav.map(({ href, label, Icon }) => <Link
        key={href}
        href={href}
        className={isActive(href) ? "mobile-nav-item active" : "mobile-nav-item"}
        aria-current={isActive(href) ? "page" : undefined}
      ><Icon size={18} aria-hidden="true" /><span>{label}</span></Link>)}
    </nav>
  </>;
}
