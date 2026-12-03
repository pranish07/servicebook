import { Clock3 } from "lucide-react";
import { Link } from "react-router-dom";

import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { BookingStatusBadge } from "@/components/ui/status-badge";
import { formatDateTime } from "@/lib/format";
import type { Booking } from "@/types/api";

export function UpcomingBookings({ bookings }: { bookings: Booking[] }) {
  if (bookings.length === 0) return null;

  return (
    <Card>
      <CardHeader>
        <CardTitle>Next up</CardTitle>
        <Badge tone="brand">Next appointments</Badge>
      </CardHeader>
      <CardContent className="grid gap-3 md:grid-cols-3">
        {bookings.map((booking) => (
          <Link
            key={booking.id}
            to={`/bookings/${booking.id}`}
            className="rounded-xl border border-ink-200 p-4 transition hover:border-brand-400 hover:bg-brand-50/30 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500"
          >
            <div className="flex items-center justify-between gap-2">
              <BookingStatusBadge status={booking.status} />
              <span className="font-mono text-[11px] text-ink-500">{booking.reference}</span>
            </div>
            <p className="mt-2 truncate text-sm font-semibold text-ink-900">
              {booking.service_name}
            </p>
            <p className="mt-1 flex items-center gap-1.5 text-xs text-ink-500">
              <Clock3 className="size-3.5" aria-hidden="true" />
              {formatDateTime(booking.scheduled_start)}
            </p>
          </Link>
        ))}
      </CardContent>
    </Card>
  );
}
