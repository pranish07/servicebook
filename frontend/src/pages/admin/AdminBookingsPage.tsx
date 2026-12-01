import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { ClipboardList, FilterX, Search } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { BookingTable } from "@/components/booking-table";
import { DateRange } from "@/components/date-range";
import { StatusFilter } from "@/components/status-filter";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorState } from "@/components/ui/error-state";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { PageHeader } from "@/components/ui/page-header";
import { Pagination } from "@/components/ui/pagination";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { adminApi } from "@/lib/api";
import { firstParam, intParam, parseBookingStatuses, withFilters } from "@/lib/filters";
import { queryKeys } from "@/lib/queryKeys";
import { useDebouncedValue } from "@/lib/useDebouncedValue";
import type { AdminBookingListParams } from "@/types/api";

const PAGE_SIZE = 15;

const sortOptions = [
  { value: "scheduled_start:desc", label: "Newest appointments" },
  { value: "scheduled_start:asc", label: "Oldest appointments" },
  { value: "created_at:desc", label: "Recently created" },
  { value: "status:asc", label: "Status" },
];

export function AdminBookingsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const q = firstParam(searchParams, "q");
  const statuses = parseBookingStatuses(searchParams);
  const dateFrom = firstParam(searchParams, "date_from");
  const dateTo = firstParam(searchParams, "date_to");
  const sortRaw = firstParam(searchParams, "sort") || "scheduled_start:desc";
  const [sortBy = "scheduled_start", sortOrder = "desc"] = sortRaw.split(":");
  const page = intParam(searchParams, "page");
  const [search, setSearch] = useState(q);
  const debouncedSearch = useDebouncedValue(search, 350);
  const hasFilters = Boolean(q || dateFrom || dateTo) || statuses.length > 0;

  const update = useCallback(
    (changes: Record<string, string | string[] | number | undefined>, resetPage = true) => {
      setSearchParams((previous) => withFilters(previous, changes, { resetPage }), {
        replace: true,
      });
    },
    [setSearchParams],
  );

  useEffect(() => {
    setSearch(q);
  }, [q]);

  useEffect(() => {
    if (debouncedSearch.trim() !== q) update({ q: debouncedSearch.trim() });
  }, [debouncedSearch, q, update]);

  const params: AdminBookingListParams = {
    page,
    page_size: PAGE_SIZE,
    q: q || undefined,
    status: statuses.length ? statuses : undefined,
    date_from: dateFrom || undefined,
    date_to: dateTo || undefined,
    sort_by: sortBy as AdminBookingListParams["sort_by"],
    sort_order: sortOrder as AdminBookingListParams["sort_order"],
  };

  const bookingsQuery = useQuery({
    queryKey: queryKeys.admin.bookings(params),
    queryFn: () => adminApi.bookings.list(params),
    placeholderData: keepPreviousData,
  });

  const clearFilters = () => {
    setSearch("");
    setSearchParams(new URLSearchParams(), { replace: true });
  };

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Administration"
        title="Booking queue"
        description="Every customer order, filterable by status, schedule and reference. Open an order to move it through its lifecycle."
        actions={
          <Button variant="outline" asChild>
            <Link to="/admin">
              <ClipboardList aria-hidden="true" />
              Dashboard
            </Link>
          </Button>
        }
      />

      <Card>
        <CardHeader>
          <CardTitle>Filters</CardTitle>
          {hasFilters ? (
            <Button variant="ghost" size="sm" onClick={clearFilters}>
              <FilterX aria-hidden="true" />
              Clear all
            </Button>
          ) : null}
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid gap-3 md:grid-cols-[minmax(0,1fr)_220px]">
            <Field label="Search" htmlFor="admin-booking-search">
              <div className="relative">
                <Search
                  className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-ink-400"
                  aria-hidden="true"
                />
                <Input
                  id="admin-booking-search"
                  value={search}
                  onChange={(event) => setSearch(event.target.value)}
                  placeholder="Reference, customer name or email"
                  className="pl-9"
                />
              </div>
            </Field>
            <div>
              <label htmlFor="admin-booking-sort" className="field-label">
                Sort by
              </label>
              <Select
                id="admin-booking-sort"
                value={sortRaw}
                onChange={(event) => update({ sort: event.target.value }, false)}
                options={sortOptions}
              />
            </div>
          </div>

          <StatusFilter selected={statuses} onChange={(next) => update({ status: next })} />

          <DateRange
            from={dateFrom}
            to={dateTo}
            idPrefix="admin-bookings"
            onChange={(value) =>
              update({
                date_from: value.from !== undefined ? value.from : dateFrom,
                date_to: value.to !== undefined ? value.to : dateTo,
              })
            }
          />
        </CardContent>
      </Card>

      <p className="text-sm text-ink-500" aria-live="polite">
        {bookingsQuery.data ? (
          <>
            <span className="font-semibold text-ink-900">{bookingsQuery.data.total}</span> order
            {bookingsQuery.data.total === 1 ? "" : "s"} match
          </>
        ) : (
          "Loading orders…"
        )}
      </p>

      {bookingsQuery.isLoading ? (
        <Skeleton className="h-80 rounded-2xl" />
      ) : bookingsQuery.isError ? (
        <ErrorState error={bookingsQuery.error} onRetry={() => void bookingsQuery.refetch()} />
      ) : bookingsQuery.data && bookingsQuery.data.items.length > 0 ? (
        <>
          <BookingTable bookings={bookingsQuery.data.items} admin />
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
          title="No orders match these filters"
          description="Try a different status, widen the date range or clear the search."
          action={
            <Button variant="outline" onClick={clearFilters}>
              Reset filters
            </Button>
          }
        />
      ) : (
        <EmptyState
          icon={ClipboardList}
          title="The queue is empty"
          description="New customer bookings will appear here as soon as they are created."
        />
      )}
    </div>
  );
}
