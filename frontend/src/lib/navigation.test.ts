import { describe, expect, it } from "vitest";

import { safeNextPath } from "./navigation";

describe("safeNextPath", () => {
  it("accepts same-origin absolute paths", () => {
    expect(safeNextPath("/bookings?page=2", "/services")).toBe("/bookings?page=2");
  });

  it("rejects protocol-relative and absolute URLs", () => {
    expect(safeNextPath("//evil.example", "/services")).toBe("/services");
    expect(safeNextPath("https://evil.example", "/services")).toBe("/services");
    expect(safeNextPath("javascript:alert(1)", "/services")).toBe("/services");
  });

  it("falls back when no next path is present", () => {
    expect(safeNextPath(null, "/admin")).toBe("/admin");
    expect(safeNextPath("", "/admin")).toBe("/admin");
  });
});
