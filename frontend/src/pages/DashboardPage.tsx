import { useQuery } from "@tanstack/react-query";
import { CalendarDays, CalendarPlus, ClipboardList } from "lucide-react";
import { Link, Navigate } from "react-router-dom";

import { useAuth } from "@/auth/AuthProvider";
import { BookingCountCards, COUNTED_STATUSES } from "@/components/booking-count-cards";
import { UpcomingBookings } from "@/components/upcoming-bookings";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorState } from "@/components/ui/error-state";
import { PageHeader } from "@/components/ui/page-header";
import { Skeleton } from "@/components/ui/skeleton";
import { bookingsApi } from "@/lib/api";
import { queryKeys } from "@/lib/queryKeys";

function DashboardSkeleton() {
  return (
    <div className="space-y-6" aria-busy="true" aria-label="Loading dashboard">
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 md:grid-cols-3 xl:grid-cols-5">
        {COUNTED_STATUSES.map((status) => (
          <Skeleton key={status} className="h-24 rounded-2xl" />
        ))}
      </div>
      <Skeleton className="h-48 rounded-2xl" />
    </div>
  );
}

function CustomerDashboard({ firstName }: { firstName: string }) {
  const summaryQuery = useQuery({
    queryKey: queryKeys.bookings.summary(),
    queryFn: () => bookingsApi.summary(),
  });

  const counts = summaryQuery.data?.counts ?? {};
  const total = Object.values(counts).reduce((sum, value) => sum + value, 0);

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Customer"
        title="Dashboard"
        description={`Welcome back, ${firstName}. A quick overview of your bookings, what is coming up, and where to go next.`}
        actions={
          <>
            <Button asChild variant="outline">
              <Link to="/bookings">
                <ClipboardList aria-hidden="true" />
                My bookings
              </Link>
            </Button>
            <Button asChild>
              <Link to="/services">
                <CalendarPlus aria-hidden="true" />
                Browse services
              </Link>
            </Button>
          </>
        }
      />

      {summaryQuery.isLoading ? (
        <DashboardSkeleton />
      ) : summaryQuery.isError ? (
        <ErrorState
          error={summaryQuery.error}
          onRetry={() => void summaryQuery.refetch()}
          title="We could not load your dashboard"
        />
      ) : (
        <>
          <BookingCountCards counts={counts} hrefFor={(status) => `/bookings?status=${status}`} />
          {total === 0 ? (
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
          ) : (
            <UpcomingBookings bookings={summaryQuery.data?.upcoming ?? []} />
          )}
        </>
      )}
    </div>
  );
}

export function DashboardPage() {
  const { user } = useAuth();
  if (user?.role === "ADMIN") return <Navigate to="/admin" replace />;

  const firstName = user?.full_name.trim().split(/\s+/)[0] || "there";
  return <CustomerDashboard firstName={firstName} />;
}
