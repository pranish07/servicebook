import { emitSessionExpired, tokenStore } from "./token";
import type {
  AdminBooking,
  AdminBookingListParams,
  AdminStats,
  Availability,
  Booking,
  BookingCreate,
  BookingDetail,
  BookingListParams,
  BookingSummary,
  LoginRequest,
  Notification,
  NotificationListParams,
  Page,
  RegisterRequest,
  Service,
  ServiceCreate,
  ServiceListParams,
  ServiceUpdate,
  StatusUpdateRequest,
  TokenResponse,
  User,
  UserListParams,
} from "@/types/api";

const RAW_BASE = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/+$/, "");
const API_PREFIX = `${RAW_BASE}/api/v1`;
const BROWSER_HEADER = { "X-Requested-With": "XMLHttpRequest" };

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: unknown;
  readonly requestId: string | null;
  readonly retryAfter: number | null;

  constructor(
    status: number,
    code: string,
    message: string,
    options: { details?: unknown; requestId?: string | null; retryAfter?: number | null } = {},
  ) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = options.details ?? null;
    this.requestId = options.requestId ?? null;
    this.retryAfter = options.retryAfter ?? null;
  }
}

interface ErrorEnvelope {
  error?: {
    code?: string;
    message?: string;
    details?: unknown;
    request_id?: string | null;
  };
}

interface RequestOptions extends Omit<RequestInit, "body"> {
  body?: unknown;
  /** Attach the bearer token (defaults to true). */
  auth?: boolean;
  /** Internal: the request has already been retried after refreshing. */
  retried?: boolean;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

async function parseError(response: Response): Promise<ApiError> {
  let envelope: ErrorEnvelope | null = null;
  try {
    const parsed: unknown = await response.json();
    if (isRecord(parsed) && isRecord(parsed.error)) envelope = parsed;
  } catch {
    envelope = null;
  }
  const error = envelope?.error;
  return new ApiError(
    response.status,
    error?.code ?? `HTTP_${response.status}`,
    error?.message ?? response.statusText ?? "Request failed",
    {
      details: error?.details,
      requestId: error?.request_id ?? response.headers.get("X-Request-ID"),
      retryAfter: Number(response.headers.get("Retry-After")) || null,
    },
  );
}

type QueryScalar = string | number | boolean;

function isQueryScalar(value: unknown): value is QueryScalar {
  return typeof value === "string" || typeof value === "number" || typeof value === "boolean";
}

function buildQuery(params: Record<string, unknown> | undefined): string {
  if (!params) return "";
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === "") continue;
    if (Array.isArray(value)) {
      for (const item of value) {
        if (isQueryScalar(item) && item !== "") search.append(key, String(item));
      }
    } else if (isQueryScalar(value)) {
      search.set(key, String(value));
    }
  }
  const query = search.toString();
  return query ? `?${query}` : "";
}

let refreshInFlight: Promise<TokenResponse | null> | null = null;

async function performRefresh(): Promise<TokenResponse | null> {
  try {
    const response = await fetch(`${API_PREFIX}/auth/refresh`, {
      method: "POST",
      credentials: "include",
      headers: { ...BROWSER_HEADER, Accept: "application/json" },
    });
    if (!response.ok) {
      tokenStore.clear();
      return null;
    }
    const data = (await response.json()) as TokenResponse;
    tokenStore.set(data.access_token);
    return data;
  } catch {
    tokenStore.clear();
    return null;
  }
}

/**
 * Single-flight refresh: every caller that hits a 401 while a refresh is in
 * progress awaits the same promise, so the rotating token is never replayed.
 */
export function refreshSession(): Promise<TokenResponse | null> {
  if (!refreshInFlight) {
    refreshInFlight = performRefresh().finally(() => {
      refreshInFlight = null;
    });
  }
  return refreshInFlight;
}

/** Test-only hook so suites can isolate the single-flight promise. */
export function __resetRefreshForTests(): void {
  refreshInFlight = null;
  tokenStore.clear();
}

async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { body, auth = true, retried = false, headers, ...rest } = options;
  const token = tokenStore.get();
  const requestHeaders = new Headers(headers);
  requestHeaders.set("Accept", "application/json");
  if (body !== undefined && !(body instanceof FormData)) {
    requestHeaders.set("Content-Type", "application/json");
  }
  if (auth && token) requestHeaders.set("Authorization", `Bearer ${token}`);

  const response = await fetch(`${API_PREFIX}${path}`, {
    ...rest,
    credentials: "include",
    headers: requestHeaders,
    ...(body !== undefined ? { body: body instanceof FormData ? body : JSON.stringify(body) } : {}),
  });

  if (
    response.status === 401 &&
    auth &&
    !retried &&
    !path.startsWith("/auth/login") &&
    !path.startsWith("/auth/register")
  ) {
    const refreshed = await refreshSession();
    if (refreshed) {
      return request<T>(path, { ...options, retried: true });
    }
    tokenStore.clear();
    emitSessionExpired();
    throw await parseError(response);
  }

  if (!response.ok) throw await parseError(response);
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

export const authApi = {
  async register(payload: RegisterRequest): Promise<TokenResponse> {
    const result = await request<TokenResponse>("/auth/register", {
      method: "POST",
      body: payload,
      auth: false,
    });
    tokenStore.set(result.access_token);
    return result;
  },
  async login(payload: LoginRequest): Promise<TokenResponse> {
    const result = await request<TokenResponse>("/auth/login", {
      method: "POST",
      body: payload,
      auth: false,
    });
    tokenStore.set(result.access_token);
    return result;
  },
  async logout(): Promise<void> {
    try {
      await request<void>("/auth/logout", {
        method: "POST",
        headers: BROWSER_HEADER,
      });
    } finally {
      tokenStore.clear();
    }
  },
  me(): Promise<User> {
    return request<User>("/auth/me");
  },
};

export const servicesApi = {
  list(params: ServiceListParams = {}): Promise<Page<Service>> {
    return request<Page<Service>>(`/services${buildQuery({ ...params })}`);
  },
  categories(): Promise<string[]> {
    return request<string[]>("/services/categories");
  },
  get(id: string): Promise<Service> {
    return request<Service>(`/services/${id}`);
  },
  availability(id: string, date: string): Promise<Availability> {
    return request<Availability>(`/services/${id}/availability${buildQuery({ date })}`);
  },
  create(payload: ServiceCreate): Promise<Service> {
    return request<Service>("/services", { method: "POST", body: payload });
  },
  update(id: string, payload: ServiceUpdate): Promise<Service> {
    return request<Service>(`/services/${id}`, { method: "PATCH", body: payload });
  },
  remove(id: string): Promise<void> {
    return request<void>(`/services/${id}`, { method: "DELETE" });
  },
};

export const bookingsApi = {
  create(payload: BookingCreate, idempotencyKey: string): Promise<Booking> {
    return request<Booking>("/bookings", {
      method: "POST",
      body: payload,
      headers: { "Idempotency-Key": idempotencyKey },
    });
  },
  list(params: BookingListParams = {}): Promise<Page<Booking>> {
    return request<Page<Booking>>(`/bookings${buildQuery({ ...params })}`);
  },
  summary(): Promise<BookingSummary> {
    return request<BookingSummary>("/bookings/summary");
  },
  get(id: string): Promise<BookingDetail> {
    return request<BookingDetail>(`/bookings/${id}`);
  },
  cancel(id: string, reason?: string): Promise<Booking> {
    return request<Booking>(`/bookings/${id}/cancel`, {
      method: "POST",
      body: reason ? { reason } : {},
    });
  },
};

export const adminApi = {
  bookings: {
    list(params: AdminBookingListParams = {}): Promise<Page<AdminBooking>> {
      return request<Page<AdminBooking>>(`/admin/bookings${buildQuery({ ...params })}`);
    },
    get(id: string): Promise<BookingDetail> {
      return request<BookingDetail>(`/admin/bookings/${id}`);
    },
    changeStatus(id: string, payload: StatusUpdateRequest): Promise<Booking> {
      return request<Booking>(`/admin/bookings/${id}/status`, {
        method: "PATCH",
        body: payload,
      });
    },
    reopen(id: string, reason: string): Promise<Booking> {
      return request<Booking>(`/admin/bookings/${id}/reopen`, {
        method: "POST",
        body: { reason },
      });
    },
  },
  stats(): Promise<AdminStats> {
    return request<AdminStats>("/admin/stats");
  },
};

export const notificationsApi = {
  list(params: NotificationListParams = {}): Promise<Page<Notification>> {
    return request<Page<Notification>>(`/notifications${buildQuery({ ...params })}`);
  },
  unreadCount(): Promise<{ count: number }> {
    return request<{ count: number }>("/notifications/unread-count");
  },
  markRead(id: string): Promise<Notification> {
    return request<Notification>(`/notifications/${id}/read`, { method: "POST" });
  },
  markAllRead(): Promise<{ updated: number }> {
    return request<{ updated: number }>("/notifications/read-all", { method: "POST" });
  },
};

export const usersApi = {
  list(params: UserListParams = {}): Promise<Page<User>> {
    return request<Page<User>>(`/users${buildQuery({ ...params })}`);
  },
};

export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  if (error instanceof Error) return error.message;
  return "Something went wrong. Please try again.";
}
