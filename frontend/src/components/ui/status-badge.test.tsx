import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { BookingStatusBadge } from "./status-badge";

describe("BookingStatusBadge", () => {
  it("renders a human label for a known status", () => {
    render(<BookingStatusBadge status="IN_PROGRESS" />);
    expect(screen.getByText("In progress")).toBeInTheDocument();
  });

  it("falls back to the raw value for an unknown status", () => {
    render(<BookingStatusBadge status="UNKNOWN" />);
    expect(screen.getByText("UNKNOWN")).toBeInTheDocument();
  });
});
