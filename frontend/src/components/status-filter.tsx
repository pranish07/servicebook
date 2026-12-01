import { BOOKING_STATUSES, STATUS_LABELS } from "@/lib/status";
import type { BookingStatus } from "@/types/api";
import { cn } from "@/lib/cn";

interface StatusFilterProps {
  selected: BookingStatus[];
  onChange: (statuses: BookingStatus[]) => void;
  className?: string;
}

export function StatusFilter({ selected, onChange, className }: StatusFilterProps) {
  const toggle = (status: BookingStatus) => {
    onChange(
      selected.includes(status)
        ? selected.filter((item) => item !== status)
        : [...selected, status],
    );
  };

  return (
    <div
      className={cn("flex flex-wrap gap-2", className)}
      role="group"
      aria-label="Filter by status"
    >
      {BOOKING_STATUSES.map((status) => {
        const active = selected.includes(status);
        return (
          <button
            key={status}
            type="button"
            aria-pressed={active}
            onClick={() => toggle(status)}
            className={cn(
              "rounded-full border px-3 py-1.5 text-xs font-semibold transition",
              active
                ? "border-brand-700 bg-brand-700 text-white"
                : "border-ink-300 bg-white text-ink-600 hover:border-ink-400 hover:text-ink-900",
            )}
          >
            {STATUS_LABELS[status]}
          </button>
        );
      })}
    </div>
  );
}
