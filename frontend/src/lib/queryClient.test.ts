import { describe, expect, it } from "vitest";

import { ApiError } from "./api";
import { createQueryClient } from "./queryClient";

type RetryFn = (failureCount: number, error: unknown) => boolean;

describe("createQueryClient", () => {
  it("does not retry 4xx errors", () => {
    const retry = createQueryClient().getDefaultOptions().queries?.retry as RetryFn;
    expect(retry(0, new ApiError(400, "VALIDATION_ERROR", "Bad request"))).toBe(false);
    expect(retry(0, new ApiError(401, "TOKEN_EXPIRED", "Expired"))).toBe(false);
  });

  it("retries server errors at most twice", () => {
    const retry = createQueryClient().getDefaultOptions().queries?.retry as RetryFn;
    const error = new ApiError(500, "INTERNAL_ERROR", "Boom");
    expect(retry(0, error)).toBe(true);
    expect(retry(1, error)).toBe(true);
    expect(retry(2, error)).toBe(false);
  });

  it("treats unknown errors as retryable", () => {
    const retry = createQueryClient().getDefaultOptions().queries?.retry as RetryFn;
    expect(retry(0, new Error("network"))).toBe(true);
  });
});
