import { ArrowUpRight } from "lucide-react";
import { Link } from "react-router-dom";

import { formatDateTime, formatMoney } from "@/lib/format";
import type { AdminBooking, Booking } from "@/types/api";
import { BookingStatusBadge } from "./ui/status-badge";

interface BookingTableProps {
  bookings: Array<Booking | AdminBooking>;
  admin?: boolean;
}

export function BookingTable({ bookings, admin = false }: BookingTableProps) {
  return (
    <div className="surface overflow-hidden">
      <div className="overflow-x-auto">
        <table className="w-full min-w-[760px] text-left text-sm">
          <caption className="sr-only">Bookings</caption>
          <thead className="border-b border-ink-200 bg-ink-50/80 text-xs uppercase tracking-wide text-ink-500">
            <tr>
              <th scope="col" className="px-4 py-3 font-semibold">
                Reference
              </th>
              <th scope="col" className="px-4 py-3 font-semibold">
                Service
              </th>
              {admin ? (
                <th scope="col" className="px-4 py-3 font-semibold">
                  Customer
                </th>
              ) : null}
              <th scope="col" className="px-4 py-3 font-semibold">
                Scheduled
              </th>
              <th scope="col" className="px-4 py-3 font-semibold">
                Status
              </th>
              <th scope="col" className="px-4 py-3 text-right font-semibold">
                Price
              </th>
              <th scope="col" className="px-4 py-3 text-right font-semibold">
                <span className="sr-only">Actions</span>
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-ink-100">
            {bookings.map((booking) => {
              const detailHref = admin
                ? `/admin/bookings/${booking.id}`
                : `/bookings/${booking.id}`;
              return (
                <tr key={booking.id} className="transition hover:bg-ink-50/60">
                  <td className="whitespace-nowrap px-4 py-3.5">
                    <Link
                      to={detailHref}
                      className="font-mono text-xs font-semibold text-brand-800 hover:underline"
                    >
                      {booking.reference}
                    </Link>
                  </td>
                  <td className="max-w-48 truncate px-4 py-3.5 font-medium text-ink-900">
                    {booking.service_name}
                  </td>
                  {admin ? (
                    <td className="px-4 py-3.5">
                      {"customer" in booking && booking.customer ? (
                        <div className="min-w-0">
                          <p className="truncate font-medium text-ink-900">
                            {booking.customer.full_name}
                          </p>
                          <p className="truncate text-xs text-ink-500">{booking.customer.email}</p>
                        </div>
                      ) : (
                        "—"
                      )}
                    </td>
                  ) : null}
                  <td className="whitespace-nowrap px-4 py-3.5 text-ink-600">
                    {formatDateTime(booking.scheduled_start)}
                  </td>
                  <td className="px-4 py-3.5">
                    <BookingStatusBadge status={booking.status} />
                  </td>
                  <td className="whitespace-nowrap px-4 py-3.5 text-right font-medium text-ink-800">
                    {formatMoney(booking.price)}
                  </td>
                  <td className="px-4 py-3.5 text-right">
                    <Link
                      to={detailHref}
                      className="inline-flex items-center gap-1 rounded text-xs font-semibold text-brand-700 hover:text-brand-900"
                    >
                      View
                      <ArrowUpRight className="size-3.5" aria-hidden="true" />
                    </Link>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
