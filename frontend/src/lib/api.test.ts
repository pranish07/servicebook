import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { __resetRefreshForTests, ApiError, authApi, servicesApi } from "./api";
import { tokenStore } from "./token";

function jsonResponse(body: unknown, status = 200, headers: Record<string, string> = {}): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json", ...headers },
  });
}

const page = {
  items: [],
  total: 0,
  page: 1,
  page_size: 20,
  pages: 0,
};

beforeEach(() => {
  __resetRefreshForTests();
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("api client refresh", () => {
  it("refreshes once for concurrent 401 responses and retries both requests", async () => {
    let refreshCalls = 0;
    const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = input instanceof Request ? input.url : String(input);
      if (url.endsWith("/auth/refresh")) {
        refreshCalls += 1;
        return Promise.resolve(
          jsonResponse({
            access_token: "fresh-token",
            token_type: "bearer",
            expires_in: 900,
            user: {
              id: "00000000-0000-0000-0000-000000000001",
              email: "customer@example.com",
              full_name: "Customer",
              phone: null,
              role: "CUSTOMER",
              is_active: true,
              last_login_at: null,
              created_at: "2026-01-01T00:00:00Z",
            },
          }),
        );
      }
      const headers = new Headers(init?.headers);
      if (headers.get("Authorization") === "Bearer fresh-token") {
        return Promise.resolve(jsonResponse(page));
      }
      return Promise.resolve(
        jsonResponse({ error: { code: "TOKEN_EXPIRED", message: "Access token expired." } }, 401),
      );
    });
    vi.stubGlobal("fetch", fetchMock);

    const [first, second] = await Promise.all([servicesApi.list(), servicesApi.list()]);

    expect(first.total).toBe(0);
    expect(second.total).toBe(0);
    expect(refreshCalls).toBe(1);
    expect(tokenStore.get()).toBe("fresh-token");
    expect(fetchMock).toHaveBeenCalledTimes(5);
  });

  it("clears the session when the refresh is rejected", async () => {
    const fetchMock = vi.fn((input: RequestInfo | URL) => {
      if ((input instanceof Request ? input.url : String(input)).endsWith("/auth/refresh")) {
        return Promise.resolve(
          jsonResponse({ error: { code: "TOKEN_INVALID", message: "No." } }, 401),
        );
      }
      return Promise.resolve(
        jsonResponse({ error: { code: "TOKEN_INVALID", message: "No." } }, 401),
      );
    });
    vi.stubGlobal("fetch", fetchMock);

    await expect(servicesApi.list()).rejects.toBeInstanceOf(ApiError);
    expect(tokenStore.get()).toBeNull();
  });
});

describe("api error envelope", () => {
  it("maps the backend envelope to ApiError fields", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(() =>
        Promise.resolve(
          jsonResponse(
            {
              error: {
                code: "SLOT_UNAVAILABLE",
                message: "This slot is no longer available.",
                details: { reason: "CAPACITY" },
                request_id: "req-123",
              },
            },
            409,
            { "Retry-After": "30", "X-Request-ID": "req-header" },
          ),
        ),
      ),
    );

    const error = await servicesApi.get("abc").catch((caught: unknown) => caught);
    expect(error).toBeInstanceOf(ApiError);
    const apiError = error as ApiError;
    expect(apiError.status).toBe(409);
    expect(apiError.code).toBe("SLOT_UNAVAILABLE");
    expect(apiError.details).toEqual({ reason: "CAPACITY" });
    expect(apiError.requestId).toBe("req-123");
    expect(apiError.retryAfter).toBe(30);
  });

  it("stores the token returned by login", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(() =>
        Promise.resolve(
          jsonResponse({
            access_token: "login-token",
            token_type: "bearer",
            expires_in: 900,
            user: {
              id: "00000000-0000-0000-0000-000000000001",
              email: "customer@example.com",
              full_name: "Customer",
              phone: null,
              role: "CUSTOMER",
              is_active: true,
              last_login_at: null,
              created_at: "2026-01-01T00:00:00Z",
            },
          }),
        ),
      ),
    );

    const result = await authApi.login({ email: "customer@example.com", password: "secret" });
    expect(result.user.role).toBe("CUSTOMER");
    expect(tokenStore.get()).toBe("login-token");
  });
});
