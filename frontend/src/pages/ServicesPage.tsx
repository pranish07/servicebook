import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { FilterX, Search, SlidersHorizontal } from "lucide-react";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import { useSearchParams } from "react-router-dom";

import { ServiceCard } from "@/components/service-card";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorState } from "@/components/ui/error-state";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { PageHeader } from "@/components/ui/page-header";
import { Pagination } from "@/components/ui/pagination";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { servicesApi } from "@/lib/api";
import { firstParam, intParam, withFilters } from "@/lib/filters";
import { queryKeys } from "@/lib/queryKeys";
import { useDebouncedValue } from "@/lib/useDebouncedValue";
import type { ServiceListParams } from "@/types/api";

const PAGE_SIZE = 12;

const sortOptions = [
  { value: "name:asc", label: "Name A–Z" },
  { value: "name:desc", label: "Name Z–A" },
  { value: "price:asc", label: "Price low to high" },
  { value: "price:desc", label: "Price high to low" },
  { value: "duration_minutes:asc", label: "Shortest first" },
  { value: "created_at:desc", label: "Newest first" },
];

function ServicesGridSkeleton() {
  return (
    <div
      className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3"
      aria-busy="true"
      aria-label="Loading services"
    >
      {Array.from({ length: 6 }, (_, index) => (
        <div key={index} className="surface space-y-4 p-5">
          <Skeleton className="h-5 w-24" />
          <Skeleton className="h-6 w-3/4" />
          <Skeleton className="h-4 w-full" />
          <Skeleton className="h-4 w-5/6" />
          <Skeleton className="h-10 w-full" />
        </div>
      ))}
    </div>
  );
}

export function ServicesPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const q = firstParam(searchParams, "q");
  const category = firstParam(searchParams, "category");
  const minPrice = firstParam(searchParams, "min_price");
  const maxPrice = firstParam(searchParams, "max_price");
  const sortBy = (firstParam(searchParams, "sort_by") || "name") as ServiceListParams["sort_by"];
  const sortOrder = (firstParam(searchParams, "sort_order") ||
    "asc") as ServiceListParams["sort_order"];
  const page = intParam(searchParams, "page");

  const [search, setSearch] = useState(q);
  const [priceMin, setPriceMin] = useState(minPrice);
  const [priceMax, setPriceMax] = useState(maxPrice);
  const [showFilters, setShowFilters] = useState(Boolean(minPrice || maxPrice));
  const debouncedSearch = useDebouncedValue(search, 350);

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
    setPriceMin(minPrice);
    setPriceMax(maxPrice);
  }, [minPrice, maxPrice]);

  useEffect(() => {
    if (debouncedSearch.trim() !== q) update({ q: debouncedSearch.trim() });
  }, [debouncedSearch, q, update]);

  const params: ServiceListParams = {
    page,
    page_size: PAGE_SIZE,
    q: q || undefined,
    category: category || undefined,
    min_price: minPrice || undefined,
    max_price: maxPrice || undefined,
    sort_by: sortBy,
    sort_order: sortOrder,
  };

  const servicesQuery = useQuery({
    queryKey: queryKeys.services.list(params),
    queryFn: () => servicesApi.list(params),
    placeholderData: keepPreviousData,
  });

  const categoriesQuery = useQuery({
    queryKey: queryKeys.services.categories(),
    queryFn: () => servicesApi.categories(),
    staleTime: 60_000,
  });

  const applyPrice = (event: FormEvent) => {
    event.preventDefault();
    update({ min_price: priceMin, max_price: priceMax });
  };

  const hasFilters = Boolean(q || category || minPrice || maxPrice);
  const clearFilters = () => {
    setSearch("");
    setPriceMin("");
    setPriceMax("");
    setSearchParams(new URLSearchParams(), { replace: true });
  };

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Catalogue"
        title="Book a service"
        description="Browse trusted services, compare durations and reserve a slot that fits your day. Availability is live."
        actions={
          <Button
            variant="outline"
            onClick={() => setShowFilters((value) => !value)}
            aria-expanded={showFilters}
            aria-controls="service-filters"
          >
            <SlidersHorizontal aria-hidden="true" />
            Filters
          </Button>
        }
      />

      <section className="surface p-4" aria-label="Service filters">
        <div className="grid gap-3 md:grid-cols-[minmax(0,1fr)_220px_220px]">
          <Field label="Search" htmlFor="service-search">
            <div className="relative">
              <Search
                className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-ink-400"
                aria-hidden="true"
              />
              <Input
                id="service-search"
                value={search}
                onChange={(event) => setSearch(event.target.value)}
                placeholder="Search by name or description"
                className="pl-9"
              />
            </div>
          </Field>
          <Field label="Category" htmlFor="service-category">
            <Select
              id="service-category"
              value={category}
              onChange={(event) => update({ category: event.target.value })}
              placeholder="All categories"
              options={(categoriesQuery.data ?? []).map((item) => ({ value: item, label: item }))}
            />
          </Field>
          <Field label="Sort by" htmlFor="service-sort">
            <Select
              id="service-sort"
              value={`${sortBy}:${sortOrder}`}
              onChange={(event) => {
                const [nextSortBy, nextSortOrder] = event.target.value.split(":");
                update({ sort_by: nextSortBy, sort_order: nextSortOrder }, false);
              }}
              options={sortOptions}
            />
          </Field>
        </div>

        {showFilters ? (
          <form
            id="service-filters"
            onSubmit={applyPrice}
            className="mt-4 flex flex-wrap items-end gap-3 border-t border-ink-100 pt-4"
          >
            <Field label="Min price (NPR)" htmlFor="min-price" className="w-36">
              <Input
                id="min-price"
                inputMode="decimal"
                value={priceMin}
                onChange={(event) => setPriceMin(event.target.value)}
                placeholder="0"
              />
            </Field>
            <Field label="Max price (NPR)" htmlFor="max-price" className="w-36">
              <Input
                id="max-price"
                inputMode="decimal"
                value={priceMax}
                onChange={(event) => setPriceMax(event.target.value)}
                placeholder="Any"
              />
            </Field>
            <Button type="submit" variant="secondary" size="md">
              Apply price
            </Button>
            {hasFilters ? (
              <Button type="button" variant="ghost" onClick={clearFilters}>
                <FilterX aria-hidden="true" />
                Clear all
              </Button>
            ) : null}
          </form>
        ) : null}
      </section>

      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm text-ink-500" aria-live="polite">
          {servicesQuery.data ? (
            <>
              <span className="font-semibold text-ink-900">{servicesQuery.data.total}</span> service
              {servicesQuery.data.total === 1 ? "" : "s"} found
            </>
          ) : (
            "Loading services…"
          )}
        </p>
        {hasFilters ? (
          <button
            type="button"
            onClick={clearFilters}
            className="rounded text-xs font-semibold text-brand-700 hover:underline"
          >
            Clear filters
          </button>
        ) : null}
      </div>

      {servicesQuery.isLoading ? (
        <ServicesGridSkeleton />
      ) : servicesQuery.isError ? (
        <ErrorState error={servicesQuery.error} onRetry={() => void servicesQuery.refetch()} />
      ) : servicesQuery.data && servicesQuery.data.items.length > 0 ? (
        <>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {servicesQuery.data.items.map((service) => (
              <ServiceCard key={service.id} service={service} />
            ))}
          </div>
          <Pagination
            page={servicesQuery.data.page}
            pages={servicesQuery.data.pages}
            total={servicesQuery.data.total}
            pageSize={servicesQuery.data.page_size}
            onPageChange={(next) => update({ page: next }, false)}
          />
        </>
      ) : (
        <EmptyState
          title="No services match those filters"
          description="Try a different category, widen the price range or clear the search."
          action={
            <Button variant="outline" onClick={clearFilters}>
              <FilterX aria-hidden="true" />
              Reset filters
            </Button>
          }
        />
      )}
    </div>
  );
}
