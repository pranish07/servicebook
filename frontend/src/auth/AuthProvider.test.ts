import { describe, expect, it } from "vitest";

import { homeForRole } from "./AuthProvider";

describe("homeForRole", () => {
  it("sends administrators to the admin dashboard", () => {
    expect(homeForRole("ADMIN")).toBe("/admin");
  });

  it("sends customers to the customer dashboard", () => {
    expect(homeForRole("CUSTOMER")).toBe("/dashboard");
  });

  it("falls back to the customer dashboard when no role is known", () => {
    expect(homeForRole(undefined)).toBe("/dashboard");
  });
});
