import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft,
  CalendarClock,
  CheckCheck,
  CircleSlash,
  Mail,
  MapPin,
  NotebookPen,
  Phone,
  PlayCircle,
  RotateCcw,
  UserRound,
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
import { Spinner } from "@/components/ui/spinner";
import { adminApi, ApiError, errorMessage } from "@/lib/api";
import { formatDate, formatDateTime, formatDuration, formatMoney, formatTime } from "@/lib/format";
import { queryKeys } from "@/lib/queryKeys";
import { STATUS_DESCRIPTIONS, isBookingStatus } from "@/lib/status";
import type { BookingStatus } from "@/types/api";

export function AdminBookingDetailPage() {
  const { bookingId = "" } = useParams();
  const queryClient = useQueryClient();
  const [cancelOpen, setCancelOpen] = useState(false);
  const [reopenOpen, setReopenOpen] = useState(false);

  const bookingQuery = useQuery({
    queryKey: queryKeys.admin.booking(bookingId),
    queryFn: () => adminApi.bookings.get(bookingId),
    enabled: Boolean(bookingId),
  });

  const refresh = () => {
    void queryClient.invalidateQueries({ queryKey: queryKeys.admin.all });
    void queryClient.invalidateQueries({ queryKey: queryKeys.admin.booking(bookingId) });
    void queryClient.invalidateQueries({ queryKey: queryKeys.bookings.all });
    void queryClient.invalidateQueries({ queryKey: queryKeys.notifications.all });
  };

  const handleError = (error: unknown) => {
    toast.error(errorMessage(error));
    if (error instanceof ApiError && error.code === "VERSION_CONFLICT") {
      void bookingQuery.refetch();
    }
  };

  const statusMutation = useMutation({
    mutationFn: (payload: { status: BookingStatus; reason?: string }) =>
      adminApi.bookings.changeStatus(bookingId, {
        status: payload.status,
        reason: payload.reason ?? null,
        expected_version: bookingQuery.data?.version ?? null,
      }),
    onSuccess: (updated) => {
      toast.success(`Booking moved to ${updated.status.replaceAll("_", " ").toLowerCase()}`);
      setCancelOpen(false);
      refresh();
    },
    onError: handleError,
  });

  const reopenMutation = useMutation({
    mutationFn: (reason: string) => adminApi.bookings.reopen(bookingId, reason),
    onSuccess: () => {
      toast.success("Booking reopened as PENDING");
      setReopenOpen(false);
      refresh();
    },
    onError: handleError,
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
  const durationMinutes = Math.round(
    (new Date(booking.scheduled_end).getTime() - new Date(booking.scheduled_start).getTime()) /
      60_000,
  );
  const startInPast = new Date(booking.scheduled_start).getTime() <= Date.now();
  const pending = statusMutation.isPending || reopenMutation.isPending;

  const move = (next: BookingStatus) => statusMutation.mutate({ status: next });

  return (
    <div className="space-y-6">
      <Link
        to="/admin/bookings"
        className="inline-flex items-center gap-1.5 rounded text-sm font-medium text-ink-600 hover:text-ink-900"
      >
        <ArrowLeft className="size-4" aria-hidden="true" />
        Back to booking queue
      </Link>

      <section className="surface overflow-hidden">
        <div className="flex flex-col gap-4 border-b border-ink-100 bg-gradient-to-br from-white to-brand-50/40 p-6 sm:flex-row sm:items-start sm:justify-between">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <BookingStatusBadge status={booking.status} />
              <span className="font-mono text-xs font-semibold text-ink-500">
                {booking.reference}
              </span>
              <Badge tone="neutral">v{booking.version}</Badge>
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
            <p className="text-xs uppercase tracking-wide text-ink-500">Order value</p>
            <p className="mt-1 text-2xl font-semibold text-ink-950">{formatMoney(booking.price)}</p>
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
              <CardTitle>Customer & contact</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="mb-5 flex items-center gap-3 rounded-xl bg-ink-50 p-4">
                <span className="grid size-10 place-items-center rounded-xl bg-white text-brand-700 shadow-sm">
                  <UserRound className="size-5" aria-hidden="true" />
                </span>
                <div className="min-w-0">
                  <p className="truncate text-sm font-semibold text-ink-900">
                    {booking.customer?.full_name ?? booking.contact_name}
                  </p>
                  <p className="flex items-center gap-1.5 truncate text-xs text-ink-500">
                    <Mail className="size-3.5" aria-hidden="true" />
                    {booking.customer?.email ?? "No account email"}
                  </p>
                </div>
              </div>
              <dl className="grid gap-5 sm:grid-cols-2">
                <div>
                  <dt className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-ink-500">
                    <Phone className="size-3.5" aria-hidden="true" /> Appointment contact
                  </dt>
                  <dd className="mt-1 text-sm font-medium text-ink-900">{booking.contact_name}</dd>
                  <dd className="text-sm text-ink-600">{booking.contact_phone}</dd>
                </div>
                <div>
                  <dt className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-ink-500">
                    <CalendarClock className="size-3.5" aria-hidden="true" /> Schedule
                  </dt>
                  <dd className="mt-1 text-sm text-ink-900">
                    {formatDate(booking.scheduled_start)}
                  </dd>
                  <dd className="text-sm text-ink-600">
                    {formatTime(booking.scheduled_start)} – {formatTime(booking.scheduled_end)}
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
                <Alert tone="error" className="mt-5" title="Cancellation record">
                  Cancelled {formatDateTime(booking.cancelled_at)}.
                  {booking.cancellation_reason
                    ? ` Reason: ${booking.cancellation_reason}`
                    : " No reason recorded."}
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
                <p className="text-sm text-ink-500">No history recorded.</p>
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
              <CardTitle>Lifecycle actions</CardTitle>
              {pending ? <Spinner className="text-brand-700" /> : null}
            </CardHeader>
            <CardContent className="space-y-3">
              {status === "PENDING" ? (
                <Button className="w-full" disabled={pending} onClick={() => move("CONFIRMED")}>
                  <CheckCheck aria-hidden="true" />
                  Confirm booking
                </Button>
              ) : null}
              {status === "CONFIRMED" ? (
                <Button className="w-full" disabled={pending} onClick={() => move("IN_PROGRESS")}>
                  <PlayCircle aria-hidden="true" />
                  Start service
                </Button>
              ) : null}
              {status === "IN_PROGRESS" ? (
                <Button className="w-full" disabled={pending} onClick={() => move("COMPLETED")}>
                  <CheckCheck aria-hidden="true" />
                  Mark completed
                </Button>
              ) : null}

              {(status === "PENDING" || status === "CONFIRMED" || status === "IN_PROGRESS") && (
                <Button
                  variant="danger"
                  className="w-full"
                  disabled={pending}
                  onClick={() => setCancelOpen(true)}
                >
                  <CircleSlash aria-hidden="true" />
                  Cancel booking
                </Button>
              )}

              {status === "CANCELLED" ? (
                <>
                  <Button
                    className="w-full"
                    disabled={pending || startInPast}
                    onClick={() => setReopenOpen(true)}
                  >
                    <RotateCcw aria-hidden="true" />
                    Reopen booking
                  </Button>
                  {startInPast ? (
                    <p className="text-xs text-ink-500">
                      This booking can no longer be reopened because its start time has passed.
                    </p>
                  ) : (
                    <p className="text-xs leading-relaxed text-ink-500">
                      Reopening restores the booking to PENDING after checking that capacity is
                      still available.
                    </p>
                  )}
                </>
              ) : null}

              {status === "COMPLETED" ? (
                <Alert tone="success" title="Order complete">
                  Completed bookings are final and cannot change status.
                </Alert>
              ) : null}

              <p className="border-t border-ink-100 pt-3 text-[11px] leading-relaxed text-ink-500">
                Status changes are validated against the backend state machine. The current version
                ({booking.version}) is sent with each action to prevent lost updates.
              </p>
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
                  <dt className="text-ink-500">Service</dt>
                  <dd className="text-right text-ink-900">{booking.service_name}</dd>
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
        </aside>
      </div>

      <ReasonDialog
        open={cancelOpen}
        onOpenChange={setCancelOpen}
        title={`Cancel ${booking.reference}?`}
        description="The customer is notified. An administrator cancellation requires a reason of at least 10 characters."
        confirmLabel="Cancel booking"
        tone="danger"
        required
        minLength={10}
        pending={statusMutation.isPending}
        onConfirm={(reason) => statusMutation.mutate({ status: "CANCELLED", reason })}
      />

      <ReasonDialog
        open={reopenOpen}
        onOpenChange={setReopenOpen}
        title={`Reopen ${booking.reference}?`}
        description="The booking returns to PENDING and capacity is re-checked under the same lock as a new booking."
        confirmLabel="Reopen booking"
        required
        minLength={10}
        pending={reopenMutation.isPending}
        onConfirm={(reason) => reopenMutation.mutate(reason)}
      />
    </div>
  );
}
