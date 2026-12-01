import { useQuery } from "@tanstack/react-query";
import {
  ArrowRight,
  Banknote,
  CalendarCheck,
  CalendarDays,
  ClipboardList,
  Clock3,
  TrendingUp,
  Wrench,
} from "lucide-react";
import { Link } from "react-router-dom";

import { ErrorState } from "@/components/ui/error-state";
import { PageHeader } from "@/components/ui/page-header";
import { Skeleton } from "@/components/ui/skeleton";
import { StatCard } from "@/components/ui/stat-card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { adminApi } from "@/lib/api";
import { formatMoney, formatShortIsoDate } from "@/lib/format";
import { queryKeys } from "@/lib/queryKeys";
import { STATUS_LABELS } from "@/lib/status";
import type { BookingStatus } from "@/types/api";

const ACTIVE_STATUSES: BookingStatus[] = ["PENDING", "CONFIRMED", "IN_PROGRESS"];

export function AdminDashboardPage() {
  const statsQuery = useQuery({
    queryKey: queryKeys.admin.stats(),
    queryFn: () => adminApi.stats(),
  });

  if (statsQuery.isLoading) {
    return (
      <div className="space-y-6" aria-busy="true">
        <Skeleton className="h-14 w-72" />
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {Array.from({ length: 4 }, (_, index) => (
            <Skeleton key={index} className="h-28 rounded-2xl" />
          ))}
        </div>
        <Skeleton className="h-72 rounded-2xl" />
      </div>
    );
  }

  if (statsQuery.isError || !statsQuery.data) {
    return (
      <ErrorState
        error={statsQuery.error}
        onRetry={() => void statsQuery.refetch()}
        title="Could not load dashboard statistics"
      />
    );
  }

  const stats = statsQuery.data;
  const activeCount = ACTIVE_STATUSES.reduce(
    (total, status) => total + (stats.counts_by_status[status] ?? 0),
    0,
  );
  const maxDaily = Math.max(1, ...stats.bookings_per_day.map((entry) => entry.count));
  const maxTop = Math.max(1, ...stats.top_services.map((service) => service.bookings));

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Administration"
        title="Operations dashboard"
        description={`Live snapshot in ${stats.timezone}. Updates arrive over the realtime channel.`}
        actions={
          <>
            <Button variant="outline" asChild>
              <Link to="/admin/bookings">
                <ClipboardList aria-hidden="true" />
                All bookings
              </Link>
            </Button>
            <Button asChild>
              <Link to="/admin/services">
                <Wrench aria-hidden="true" />
                Manage services
              </Link>
            </Button>
          </>
        }
      />

      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4" aria-label="Key metrics">
        <StatCard
          label="Open orders"
          value={activeCount}
          hint="Pending, confirmed or in progress"
          icon={ClipboardList}
        />
        <StatCard
          label="Today"
          value={stats.today}
          hint="Scheduled for today"
          icon={CalendarCheck}
          tone="sky"
        />
        <StatCard
          label="Next 7 days"
          value={stats.next_7_days}
          hint="Upcoming appointments"
          icon={CalendarDays}
          tone="violet"
        />
        <StatCard
          label="Revenue · 30 days"
          value={formatMoney(stats.completed_revenue_30d)}
          hint="Completed bookings only"
          icon={Banknote}
          tone="amber"
        />
      </section>

      <div className="grid gap-6 lg:grid-cols-[minmax(0,1.6fr)_minmax(280px,1fr)]">
        <Card>
          <CardHeader>
            <div>
              <CardTitle>Bookings per day</CardTitle>
              <p className="mt-1 text-sm text-ink-500">Last 14 days, all statuses</p>
            </div>
            <Badge tone="brand">
              <TrendingUp className="size-3" aria-hidden="true" />
              14 days
            </Badge>
          </CardHeader>
          <CardContent>
            <ul
              className="flex h-48 items-end gap-1.5"
              aria-label="Bar chart of bookings per day over the last 14 days"
            >
              {stats.bookings_per_day.map((entry) => (
                <li key={entry.date} className="flex min-w-0 flex-1 flex-col items-center gap-1">
                  <span className="text-[10px] font-medium text-ink-500">
                    {entry.count > 0 ? entry.count : ""}
                  </span>
                  <div
                    className="w-full max-w-8 rounded-t-md bg-gradient-to-t from-brand-700 to-brand-500 transition hover:from-brand-800"
                    style={{ height: `${Math.max(4, (entry.count / maxDaily) * 140)}px` }}
                    title={`${formatShortIsoDate(entry.date)}: ${entry.count} booking(s)`}
                  />
                  <span className="truncate text-[9px] text-ink-400">
                    {formatShortIsoDate(entry.date)}
                  </span>
                </li>
              ))}
            </ul>

            <details className="mt-4 rounded-xl bg-ink-50 p-3">
              <summary className="cursor-pointer text-xs font-semibold text-ink-600">
                View as a table
              </summary>
              <table className="mt-2 w-full text-left text-xs">
                <caption className="sr-only">Bookings per day</caption>
                <thead>
                  <tr className="text-ink-500">
                    <th scope="col" className="py-1 font-semibold">
                      Date
                    </th>
                    <th scope="col" className="py-1 text-right font-semibold">
                      Bookings
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {stats.bookings_per_day.map((entry) => (
                    <tr key={entry.date} className="border-t border-ink-200/60">
                      <td className="py-1 text-ink-600">{entry.date}</td>
                      <td className="py-1 text-right text-ink-800">{entry.count}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </details>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Orders by status</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {(Object.keys(STATUS_LABELS) as BookingStatus[]).map((status) => {
              const count = stats.counts_by_status[status] ?? 0;
              const total = Object.values(stats.counts_by_status).reduce(
                (sum, value) => sum + value,
                0,
              );
              const share = total === 0 ? 0 : Math.round((count / total) * 100);
              return (
                <div key={status}>
                  <div className="flex items-center justify-between text-sm">
                    <span className="text-ink-600">{STATUS_LABELS[status]}</span>
                    <span className="font-semibold text-ink-900">{count}</span>
                  </div>
                  <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-ink-100">
                    <div
                      className="h-full rounded-full bg-brand-600"
                      style={{ width: `${share}%` }}
                    />
                  </div>
                </div>
              );
            })}
            <Button variant="outline" className="mt-2 w-full" asChild>
              <Link to="/admin/bookings">
                Open booking queue
                <ArrowRight aria-hidden="true" />
              </Link>
            </Button>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <div>
            <CardTitle>Top services</CardTitle>
            <p className="mt-1 text-sm text-ink-500">By number of bookings, all time</p>
          </div>
          <Badge tone="neutral">{stats.top_services.length} listed</Badge>
        </CardHeader>
        <CardContent>
          {stats.top_services.length === 0 ? (
            <p className="flex items-center gap-2 text-sm text-ink-500">
              <Clock3 className="size-4" aria-hidden="true" />
              No bookings have been placed yet.
            </p>
          ) : (
            <ul className="space-y-4">
              {stats.top_services.map((service, index) => (
                <li key={service.service_id}>
                  <div className="flex items-center justify-between gap-3 text-sm">
                    <span className="flex min-w-0 items-center gap-2">
                      <span className="grid size-6 shrink-0 place-items-center rounded-md bg-ink-100 text-xs font-semibold text-ink-600">
                        {index + 1}
                      </span>
                      <span className="truncate font-medium text-ink-900">{service.name}</span>
                    </span>
                    <span className="shrink-0 text-ink-500">
                      <span className="font-semibold text-ink-900">{service.bookings}</span>{" "}
                      bookings
                    </span>
                  </div>
                  <div className="mt-1.5 h-2 overflow-hidden rounded-full bg-ink-100">
                    <div
                      className="h-full rounded-full bg-gradient-to-r from-brand-600 to-brand-400"
                      style={{ width: `${Math.max(4, (service.bookings / maxTop) * 100)}%` }}
                    />
                  </div>
                </li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
