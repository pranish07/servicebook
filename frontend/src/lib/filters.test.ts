import { describe, expect, it } from "vitest";

import {
  boolParam,
  firstParam,
  intParam,
  parseBookingStatuses,
  parseRole,
  withFilters,
} from "./filters";

describe("withFilters", () => {
  it("sets values and resets the page by default", () => {
    const next = withFilters(new URLSearchParams("page=3&q=old"), { q: "cleaner" });
    expect(next.get("q")).toBe("cleaner");
    expect(next.has("page")).toBe(false);
  });

  it("keeps the page when asked", () => {
    const next = withFilters(new URLSearchParams("page=3"), { q: "x" }, { resetPage: false });
    expect(next.get("page")).toBe("3");
  });

  it("appends repeated values and clears empty ones", () => {
    const next = withFilters(new URLSearchParams("status=PENDING"), {
      status: ["CONFIRMED", "CANCELLED"],
      q: "",
    });
    expect(next.getAll("status")).toEqual(["CONFIRMED", "CANCELLED"]);
    expect(next.has("q")).toBe(false);
  });

  it("drops false and nullish values", () => {
    const next = withFilters(new URLSearchParams("is_active=false"), {
      is_active: false,
      category: undefined,
    });
    expect(next.has("is_active")).toBe(false);
    expect(next.has("category")).toBe(false);
  });

  it("does not mutate the input", () => {
    const original = new URLSearchParams("q=a");
    withFilters(original, { q: "b" });
    expect(original.get("q")).toBe("a");
  });
});

describe("scalar parsers", () => {
  it("parses first, integer and boolean params", () => {
    const params = new URLSearchParams("q=%20hello%20&page=2&unread=true&active=false");
    expect(firstParam(params, "q")).toBe("hello");
    expect(intParam(params, "page")).toBe(2);
    expect(intParam(params, "missing")).toBe(1);
    expect(intParam(new URLSearchParams("page=-4"), "page")).toBe(1);
    expect(boolParam(params, "unread")).toBe(true);
    expect(boolParam(params, "active")).toBe(false);
    expect(boolParam(params, "missing")).toBeUndefined();
  });

  it("parses repeated booking statuses in canonical order", () => {
    const params = new URLSearchParams("status=cancelled&status=PENDING&status=confirmed");
    expect(parseBookingStatuses(params)).toEqual(["PENDING", "CONFIRMED", "CANCELLED"]);
    expect(parseBookingStatuses(new URLSearchParams("status=nope"))).toEqual([]);
  });

  it("parses roles case-insensitively", () => {
    expect(parseRole(new URLSearchParams("role=admin"))).toBe("ADMIN");
    expect(parseRole(new URLSearchParams("role=customer"))).toBe("CUSTOMER");
    expect(parseRole(new URLSearchParams("role=owner"))).toBeUndefined();
  });
});
