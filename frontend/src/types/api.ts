import type { components } from "./openapi";

type Schemas = components["schemas"];

export type UserRole = Schemas["UserRole"];
export type User = Schemas["UserOut"];
export type TokenResponse = Schemas["TokenResponse"];
export type LoginRequest = Schemas["LoginRequest"];
export type RegisterRequest = Schemas["RegisterRequest"];
export type Service = Schemas["ServiceOut"];
export type ServiceCreate = Schemas["ServiceCreate"];
export type ServiceUpdate = Schemas["ServiceUpdate"];
export type Availability = Schemas["AvailabilityOut"];
export type AvailabilitySlot = Schemas["AvailabilitySlotOut"];
export type BookingStatus = Schemas["BookingStatus"];
export type BookingCreate = Schemas["BookingCreate"];
export type Booking = Schemas["BookingOut"];
export type BookingDetail = Schemas["BookingDetailOut"];
export type AdminBooking = Schemas["AdminBookingOut"];
export type BookingSummary = Schemas["BookingSummaryOut"];
export type BookingHistory = Schemas["HistoryOut"];
export type AdminStats = Schemas["AdminStatsOut"];
export type Notification = Schemas["NotificationOut"];
export type ReopenRequest = Schemas["ReopenRequest"];
export type StatusUpdateRequest = Schemas["StatusUpdateRequest"];

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface PageParams {
  page?: number;
  page_size?: number;
}

export interface ServiceListParams extends PageParams {
  q?: string;
  category?: string;
  min_price?: string;
  max_price?: string;
  is_active?: boolean;
  sort_by?: "name" | "price" | "duration_minutes" | "created_at";
  sort_order?: "asc" | "desc";
}

export interface BookingListParams extends PageParams {
  status?: BookingStatus[];
  date_from?: string;
  date_to?: string;
  service_id?: string;
  sort_by?: "scheduled_start" | "created_at" | "status";
  sort_order?: "asc" | "desc";
}

export interface AdminBookingListParams extends BookingListParams {
  customer_id?: string;
  q?: string;
}

export interface UserListParams extends PageParams {
  q?: string;
  role?: UserRole;
  is_active?: boolean;
  sort_by?: "email" | "full_name" | "role" | "created_at" | "last_login_at";
  sort_order?: "asc" | "desc";
}

export interface NotificationListParams extends PageParams {
  unread_only?: boolean;
}
