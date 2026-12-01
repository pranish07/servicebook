import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { Pagination } from "./pagination";

describe("Pagination", () => {
  it("shows the visible range and pages", () => {
    render(
      <Pagination page={2} pages={5} total={45} pageSize={10} onPageChange={() => undefined} />,
    );
    expect(screen.getByText(/Showing/)).toHaveTextContent("Showing 11–20 of 45");
    expect(screen.getByText("2 / 5")).toBeInTheDocument();
  });

  it("disables previous on the first page", () => {
    render(
      <Pagination page={1} pages={3} total={30} pageSize={10} onPageChange={() => undefined} />,
    );
    expect(screen.getByRole("button", { name: "Previous page" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Next page" })).toBeEnabled();
  });

  it("emits the next and previous pages", async () => {
    const user = userEvent.setup();
    const onPageChange = vi.fn();
    render(<Pagination page={2} pages={3} total={30} pageSize={10} onPageChange={onPageChange} />);

    await user.click(screen.getByRole("button", { name: "Next page" }));
    await user.click(screen.getByRole("button", { name: "Previous page" }));

    expect(onPageChange).toHaveBeenNthCalledWith(1, 3);
    expect(onPageChange).toHaveBeenNthCalledWith(2, 1);
  });

  it("handles an empty result", () => {
    render(
      <Pagination page={1} pages={0} total={0} pageSize={10} onPageChange={() => undefined} />,
    );
    expect(screen.getByText(/Showing/)).toHaveTextContent("Showing 0–0 of 0");
  });
});
