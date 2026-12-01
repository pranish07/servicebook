import type {
  AdminBookingListParams,
  BookingListParams,
  NotificationListParams,
  ServiceListParams,
  UserListParams,
} from "@/types/api";

export const queryKeys = {
  auth: {
    me: ["auth", "me"] as const,
  },
  services: {
    all: ["services"] as const,
    list: (params: ServiceListParams) => ["services", "list", params] as const,
    categories: () => ["services", "categories"] as const,
    detail: (id: string) => ["services", "detail", id] as const,
    availability: (id: string, date: string) => ["services", "availability", id, date] as const,
  },
  bookings: {
    all: ["bookings"] as const,
    list: (params: BookingListParams) => ["bookings", "list", params] as const,
    summary: () => ["bookings", "summary"] as const,
    detail: (id: string) => ["bookings", "detail", id] as const,
  },
  admin: {
    all: ["admin"] as const,
    bookings: (params: AdminBookingListParams) => ["admin", "bookings", params] as const,
    booking: (id: string) => ["admin", "booking", id] as const,
    stats: () => ["admin", "stats"] as const,
    users: (params: UserListParams) => ["admin", "users", params] as const,
  },
  notifications: {
    all: ["notifications"] as const,
    list: (params: NotificationListParams) => ["notifications", "list", params] as const,
    unread: () => ["notifications", "unread"] as const,
  },
};
