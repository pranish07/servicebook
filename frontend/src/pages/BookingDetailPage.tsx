import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft,
  CalendarClock,
  CircleSlash,
  Mail,
  MapPin,
  NotebookPen,
  Phone,
  User as UserIcon,
} from "lucide-react";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { toast } from "sonner";

import { ReasonDialog } from "@/components/reason-dialog";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorState } from "@/components/ui/error-state";
import { PageSkeleton } from "@/components/ui/skeleton";
import { BookingStatusBadge } from "@/components/ui/status-badge";
import { bookingsApi, errorMessage } from "@/lib/api";
import {
  formatDate,
  formatDateTime,
  formatDuration,
  formatMoney,
  formatRelative,
  formatTime,
} from "@/lib/format";
import { queryKeys } from "@/lib/queryKeys";
import { STATUS_DESCRIPTIONS, isBookingStatus } from "@/lib/status";

export function BookingDetailPage() {
  const { bookingId = "" } = useParams();
  const queryClient = useQueryClient();
  const [cancelOpen, setCancelOpen] = useState(false);

  const bookingQuery = useQuery({
    queryKey: queryKeys.bookings.detail(bookingId),
    queryFn: () => bookingsApi.get(bookingId),
    enabled: Boolean(bookingId),
  });

  const cancelMutation = useMutation({
    mutationFn: (reason: string) => bookingsApi.cancel(bookingId, reason || undefined),
    onSuccess: () => {
      toast.success("Booking cancelled");
      setCancelOpen(false);
      void queryClient.invalidateQueries({ queryKey: queryKeys.bookings.all });
      void queryClient.invalidateQueries({ queryKey: queryKeys.bookings.detail(bookingId) });
      void queryClient.invalidateQueries({ queryKey: queryKeys.notifications.all });
    },
    onError: (error) => toast.error(errorMessage(error)),
  });

  if (bookingQuery.isLoading) return <PageSkeleton />;
  if (bookingQuery.isError) {
    return (
      <ErrorState
        error={bookingQuery.error}
        onRetry={() => void bookingQuery.refetch()}
        title="Could not load this booking"
      />
    );
  }
  if (!bookingQuery.data) return <EmptyState title="Booking not found" />;

  const booking = bookingQuery.data;
  const history = booking.history ?? [];
  const status = isBookingStatus(booking.status) ? booking.status : null;
  const cancellable = status === "PENDING" || status === "CONFIRMED";
  const durationMinutes = Math.round(
    (new Date(booking.scheduled_end).getTime() - new Date(booking.scheduled_start).getTime()) /
      60_000,
  );

  return (
    <div className="space-y-6">
      <Link
        to="/bookings"
        className="inline-flex items-center gap-1.5 rounded text-sm font-medium text-ink-600 hover:text-ink-900"
      >
        <ArrowLeft className="size-4" aria-hidden="true" />
        Back to my bookings
      </Link>

      <section className="surface overflow-hidden">
        <div className="flex flex-col gap-4 border-b border-ink-100 bg-gradient-to-br from-white to-brand-50/40 p-6 sm:flex-row sm:items-start sm:justify-between">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <BookingStatusBadge status={booking.status} />
              <span className="font-mono text-xs font-semibold text-ink-500">
                {booking.reference}
              </span>
            </div>
            <h1 className="mt-3 text-2xl font-semibold tracking-tight text-ink-950">
              {booking.service_name}
            </h1>
            <p className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-ink-600">
              <span className="inline-flex items-center gap-1.5">
                <CalendarClock className="size-4" aria-hidden="true" />
                {formatDateTime(booking.scheduled_start)}
              </span>
              <span className="text-ink-300" aria-hidden="true">
                |
              </span>
              <span>{formatDuration(durationMinutes)}</span>
            </p>
          </div>
          <div className="text-left sm:text-right">
            <p className="text-xs uppercase tracking-wide text-ink-500">Total</p>
            <p className="mt-1 text-2xl font-semibold text-ink-950">{formatMoney(booking.price)}</p>
            <p className="mt-1 text-xs text-ink-500">Booked {formatRelative(booking.created_at)}</p>
          </div>
        </div>
        {status ? (
          <p className="px-6 py-3 text-sm text-ink-600">{STATUS_DESCRIPTIONS[status]}</p>
        ) : null}
      </section>

      <div className="grid gap-6 lg:grid-cols-[minmax(0,1.55fr)_minmax(300px,1fr)]">
        <div className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle>Appointment</CardTitle>
            </CardHeader>
            <CardContent>
              <dl className="grid gap-5 sm:grid-cols-2">
                <div>
                  <dt className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-ink-500">
                    <CalendarClock className="size-3.5" aria-hidden="true" /> Date
                  </dt>
                  <dd className="mt-1 text-sm font-medium text-ink-900">
                    {formatDate(booking.scheduled_start)}
                  </dd>
                  <dd className="text-sm text-ink-600">
                    {formatTime(booking.scheduled_start)} – {formatTime(booking.scheduled_end)}{" "}
                    (Asia/Kathmandu)
                  </dd>
                </div>
                <div>
                  <dt className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-ink-500">
                    <UserIcon className="size-3.5" aria-hidden="true" /> Contact
                  </dt>
                  <dd className="mt-1 text-sm font-medium text-ink-900">{booking.contact_name}</dd>
                  <dd className="flex items-center gap-1.5 text-sm text-ink-600">
                    <Phone className="size-3.5" aria-hidden="true" />
                    {booking.contact_phone}
                  </dd>
                </div>
                <div>
                  <dt className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-ink-500">
                    <MapPin className="size-3.5" aria-hidden="true" /> Address
                  </dt>
                  <dd className="mt-1 text-sm text-ink-800">
                    {booking.service_address || "No address provided"}
                  </dd>
                </div>
                <div>
                  <dt className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-ink-500">
                    <NotebookPen className="size-3.5" aria-hidden="true" /> Notes
                  </dt>
                  <dd className="mt-1 whitespace-pre-line text-sm text-ink-800">
                    {booking.notes || "No notes"}
                  </dd>
                </div>
              </dl>
              {booking.cancelled_at ? (
                <Alert tone="error" className="mt-5" title="Cancellation details">
                  Cancelled {formatDateTime(booking.cancelled_at)}.
                  {booking.cancellation_reason
                    ? ` Reason: ${booking.cancellation_reason}`
                    : " No reason was recorded."}
                </Alert>
              ) : null}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Status history</CardTitle>
              <Badge tone="neutral">{history.length} events</Badge>
            </CardHeader>
            <CardContent>
              {history.length === 0 ? (
                <p className="text-sm text-ink-500">No history has been recorded yet.</p>
              ) : (
                <ol className="relative space-y-4 border-l border-ink-200 pl-5">
                  {history.map((event) => (
                    <li key={event.id} className="relative">
                      <span
                        className="absolute -left-[1.4rem] top-1.5 size-2 rounded-full border-2 border-white bg-brand-600 ring-2 ring-brand-100"
                        aria-hidden="true"
                      />
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge tone="neutral">
                          {event.action.replaceAll("_", " ").toLowerCase()}
                        </Badge>
                        <span className="text-xs text-ink-500">
                          {formatDateTime(event.created_at)}
                        </span>
                      </div>
                      <p className="mt-1 text-sm text-ink-800">
                        {event.from_status ? `${event.from_status} → ` : ""}
                        <span className="font-semibold">{event.to_status}</span>
                      </p>
                      {event.reason ? (
                        <p className="mt-0.5 text-xs text-ink-500">“{event.reason}”</p>
                      ) : null}
                    </li>
                  ))}
                </ol>
              )}
            </CardContent>
          </Card>
        </div>

        <aside className="space-y-4 lg:sticky lg:top-24 lg:self-start">
          <Card>
            <CardHeader>
              <CardTitle>Actions</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {cancellable ? (
                <>
                  <Button variant="danger" className="w-full" onClick={() => setCancelOpen(true)}>
                    <CircleSlash aria-hidden="true" />
                    Cancel booking
                  </Button>
                  <p className="text-xs leading-relaxed text-ink-500">
                    {status === "PENDING"
                      ? "Pending bookings can be cancelled any time before the start."
                      : "Confirmed bookings can be cancelled until the cancellation window closes (24 hours by default)."}
                  </p>
                </>
              ) : status === "CANCELLED" ? (
                <Alert tone="info" title="This booking is cancelled">
                  Contact support if you need it reopened. Only an administrator can reopen a
                  cancelled booking.
                </Alert>
              ) : (
                <p className="text-sm text-ink-500">
                  No actions are available for a {booking.status.toLowerCase()} booking.
                </p>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Order</CardTitle>
            </CardHeader>
            <CardContent>
              <dl className="space-y-2.5 text-sm">
                <div className="flex justify-between gap-3">
                  <dt className="text-ink-500">Reference</dt>
                  <dd className="font-mono text-xs font-semibold text-ink-900">
                    {booking.reference}
                  </dd>
                </div>
                <div className="flex justify-between gap-3">
                  <dt className="text-ink-500">Status</dt>
                  <dd>{booking.status}</dd>
                </div>
                <div className="flex justify-between gap-3">
                  <dt className="text-ink-500">Version</dt>
                  <dd>{booking.version}</dd>
                </div>
                <div className="flex justify-between gap-3">
                  <dt className="text-ink-500">Created</dt>
                  <dd className="text-right">{formatDateTime(booking.created_at)}</dd>
                </div>
                <div className="flex justify-between gap-3">
                  <dt className="text-ink-500">Updated</dt>
                  <dd className="text-right">{formatDateTime(booking.updated_at)}</dd>
                </div>
              </dl>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Need help?</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-sm text-ink-600">
              <p className="flex items-center gap-2">
                <Mail className="size-4 text-ink-400" aria-hidden="true" />
                support@servicebook.app
              </p>
              <p className="text-xs text-ink-500">
                Include your reference <span className="font-mono">{booking.reference}</span> so we
                can find the order quickly.
              </p>
            </CardContent>
          </Card>
        </aside>
      </div>

      <ReasonDialog
        open={cancelOpen}
        onOpenChange={setCancelOpen}
        title={`Cancel ${booking.reference}?`}
        description="Cancelling frees the slot for other customers. This is recorded in the booking history."
        confirmLabel="Cancel booking"
        tone="danger"
        pending={cancelMutation.isPending}
        onConfirm={(reason) => cancelMutation.mutate(reason)}
      />
    </div>
  );
}
