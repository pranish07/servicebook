import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { FilterX, Search, Users } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorState } from "@/components/ui/error-state";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { PageHeader } from "@/components/ui/page-header";
import { Pagination } from "@/components/ui/pagination";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { usersApi } from "@/lib/api";
import { firstParam, intParam, parseRole, withFilters } from "@/lib/filters";
import { formatDateTime, initials } from "@/lib/format";
import { queryKeys } from "@/lib/queryKeys";
import { useDebouncedValue } from "@/lib/useDebouncedValue";
import type { UserListParams } from "@/types/api";

const PAGE_SIZE = 15;

const sortOptions = [
  { value: "created_at:desc", label: "Newest accounts" },
  { value: "created_at:asc", label: "Oldest accounts" },
  { value: "full_name:asc", label: "Name A–Z" },
  { value: "email:asc", label: "Email A–Z" },
  { value: "last_login_at:desc", label: "Recent sign-in" },
];

export function AdminUsersPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const q = firstParam(searchParams, "q");
  const role = parseRole(searchParams);
  const activeRaw = searchParams.get("is_active");
  const isActive = activeRaw === "true" ? true : activeRaw === "false" ? false : undefined;
  const sortRaw = firstParam(searchParams, "sort") || "created_at:desc";
  const [sortBy = "created_at", sortOrder = "desc"] = sortRaw.split(":");
  const page = intParam(searchParams, "page");
  const [search, setSearch] = useState(q);
  const debouncedSearch = useDebouncedValue(search, 350);
  const hasFilters = Boolean(q || role || activeRaw);

  const update = useCallback(
    (changes: Record<string, string | number | undefined>, resetPage = true) => {
      setSearchParams((previous) => withFilters(previous, changes, { resetPage }), {
        replace: true,
      });
    },
    [setSearchParams],
  );

  useEffect(() => {
    setSearch(q);
  }, [q]);

  useEffect(() => {
    if (debouncedSearch.trim() !== q) update({ q: debouncedSearch.trim() });
  }, [debouncedSearch, q, update]);

  const params: UserListParams = {
    page,
    page_size: PAGE_SIZE,
    q: q || undefined,
    role,
    is_active: isActive,
    sort_by: sortBy as UserListParams["sort_by"],
    sort_order: sortOrder as UserListParams["sort_order"],
  };

  const usersQuery = useQuery({
    queryKey: queryKeys.admin.users(params),
    queryFn: () => usersApi.list(params),
    placeholderData: keepPreviousData,
  });

  const clearFilters = () => {
    setSearch("");
    setSearchParams(new URLSearchParams(), { replace: true });
  };

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Administration"
        title="User directory"
        description="Read-only directory of customers and administrators. Self-registration always creates customers."
      />

      <section
        className="surface grid gap-3 p-4 md:grid-cols-[minmax(0,1fr)_180px_180px_220px]"
        aria-label="User filters"
      >
        <Field label="Search" htmlFor="admin-user-search">
          <div className="relative">
            <Search
              className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-ink-400"
              aria-hidden="true"
            />
            <Input
              id="admin-user-search"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Name or email"
              className="pl-9"
            />
          </div>
        </Field>
        <div>
          <label htmlFor="admin-user-role" className="field-label">
            Role
          </label>
          <Select
            id="admin-user-role"
            value={role ?? ""}
            onChange={(event) => update({ role: event.target.value })}
            placeholder="All roles"
            options={[
              { value: "CUSTOMER", label: "Customers" },
              { value: "ADMIN", label: "Administrators" },
            ]}
          />
        </div>
        <div>
          <label htmlFor="admin-user-active" className="field-label">
            Status
          </label>
          <Select
            id="admin-user-active"
            value={activeRaw ?? ""}
            onChange={(event) => update({ is_active: event.target.value })}
            placeholder="All statuses"
            options={[
              { value: "true", label: "Active" },
              { value: "false", label: "Inactive" },
            ]}
          />
        </div>
        <div>
          <label htmlFor="admin-user-sort" className="field-label">
            Sort by
          </label>
          <Select
            id="admin-user-sort"
            value={sortRaw}
            onChange={(event) => update({ sort: event.target.value }, false)}
            options={sortOptions}
          />
        </div>
        {hasFilters ? (
          <div className="md:col-span-4">
            <Button variant="ghost" size="sm" onClick={clearFilters}>
              <FilterX aria-hidden="true" />
              Clear filters
            </Button>
          </div>
        ) : null}
      </section>

      {usersQuery.isLoading ? (
        <Skeleton className="h-96 rounded-2xl" />
      ) : usersQuery.isError ? (
        <ErrorState error={usersQuery.error} onRetry={() => void usersQuery.refetch()} />
      ) : usersQuery.data && usersQuery.data.items.length > 0 ? (
        <>
          <div className="surface overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full min-w-[820px] text-left text-sm">
                <caption className="sr-only">Users</caption>
                <thead className="border-b border-ink-200 bg-ink-50/80 text-xs uppercase tracking-wide text-ink-500">
                  <tr>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      User
                    </th>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Role
                    </th>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Phone
                    </th>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Status
                    </th>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Last sign-in
                    </th>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Joined
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-ink-100">
                  {usersQuery.data.items.map((user) => (
                    <tr key={user.id} className="transition hover:bg-ink-50/50">
                      <td className="px-4 py-3.5">
                        <div className="flex items-center gap-3">
                          <span className="grid size-9 shrink-0 place-items-center rounded-full bg-brand-100 text-xs font-bold text-brand-800">
                            {initials(user.full_name)}
                          </span>
                          <div className="min-w-0">
                            <p className="truncate font-medium text-ink-900">{user.full_name}</p>
                            <p className="truncate text-xs text-ink-500">{user.email}</p>
                          </div>
                        </div>
                      </td>
                      <td className="px-4 py-3.5">
                        <Badge tone={user.role === "ADMIN" ? "brand" : "neutral"}>
                          {user.role === "ADMIN" ? "Administrator" : "Customer"}
                        </Badge>
                      </td>
                      <td className="px-4 py-3.5 text-ink-600">{user.phone || "—"}</td>
                      <td className="px-4 py-3.5">
                        <Badge tone={user.is_active ? "green" : "red"}>
                          {user.is_active ? "Active" : "Inactive"}
                        </Badge>
                      </td>
                      <td className="whitespace-nowrap px-4 py-3.5 text-xs text-ink-600">
                        {user.last_login_at ? formatDateTime(user.last_login_at) : "Never"}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3.5 text-xs text-ink-600">
                        {formatDateTime(user.created_at)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
          <Pagination
            page={usersQuery.data.page}
            pages={usersQuery.data.pages}
            total={usersQuery.data.total}
            pageSize={usersQuery.data.page_size}
            onPageChange={(next) => update({ page: next }, false)}
          />
        </>
      ) : hasFilters ? (
        <EmptyState
          icon={FilterX}
          title="No users match those filters"
          description="Try a different role, status or search term."
          action={
            <Button variant="outline" onClick={clearFilters}>
              Clear filters
            </Button>
          }
        />
      ) : (
        <EmptyState
          icon={Users}
          title="No users yet"
          description="Registered customers and administrators will appear here."
        />
      )}
    </div>
  );
}
