import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bell, BellOff, CheckCheck, CheckCircle2, ExternalLink } from "lucide-react";
import { useCallback } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { toast } from "sonner";

import { useAuth } from "@/auth/AuthProvider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorState } from "@/components/ui/error-state";
import { PageHeader } from "@/components/ui/page-header";
import { Pagination } from "@/components/ui/pagination";
import { Skeleton } from "@/components/ui/skeleton";
import { Spinner } from "@/components/ui/spinner";
import { errorMessage, notificationsApi } from "@/lib/api";
import { cn } from "@/lib/cn";
import { intParam, withFilters } from "@/lib/filters";
import { formatRelative } from "@/lib/format";
import { queryKeys } from "@/lib/queryKeys";

const PAGE_SIZE = 15;

export function NotificationsPage() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const [searchParams, setSearchParams] = useSearchParams();
  const unreadOnly = searchParams.get("unread") === "true";
  const page = intParam(searchParams, "page");

  const params = { page, page_size: PAGE_SIZE, unread_only: unreadOnly || undefined };

  const notificationsQuery = useQuery({
    queryKey: queryKeys.notifications.list(params),
    queryFn: () => notificationsApi.list(params),
    placeholderData: keepPreviousData,
  });

  const unreadQuery = useQuery({
    queryKey: queryKeys.notifications.unread(),
    queryFn: () => notificationsApi.unreadCount(),
  });

  const invalidate = () => {
    void queryClient.invalidateQueries({ queryKey: queryKeys.notifications.all });
  };

  const markRead = useMutation({
    mutationFn: (id: string) => notificationsApi.markRead(id),
    onSuccess: invalidate,
    onError: (error) => toast.error(errorMessage(error)),
  });

  const markAll = useMutation({
    mutationFn: () => notificationsApi.markAllRead(),
    onSuccess: (result) => {
      toast.success(
        result.updated === 0 ? "Nothing was unread" : `Marked ${result.updated} as read`,
      );
      invalidate();
    },
    onError: (error) => toast.error(errorMessage(error)),
  });

  const setFilter = useCallback(
    (onlyUnread: boolean) => {
      setSearchParams(
        (previous) =>
          withFilters(
            previous,
            { unread: onlyUnread ? "true" : undefined, page: "" },
            {
              resetPage: false,
            },
          ),
        { replace: true },
      );
    },
    [setSearchParams],
  );

  const bookingLink = (bookingId: string | null) =>
    user?.role === "ADMIN" ? `/admin/bookings/${bookingId}` : `/bookings/${bookingId}`;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Inbox"
        title="Notifications"
        description="Booking confirmations, status changes and cancellations arrive here in real time."
        actions={
          <Button
            variant="outline"
            onClick={() => markAll.mutate()}
            disabled={markAll.isPending || (unreadQuery.data?.count ?? 0) === 0}
          >
            {markAll.isPending ? <Spinner /> : <CheckCheck aria-hidden="true" />}
            Mark all as read
          </Button>
        }
      />

      <div
        className="flex flex-wrap items-center gap-2"
        role="group"
        aria-label="Notification filter"
      >
        <Button
          variant={unreadOnly ? "ghost" : "secondary"}
          size="sm"
          onClick={() => setFilter(false)}
          aria-pressed={!unreadOnly}
        >
          All
        </Button>
        <Button
          variant={unreadOnly ? "secondary" : "ghost"}
          size="sm"
          onClick={() => setFilter(true)}
          aria-pressed={unreadOnly}
        >
          <Bell aria-hidden="true" />
          Unread
          {unreadQuery.data ? (
            <span className="rounded-full bg-brand-700 px-1.5 text-[10px] text-white">
              {unreadQuery.data.count}
            </span>
          ) : null}
        </Button>
      </div>

      {notificationsQuery.isLoading ? (
        <div className="space-y-3">
          {Array.from({ length: 4 }, (_, index) => (
            <Skeleton key={index} className="h-24 rounded-2xl" />
          ))}
        </div>
      ) : notificationsQuery.isError ? (
        <ErrorState
          error={notificationsQuery.error}
          onRetry={() => void notificationsQuery.refetch()}
        />
      ) : notificationsQuery.data && notificationsQuery.data.items.length > 0 ? (
        <>
          <ul className="space-y-3">
            {notificationsQuery.data.items.map((notification) => (
              <li key={notification.id}>
                <Card
                  className={cn(
                    "flex flex-col gap-3 p-4 sm:flex-row sm:items-start sm:justify-between",
                    !notification.is_read && "border-brand-200 bg-brand-50/30",
                  )}
                >
                  <div className="flex min-w-0 gap-3">
                    <span
                      className={cn(
                        "mt-0.5 grid size-9 shrink-0 place-items-center rounded-xl",
                        notification.is_read
                          ? "bg-ink-100 text-ink-500"
                          : "bg-brand-100 text-brand-700",
                      )}
                      aria-hidden="true"
                    >
                      <Bell className="size-4" />
                    </span>
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <h2 className="text-sm font-semibold text-ink-950">{notification.title}</h2>
                        {!notification.is_read ? <Badge tone="brand">New</Badge> : null}
                      </div>
                      <p className="mt-1 text-sm leading-relaxed text-ink-600">
                        {notification.body}
                      </p>
                      <p className="mt-2 flex flex-wrap items-center gap-2 text-xs text-ink-400">
                        <span>{formatRelative(notification.created_at)}</span>
                        <span aria-hidden="true">·</span>
                        <span>{notification.type.replaceAll("_", " ").toLowerCase()}</span>
                      </p>
                    </div>
                  </div>
                  <div className="flex shrink-0 items-center gap-2 sm:flex-col sm:items-end">
                    {notification.booking_id ? (
                      <Button variant="outline" size="sm" asChild>
                        <Link to={bookingLink(notification.booking_id)}>
                          Open booking
                          <ExternalLink aria-hidden="true" />
                        </Link>
                      </Button>
                    ) : null}
                    {!notification.is_read ? (
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => markRead.mutate(notification.id)}
                        disabled={markRead.isPending}
                      >
                        <CheckCircle2 aria-hidden="true" />
                        Mark read
                      </Button>
                    ) : null}
                  </div>
                </Card>
              </li>
            ))}
          </ul>
          <Pagination
            page={notificationsQuery.data.page}
            pages={notificationsQuery.data.pages}
            total={notificationsQuery.data.total}
            pageSize={notificationsQuery.data.page_size}
            onPageChange={(next) =>
              setSearchParams(
                (previous) => withFilters(previous, { page: next }, { resetPage: false }),
                {
                  replace: true,
                },
              )
            }
          />
        </>
      ) : (
        <EmptyState
          icon={unreadOnly ? BellOff : Bell}
          title={unreadOnly ? "You are all caught up" : "No notifications yet"}
          description={
            unreadOnly
              ? "Every notification has been read. New updates will appear here as they happen."
              : "When a booking is confirmed, completed or cancelled, the update lands here."
          }
          action={
            unreadOnly ? (
              <Button variant="outline" onClick={() => setFilter(false)}>
                View all notifications
              </Button>
            ) : (
              <Button asChild>
                <Link to="/services">Browse services</Link>
              </Button>
            )
          }
        />
      )}
    </div>
  );
}
