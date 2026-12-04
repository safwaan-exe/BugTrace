"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Bug, ArrowUpRight, Menu, X } from "lucide-react";
import { useState } from "react";
export function Shell({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  const [open, setOpen] = useState(false);
  return (
    <>
      <header>
        <div className="nav">
          <Link href="/" className="brand">
            <span className="brand-icon">
              <Bug size={21} />
            </span>
            BugTrace<span className="alpha">LOCAL FIRST</span>
          </Link>
          <button
            className="mobile-toggle"
            aria-label="Toggle navigation"
            onClick={() => setOpen(!open)}
          >
            {open ? <X /> : <Menu />}
          </button>
          <nav className={open ? "open" : ""}>
            {[
              ["/demo", "Product demo"],
              ["/workspace", "Workspace"],
              ["/benchmarks", "Benchmarks"],
              ["/docs", "Documentation"],
            ].map(([href, label]) => (
              <Link
                onClick={() => setOpen(false)}
                className={path.startsWith(href) ? "active" : ""}
                href={href}
                key={href}
              >
                {label}
              </Link>
            ))}
          </nav>
          <Link className="nav-cta" href="/workspace">
            Open workspace <ArrowUpRight size={15} />
          </Link>
        </div>
      </header>
      <main>{children}</main>
      <footer>
        <Link href="/" className="brand">
          <Bug size={18} /> BugTrace
        </Link>
        <span>Local inference. Inspectable evidence. Measured outcomes.</span>
        <Link href="/docs">MIT License · Limitations & setup</Link>
      </footer>
    </>
  );
}
