import { Link } from "react-router-dom";

import { cn } from "@/lib/cn";

export function LogoMark({ className }: { className?: string }) {
  return (
    <span
      className={cn(
        "grid size-9 place-items-center rounded-xl bg-brand-800 text-brand-100 shadow-sm",
        className,
      )}
      aria-hidden="true"
    >
      <svg viewBox="0 0 32 32" className="size-5" fill="none">
        <path d="M7 10h18M7 16h11" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" />
        <path d="M21 18l4 4-4 4-4-4z" fill="#c58c46" />
      </svg>
    </span>
  );
}

export function Logo({ compact = false }: { compact?: boolean }) {
  return (
    <Link
      to="/"
      className="inline-flex items-center gap-2.5 rounded-lg focus-visible:ring-offset-2"
      aria-label="ServiceBook home"
    >
      <LogoMark />
      {compact ? null : (
        <span className="text-lg font-semibold tracking-tight text-ink-950">
          Service<span className="text-brand-700">Book</span>
        </span>
      )}
    </Link>
  );
}
