import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { CalendarDays, CalendarPlus, Clock3, FilterX } from "lucide-react";
import { useCallback } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { BookingTable } from "@/components/booking-table";
import { DateRange } from "@/components/date-range";
import { StatusFilter } from "@/components/status-filter";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorState } from "@/components/ui/error-state";
import { PageHeader } from "@/components/ui/page-header";
import { Pagination } from "@/components/ui/pagination";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { BookingStatusBadge } from "@/components/ui/status-badge";
import { bookingsApi } from "@/lib/api";
import { firstParam, intParam, parseBookingStatuses, withFilters } from "@/lib/filters";
import { formatDateTime } from "@/lib/format";
import { queryKeys } from "@/lib/queryKeys";
import { STATUS_LABELS } from "@/lib/status";
import type { BookingListParams } from "@/types/api";

const PAGE_SIZE = 10;

const sortOptions = [
  { value: "scheduled_start:desc", label: "Soonest first" },
  { value: "scheduled_start:asc", label: "Oldest first" },
  { value: "created_at:desc", label: "Recently booked" },
  { value: "status:asc", label: "Status" },
];

export function MyBookingsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const statuses = parseBookingStatuses(searchParams);
  const dateFrom = firstParam(searchParams, "date_from");
  const dateTo = firstParam(searchParams, "date_to");
  const sortRaw = firstParam(searchParams, "sort") || "scheduled_start:desc";
  const [sortBy = "scheduled_start", sortOrder = "desc"] = sortRaw.split(":");
  const page = intParam(searchParams, "page");
  const hasFilters = statuses.length > 0 || Boolean(dateFrom || dateTo);

  const update = useCallback(
    (changes: Record<string, string | string[] | number | undefined>, resetPage = true) => {
      setSearchParams((previous) => withFilters(previous, changes, { resetPage }), {
        replace: true,
      });
    },
    [setSearchParams],
  );

  const params: BookingListParams = {
    page,
    page_size: PAGE_SIZE,
    status: statuses.length ? statuses : undefined,
    date_from: dateFrom || undefined,
    date_to: dateTo || undefined,
    sort_by: sortBy as BookingListParams["sort_by"],
    sort_order: sortOrder as BookingListParams["sort_order"],
  };

  const bookingsQuery = useQuery({
    queryKey: queryKeys.bookings.list(params),
    queryFn: () => bookingsApi.list(params),
    placeholderData: keepPreviousData,
  });

  const summaryQuery = useQuery({
    queryKey: queryKeys.bookings.summary(),
    queryFn: () => bookingsApi.summary(),
  });

  const counts = summaryQuery.data?.counts ?? {};

  const clearFilters = () => setSearchParams(new URLSearchParams(), { replace: true });

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Customer"
        title="My bookings"
        description="Everything you have booked, with live status and the next appointments coming up."
        actions={
          <Button asChild>
            <Link to="/services">
              <CalendarPlus aria-hidden="true" />
              New booking
            </Link>
          </Button>
        }
      />

      <section className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4" aria-label="Booking counts">
        {(["PENDING", "CONFIRMED", "COMPLETED", "CANCELLED"] as const).map((status) => (
          <button
            key={status}
            type="button"
            onClick={() => update({ status: statuses.includes(status) ? [] : [status] })}
            className={`surface p-4 text-left transition hover:border-brand-300 ${
              statuses.includes(status) ? "ring-2 ring-brand-500/60" : ""
            }`}
          >
            <p className="text-xs font-semibold uppercase tracking-wide text-ink-500">
              {STATUS_LABELS[status]}
            </p>
            <p className="mt-1.5 text-2xl font-semibold text-ink-950">{counts[status] ?? 0}</p>
            <p className="mt-1 text-xs text-ink-400">Tap to filter</p>
          </button>
        ))}
      </section>

      {summaryQuery.data && summaryQuery.data.upcoming.length > 0 && !hasFilters ? (
        <Card>
          <CardHeader>
            <CardTitle>Next up</CardTitle>
            <Badge tone="brand">Next appointments</Badge>
          </CardHeader>
          <CardContent className="grid gap-3 md:grid-cols-3">
            {summaryQuery.data.upcoming.map((booking) => (
              <Link
                key={booking.id}
                to={`/bookings/${booking.id}`}
                className="rounded-xl border border-ink-200 p-4 transition hover:border-brand-400 hover:bg-brand-50/30"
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
      ) : summaryQuery.isLoading ? (
        <Skeleton className="h-28 rounded-2xl" />
      ) : null}

      <Card>
        <CardHeader>
          <CardTitle>Filter bookings</CardTitle>
          {hasFilters ? (
            <Button variant="ghost" size="sm" onClick={clearFilters}>
              <FilterX aria-hidden="true" />
              Clear
            </Button>
          ) : null}
        </CardHeader>
        <CardContent className="space-y-4">
          <StatusFilter selected={statuses} onChange={(next) => update({ status: next })} />
          <div className="grid gap-3 md:grid-cols-[1fr_1fr_220px]">
            <DateRange
              from={dateFrom}
              to={dateTo}
              idPrefix="bookings"
              onChange={(value) =>
                update({
                  date_from: value.from !== undefined ? value.from : dateFrom,
                  date_to: value.to !== undefined ? value.to : dateTo,
                })
              }
            />
            <div>
              <label htmlFor="bookings-sort" className="field-label">
                Sort by
              </label>
              <Select
                id="bookings-sort"
                value={sortRaw}
                onChange={(event) => update({ sort: event.target.value, page: "" }, false)}
                options={sortOptions}
              />
            </div>
          </div>
        </CardContent>
      </Card>

      {bookingsQuery.isLoading ? (
        <Skeleton className="h-72 rounded-2xl" />
      ) : bookingsQuery.isError ? (
        <ErrorState error={bookingsQuery.error} onRetry={() => void bookingsQuery.refetch()} />
      ) : bookingsQuery.data && bookingsQuery.data.items.length > 0 ? (
        <>
          {statuses.length > 1 ? (
            <Alert tone="info">
              Showing bookings with any of:{" "}
              {statuses.map((status) => STATUS_LABELS[status]).join(", ")}.
            </Alert>
          ) : null}
          <BookingTable bookings={bookingsQuery.data.items} />
          <Pagination
            page={bookingsQuery.data.page}
            pages={bookingsQuery.data.pages}
            total={bookingsQuery.data.total}
            pageSize={bookingsQuery.data.page_size}
            onPageChange={(next) => update({ page: next }, false)}
          />
        </>
      ) : hasFilters ? (
        <EmptyState
          icon={FilterX}
          title="No bookings match these filters"
          description="Adjust the status or dates, or clear the filters to see everything."
          action={
            <Button variant="outline" onClick={clearFilters}>
              Clear filters
            </Button>
          }
        />
      ) : (
        <EmptyState
          icon={CalendarDays}
          title="No bookings yet"
          description="Browse the catalogue and request your first appointment. You can cancel from the booking page if plans change."
          action={
            <Button asChild>
              <Link to="/services">
                <CalendarPlus aria-hidden="true" />
                Browse services
              </Link>
            </Button>
          }
        />
      )}
    </div>
  );
}
