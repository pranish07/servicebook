import { describe, expect, it } from "vitest";

import {
  addDaysToIsoDate,
  formatClockTime,
  formatDate,
  formatDateTime,
  formatDuration,
  formatIsoDate,
  formatMoney,
  formatShortIsoDate,
  initials,
  todayInBusinessTimezone,
} from "./format";

describe("formatMoney", () => {
  it("formats decimal strings as NPR with two decimals", () => {
    expect(formatMoney("2500.5")).toMatch(/2,500\.50/);
    expect(formatMoney("0")).toMatch(/0\.00/);
  });

  it("handles missing and invalid values", () => {
    expect(formatMoney(null)).toBe("—");
    expect(formatMoney(undefined)).toBe("—");
    expect(formatMoney("not-a-number")).toBe("—");
  });
});

describe("business timezone formatting", () => {
  it("renders timestamps in Asia/Kathmandu", () => {
    const formatted = formatDateTime("2026-12-10T04:15:00Z");
    expect(formatted).toContain("10 Dec 2026");
    expect(formatted).toContain("10:00");
  });

  it("formats dates and short dates", () => {
    expect(formatDate("2026-12-10T04:15:00Z")).toBe("10 Dec 2026");
    expect(formatShortIsoDate("2026-12-10")).toBe("10 Dec");
    expect(formatIsoDate("2026-12-10")).toContain("Thu");
  });

  it("returns the current business date as ISO", () => {
    expect(todayInBusinessTimezone()).toMatch(/^\d{4}-\d{2}-\d{2}$/);
  });

  it("adds days across month and year boundaries", () => {
    expect(addDaysToIsoDate("2026-12-31", 1)).toBe("2027-01-01");
    expect(addDaysToIsoDate("2026-03-01", -1)).toBe("2026-02-28");
  });
});

describe("durations and clock times", () => {
  it("formats durations", () => {
    expect(formatDuration(30)).toBe("30 min");
    expect(formatDuration(60)).toBe("1 hr");
    expect(formatDuration(90)).toBe("1 hr 30 min");
    expect(formatDuration(120)).toBe("2 hr");
  });

  it("formats wall-clock values without timezone math", () => {
    expect(formatClockTime("09:00:00")).toBe("09:00");
    expect(formatClockTime("18:05")).toBe("18:05");
    expect(formatClockTime(null)).toBe("—");
  });
});

describe("initials", () => {
  it("takes up to two initials", () => {
    expect(initials("Asha Sharma")).toBe("AS");
    expect(initials("Bikash")).toBe("B");
    expect(initials("  ")).toBe("");
  });
});
