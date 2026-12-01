import type { BookingStatus } from "@/types/api";

export const BOOKING_STATUSES: readonly BookingStatus[] = [
  "PENDING",
  "CONFIRMED",
  "IN_PROGRESS",
  "COMPLETED",
  "CANCELLED",
];

export const STATUS_LABELS: Record<BookingStatus, string> = {
  PENDING: "Pending",
  CONFIRMED: "Confirmed",
  IN_PROGRESS: "In progress",
  COMPLETED: "Completed",
  CANCELLED: "Cancelled",
};

export const STATUS_DESCRIPTIONS: Record<BookingStatus, string> = {
  PENDING: "Waiting for an administrator to confirm the appointment.",
  CONFIRMED: "The appointment is approved and scheduled.",
  IN_PROGRESS: "The service is currently being delivered.",
  COMPLETED: "The service has been delivered.",
  CANCELLED: "The booking was cancelled.",
};

export const STATUS_TONE: Record<BookingStatus, "amber" | "blue" | "violet" | "green" | "red"> = {
  PENDING: "amber",
  CONFIRMED: "blue",
  IN_PROGRESS: "violet",
  COMPLETED: "green",
  CANCELLED: "red",
};

export function isBookingStatus(value: string): value is BookingStatus {
  return (BOOKING_STATUSES as readonly string[]).includes(value);
}

export function statusLabel(status: string): string {
  return isBookingStatus(status) ? STATUS_LABELS[status] : status;
}

/** Legal admin transitions, mirrored from the backend state machine for UI hints. */
export const ADMIN_TRANSITIONS: Record<BookingStatus, BookingStatus[]> = {
  PENDING: ["CONFIRMED", "CANCELLED"],
  CONFIRMED: ["IN_PROGRESS", "CANCELLED"],
  IN_PROGRESS: ["COMPLETED", "CANCELLED"],
  COMPLETED: [],
  CANCELLED: [],
};
