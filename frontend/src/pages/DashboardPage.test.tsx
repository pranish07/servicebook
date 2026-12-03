import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { BookingSummary, User } from "@/types/api";

import { DashboardPage } from "./DashboardPage";

const mocks = vi.hoisted(() => ({
  summary: vi.fn(),
  user: { current: null as User | null },
}));

vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<{ bookingsApi: Record<string, unknown> }>("@/lib/api");
  return {
    ...actual,
    bookingsApi: { ...actual.bookingsApi, summary: mocks.summary },
  };
});

vi.mock("@/auth/AuthProvider", async () => {
  const actual = await vi.importActual<Record<string, unknown>>("@/auth/AuthProvider");
  return {
    ...actual,
    useAuth: () => ({
      user: mocks.user.current,
      status: "authenticated" as const,
      isAdmin: mocks.user.current?.role === "ADMIN",
      login: vi.fn(),
      register: vi.fn(),
      logout: vi.fn(),
    }),
  };
});

function makeUser(role: User["role"]): User {
  return {
    id: "11111111-1111-1111-1111-111111111111",
    email: "customer@servicebook.app",
    full_name: "Casey Customer",
    phone: null,
    role,
    is_active: true,
    last_login_at: null,
    created_at: "2026-01-01T00:00:00Z",
  };
}

function makeSummary(overrides: Partial<BookingSummary> = {}): BookingSummary {
  return {
    counts: {
      PENDING: 1,
      CONFIRMED: 2,
      IN_PROGRESS: 3,
      COMPLETED: 4,
      CANCELLED: 5,
    },
    upcoming: [
      {
        id: "22222222-2222-2222-2222-222222222222",
        reference: "BK-7K3M9Q2A",
        service_id: "33333333-3333-3333-3333-333333333333",
        service_name: "Deep Home Cleaning",
        status: "CONFIRMED",
        scheduled_start: "2026-12-10T10:00:00+05:45",
        scheduled_end: "2026-12-10T12:00:00+05:45",
        price: "2500.00",
        contact_name: "Casey Customer",
        contact_phone: "+9779800000000",
        service_address: "Kathmandu",
        notes: null,
        cancelled_at: null,
        cancellation_reason: null,
        version: 1,
        created_at: "2026-12-01T10:00:00Z",
        updated_at: "2026-12-01T10:00:00Z",
      },
    ],
    ...overrides,
  };
}

function renderDashboard() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={["/dashboard"]}>
        <Routes>
          <Route path="/dashboard" element={<DashboardPage />} />
          <Route path="/admin" element={<h1>Admin dashboard</h1>} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("DashboardPage", () => {
  beforeEach(() => {
    mocks.summary.mockReset();
    mocks.user.current = makeUser("CUSTOMER");
  });

  it("greets the customer and renders all five counts with filter links", async () => {
    mocks.summary.mockResolvedValue(makeSummary());
    renderDashboard();

    expect(await screen.findByText(/Welcome back, Casey/)).toBeInTheDocument();

    const expected = [
      ["Pending", "PENDING", 1],
      ["Confirmed", "CONFIRMED", 2],
      ["In progress", "IN_PROGRESS", 3],
      ["Completed", "COMPLETED", 4],
      ["Cancelled", "CANCELLED", 5],
    ] as const;

    await screen.findByRole("link", { name: "Pending: 1. View bookings." });

    for (const [label, status, count] of expected) {
      const link = screen.getByRole("link", { name: `${label}: ${count}. View bookings.` });
      expect(link).toHaveAttribute("href", `/bookings?status=${status}`);
      expect(link).toHaveTextContent(String(count));
    }
  });

  it("renders the upcoming bookings", async () => {
    mocks.summary.mockResolvedValue(makeSummary());
    renderDashboard();

    expect(await screen.findByText("Deep Home Cleaning")).toBeInTheDocument();
    expect(screen.getByText("BK-7K3M9Q2A")).toBeInTheDocument();
    expect(screen.getByText("10 Dec 2026, 10:00")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Next up" })).toBeInTheDocument();
  });

  it("shows the empty state when every count is zero", async () => {
    mocks.summary.mockResolvedValue(
      makeSummary({
        counts: { PENDING: 0, CONFIRMED: 0, IN_PROGRESS: 0, COMPLETED: 0, CANCELLED: 0 },
        upcoming: [],
      }),
    );
    renderDashboard();

    expect(await screen.findByText("No bookings yet")).toBeInTheDocument();
    const browseLinks = screen.getAllByRole("link", { name: "Browse services" });
    expect(browseLinks.length).toBeGreaterThan(0);
    for (const link of browseLinks) {
      expect(link).toHaveAttribute("href", "/services");
    }
  });

  it("shows the error state and refetches on retry", async () => {
    const user = userEvent.setup();
    mocks.summary
      .mockRejectedValueOnce(new Error("Network down"))
      .mockResolvedValueOnce(makeSummary({ upcoming: [] }));

    renderDashboard();

    expect(await screen.findByRole("alert")).toHaveTextContent("Network down");
    await user.click(screen.getByRole("button", { name: /Try again/ }));

    expect(
      await screen.findByRole("link", { name: "Pending: 1. View bookings." }),
    ).toBeInTheDocument();
    expect(mocks.summary).toHaveBeenCalledTimes(2);
  });

  it("redirects an administrator to the admin dashboard", async () => {
    mocks.user.current = makeUser("ADMIN");
    mocks.summary.mockResolvedValue(makeSummary());

    renderDashboard();

    expect(await screen.findByRole("heading", { name: "Admin dashboard" })).toBeInTheDocument();
    expect(mocks.summary).not.toHaveBeenCalled();
  });
});
