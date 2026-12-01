import type { BookingStatus, UserRole } from "@/types/api";

/** URL search-param helpers shared by every filterable list page. */

export function firstParam(params: URLSearchParams, key: string): string {
  return params.get(key)?.trim() ?? "";
}

export function intParam(params: URLSearchParams, key: string, fallback = 1): number {
  const raw = Number(params.get(key));
  return Number.isInteger(raw) && raw >= 1 ? raw : fallback;
}

export function boolParam(params: URLSearchParams, key: string): boolean | undefined {
  const raw = params.get(key);
  if (raw === "true") return true;
  if (raw === "false") return false;
  return undefined;
}

const BOOKING_STATUSES: readonly BookingStatus[] = [
  "PENDING",
  "CONFIRMED",
  "IN_PROGRESS",
  "COMPLETED",
  "CANCELLED",
];

export function parseBookingStatuses(params: URLSearchParams): BookingStatus[] {
  return BOOKING_STATUSES.filter((status) =>
    params.getAll("status").some((value) => value.toUpperCase() === status),
  );
}

const ROLES: readonly UserRole[] = ["CUSTOMER", "ADMIN"];

export function parseRole(params: URLSearchParams): UserRole | undefined {
  const raw = params.get("role")?.toUpperCase();
  return ROLES.find((role) => role === raw);
}

/**
 * Set or delete parameters, resetting pagination whenever a filter changes.
 * Returns a new URLSearchParams so callers stay immutable.
 */
export function withFilters(
  current: URLSearchParams,
  changes: Record<string, string | string[] | number | boolean | undefined | null>,
  options: { resetPage?: boolean } = {},
): URLSearchParams {
  const next = new URLSearchParams(current);
  for (const [key, value] of Object.entries(changes)) {
    next.delete(key);
    if (Array.isArray(value)) {
      for (const item of value) {
        if (item !== "") next.append(key, item);
      }
    } else if (value !== undefined && value !== null && value !== "" && value !== false) {
      next.set(key, String(value));
    }
  }
  if (options.resetPage !== false) next.delete("page");
  return next;
}
