import { Link } from "react-router-dom";

import { cn } from "@/lib/cn";
import { STATUS_LABELS } from "@/lib/status";
import type { BookingStatus } from "@/types/api";

export const COUNTED_STATUSES: readonly BookingStatus[] = [
  "PENDING",
  "CONFIRMED",
  "IN_PROGRESS",
  "COMPLETED",
  "CANCELLED",
];

interface BookingCountCardsProps {
  counts: Partial<Record<BookingStatus, number>>;
  selected?: readonly BookingStatus[];
  onSelect?: (status: BookingStatus) => void;
  hrefFor?: (status: BookingStatus) => string;
}

export function BookingCountCards({
  counts,
  selected = [],
  onSelect,
  hrefFor,
}: BookingCountCardsProps) {
  return (
    <section
      className="grid grid-cols-1 gap-3 sm:grid-cols-2 md:grid-cols-3 xl:grid-cols-5"
      aria-label="Booking counts"
    >
      {COUNTED_STATUSES.map((status) => {
        const count = counts[status] ?? 0;
        const active = selected.includes(status);
        const className = cn(
          "surface p-4 text-left transition hover:border-brand-300 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500",
          active ? "ring-2 ring-brand-500/60" : "",
        );
        const body = (
          <>
            <p className="text-xs font-semibold uppercase tracking-wide text-ink-500">
              {STATUS_LABELS[status]}
            </p>
            <p className="mt-1.5 text-2xl font-semibold text-ink-950">{count}</p>
            <p className="mt-1 text-xs text-ink-400">
              {hrefFor ? "View bookings" : "Tap to filter"}
            </p>
          </>
        );

        if (hrefFor) {
          return (
            <Link
              key={status}
              to={hrefFor(status)}
              className={className}
              aria-label={`${STATUS_LABELS[status]}: ${count}. View bookings.`}
            >
              {body}
            </Link>
          );
        }

        return (
          <button
            key={status}
            type="button"
            onClick={() => onSelect?.(status)}
            className={className}
            aria-pressed={active}
          >
            {body}
          </button>
        );
      })}
    </section>
  );
}
