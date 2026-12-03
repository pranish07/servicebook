import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

import { BookingCountCards } from "./booking-count-cards";

describe("BookingCountCards", () => {
  it("calls the filter handler with the selected status", async () => {
    const user = userEvent.setup();
    const onSelect = vi.fn();

    render(
      <MemoryRouter>
        <BookingCountCards counts={{ PENDING: 2 }} selected={["CONFIRMED"]} onSelect={onSelect} />
      </MemoryRouter>,
    );

    expect(screen.getByRole("button", { name: /Pending/ })).toHaveTextContent("2");
    await user.click(screen.getByRole("button", { name: /Pending/ }));

    expect(onSelect).toHaveBeenCalledWith("PENDING");
    expect(screen.getByRole("button", { name: /Confirmed/ })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
  });

  it("renders links when an href builder is provided", () => {
    render(
      <MemoryRouter>
        <BookingCountCards
          counts={{ COMPLETED: 4 }}
          hrefFor={(status) => `/bookings?status=${status}`}
        />
      </MemoryRouter>,
    );

    expect(screen.getByRole("link", { name: /Completed: 4/ })).toHaveAttribute(
      "href",
      "/bookings?status=COMPLETED",
    );
  });

  it("renders every status with a default count of zero", () => {
    render(
      <MemoryRouter>
        <BookingCountCards counts={{}} hrefFor={(status) => `/bookings?status=${status}`} />
      </MemoryRouter>,
    );

    expect(screen.getAllByRole("link")).toHaveLength(5);
  });
});
