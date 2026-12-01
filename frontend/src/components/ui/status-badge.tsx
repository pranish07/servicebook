import { Badge } from "./badge";
import { STATUS_LABELS, STATUS_TONE, isBookingStatus } from "@/lib/status";

export function BookingStatusBadge({ status }: { status: string }) {
  if (!isBookingStatus(status)) {
    return <Badge tone="neutral">{status}</Badge>;
  }
  return (
    <Badge tone={STATUS_TONE[status]}>
      <span
        className="size-1.5 rounded-full bg-current"
        aria-hidden="true"
        data-testid="status-dot"
      />
      {STATUS_LABELS[status]}
    </Badge>
  );
}
