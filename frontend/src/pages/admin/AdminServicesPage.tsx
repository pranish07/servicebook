import { zodResolver } from "@hookform/resolvers/zod";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FilterX, Pencil, Plus, Search, Trash2, Wrench } from "lucide-react";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import { useForm } from "react-hook-form";
import { useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { z } from "zod";

import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorState } from "@/components/ui/error-state";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { PageHeader } from "@/components/ui/page-header";
import { Pagination } from "@/components/ui/pagination";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { Spinner } from "@/components/ui/spinner";
import { Switch } from "@/components/ui/switch";
import { Textarea } from "@/components/ui/textarea";
import { ApiError, errorMessage, servicesApi } from "@/lib/api";
import { boolParam, firstParam, intParam, withFilters } from "@/lib/filters";
import { formatClockTime, formatMoney } from "@/lib/format";
import { queryKeys } from "@/lib/queryKeys";
import { useDebouncedValue } from "@/lib/useDebouncedValue";
import type { Service, ServiceCreate } from "@/types/api";

const PAGE_SIZE = 12;

const weekdayLabels: Record<number, string> = {
  1: "Mon",
  2: "Tue",
  3: "Wed",
  4: "Thu",
  5: "Fri",
  6: "Sat",
  7: "Sun",
};

function toMinutes(value: string): number {
  const [hours, minutes] = value.split(":").map(Number);
  return (hours ?? 0) * 60 + (minutes ?? 0);
}

const serviceSchema = z
  .object({
    name: z.string().trim().min(2, "At least 2 characters.").max(200, "Keep it under 200."),
    description: z
      .string()
      .trim()
      .min(10, "Describe the service in at least 10 characters.")
      .max(5000, "Keep it under 5000 characters."),
    category: z.string().trim().min(2, "At least 2 characters.").max(80, "Keep it under 80."),
    price: z
      .string()
      .trim()
      .regex(/^\d{1,8}(\.\d{1,2})?$/, "Use a positive amount with up to 2 decimals."),
    duration_minutes: z
      .number({ invalid_type_error: "Enter minutes." })
      .int("Whole minutes only.")
      .min(5, "Minimum 5 minutes.")
      .max(1440, "Maximum 1440 minutes."),
    slot_interval_minutes: z
      .number({ invalid_type_error: "Enter minutes." })
      .int("Whole minutes only.")
      .min(5, "Minimum 5 minutes.")
      .max(1440, "Maximum 1440 minutes."),
    capacity: z
      .number({ invalid_type_error: "Enter a capacity." })
      .int("Whole numbers only.")
      .min(1, "At least 1.")
      .max(1000, "Maximum 1000."),
    opening_time: z.string().min(1, "Opening time is required."),
    closing_time: z.string().min(1, "Closing time is required."),
    available_weekdays: z.array(z.number()).min(1, "Select at least one day."),
    is_active: z.boolean(),
  })
  .superRefine((values, context) => {
    if (!values.opening_time || !values.closing_time) return;
    const opening = toMinutes(values.opening_time);
    const closing = toMinutes(values.closing_time);
    if (closing <= opening) {
      context.addIssue({
        code: z.ZodIssueCode.custom,
        path: ["closing_time"],
        message: "Closing time must be after opening time.",
      });
      return;
    }
    if (values.duration_minutes > closing - opening) {
      context.addIssue({
        code: z.ZodIssueCode.custom,
        path: ["duration_minutes"],
        message: "Duration does not fit between opening and closing.",
      });
    }
  });

type ServiceForm = z.infer<typeof serviceSchema>;

function defaultsFor(service: Service | null): ServiceForm {
  if (!service) {
    return {
      name: "",
      description: "",
      category: "",
      price: "0.00",
      duration_minutes: 60,
      slot_interval_minutes: 30,
      capacity: 1,
      opening_time: "09:00",
      closing_time: "18:00",
      available_weekdays: [1, 2, 3, 4, 5, 6],
      is_active: true,
    };
  }
  return {
    name: service.name,
    description: service.description,
    category: service.category,
    price: service.price,
    duration_minutes: service.duration_minutes,
    slot_interval_minutes: service.slot_interval_minutes,
    capacity: service.capacity,
    opening_time: service.opening_time.slice(0, 5),
    closing_time: service.closing_time.slice(0, 5),
    available_weekdays: service.available_weekdays,
    is_active: service.is_active,
  };
}

export function AdminServicesPage() {
  const queryClient = useQueryClient();
  const [searchParams, setSearchParams] = useSearchParams();
  const q = firstParam(searchParams, "q");
  const activeFilter = boolParam(searchParams, "is_active");
  const page = intParam(searchParams, "page");
  const [search, setSearch] = useState(q);
  const debouncedSearch = useDebouncedValue(search, 350);

  const [dialogOpen, setDialogOpen] = useState(false);
  const [editing, setEditing] = useState<Service | null>(null);
  const [deleting, setDeleting] = useState<Service | null>(null);

  const update = useCallback(
    (changes: Record<string, string | number | boolean | undefined>, resetPage = true) => {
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

  const params = {
    page,
    page_size: PAGE_SIZE,
    q: q || undefined,
    is_active: activeFilter,
    sort_by: "created_at" as const,
    sort_order: "desc" as const,
  };

  const servicesQuery = useQuery({
    queryKey: queryKeys.services.list(params),
    queryFn: () => servicesApi.list(params),
    placeholderData: keepPreviousData,
  });

  const form = useForm<ServiceForm>({
    resolver: zodResolver(serviceSchema),
    defaultValues: defaultsFor(null),
  });

  const invalidate = () => {
    void queryClient.invalidateQueries({ queryKey: queryKeys.services.all });
    void queryClient.invalidateQueries({ queryKey: queryKeys.admin.stats() });
  };

  const saveMutation = useMutation({
    mutationFn: (values: ServiceForm) => {
      const payload: ServiceCreate = {
        ...values,
        price: values.price,
      };
      return editing ? servicesApi.update(editing.id, payload) : servicesApi.create(payload);
    },
    onSuccess: (service) => {
      toast.success(editing ? `${service.name} updated` : `${service.name} created`);
      invalidate();
      setDialogOpen(false);
      setEditing(null);
    },
    onError: (error) => toast.error(errorMessage(error)),
  });

  const deleteMutation = useMutation({
    mutationFn: (service: Service) => servicesApi.remove(service.id),
    onSuccess: () => {
      toast.success("Service deleted");
      invalidate();
      setDeleting(null);
    },
    onError: (error) => {
      if (error instanceof ApiError && error.status === 409) {
        toast.error("This service has bookings. Deactivate it instead of deleting.");
      } else {
        toast.error(errorMessage(error));
      }
    },
  });

  const toggleMutation = useMutation({
    mutationFn: (service: Service) =>
      servicesApi.update(service.id, { is_active: !service.is_active }),
    onSuccess: (service) => {
      toast.success(service.is_active ? "Service activated" : "Service deactivated");
      invalidate();
    },
    onError: (error) => toast.error(errorMessage(error)),
  });

  const openCreate = () => {
    setEditing(null);
    form.reset(defaultsFor(null));
    setDialogOpen(true);
  };

  const openEdit = (service: Service) => {
    setEditing(service);
    form.reset(defaultsFor(service));
    setDialogOpen(true);
  };

  const weekdays = form.watch("available_weekdays");

  const toggleWeekday = (day: number) => {
    const next = weekdays.includes(day)
      ? weekdays.filter((item) => item !== day)
      : [...weekdays, day].sort((a, b) => a - b);
    form.setValue("available_weekdays", next, { shouldValidate: true, shouldDirty: true });
  };

  const onSearchSubmit = (event: FormEvent) => {
    event.preventDefault();
    update({ q: search.trim() });
  };

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Administration"
        title="Service catalogue"
        description="Create services, tune capacity and opening hours, and deactivate anything that should stop taking bookings."
        actions={
          <Button onClick={openCreate}>
            <Plus aria-hidden="true" />
            New service
          </Button>
        }
      />

      <section className="surface flex flex-wrap items-end gap-3 p-4" aria-label="Service filters">
        <form onSubmit={onSearchSubmit} className="min-w-60 flex-1">
          <Field label="Search" htmlFor="admin-service-search">
            <div className="relative">
              <Search
                className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-ink-400"
                aria-hidden="true"
              />
              <Input
                id="admin-service-search"
                value={search}
                onChange={(event) => setSearch(event.target.value)}
                placeholder="Service name or category"
                className="pl-9"
              />
            </div>
          </Field>
        </form>
        <div className="w-44">
          <label htmlFor="admin-service-active" className="field-label">
            Status
          </label>
          <Select
            id="admin-service-active"
            value={activeFilter === undefined ? "" : String(activeFilter)}
            onChange={(event) => update({ is_active: event.target.value })}
            placeholder="All statuses"
            options={[
              { value: "true", label: "Active" },
              { value: "false", label: "Inactive" },
            ]}
          />
        </div>
        {q || activeFilter !== undefined ? (
          <Button variant="ghost" onClick={() => setSearchParams(new URLSearchParams())}>
            <FilterX aria-hidden="true" />
            Clear
          </Button>
        ) : null}
      </section>

      {servicesQuery.isLoading ? (
        <Skeleton className="h-96 rounded-2xl" />
      ) : servicesQuery.isError ? (
        <ErrorState error={servicesQuery.error} onRetry={() => void servicesQuery.refetch()} />
      ) : servicesQuery.data && servicesQuery.data.items.length > 0 ? (
        <>
          <div className="surface overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full min-w-[880px] text-left text-sm">
                <caption className="sr-only">Service catalogue</caption>
                <thead className="border-b border-ink-200 bg-ink-50/80 text-xs uppercase tracking-wide text-ink-500">
                  <tr>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Service
                    </th>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Schedule
                    </th>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Capacity
                    </th>
                    <th scope="col" className="px-4 py-3 text-right font-semibold">
                      Price
                    </th>
                    <th scope="col" className="px-4 py-3 font-semibold">
                      Status
                    </th>
                    <th scope="col" className="px-4 py-3 text-right font-semibold">
                      Actions
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-ink-100">
                  {servicesQuery.data.items.map((service) => (
                    <tr key={service.id} className="align-top transition hover:bg-ink-50/50">
                      <td className="max-w-72 px-4 py-4">
                        <p className="font-semibold text-ink-900">{service.name}</p>
                        <p className="mt-0.5 line-clamp-1 text-xs text-ink-500">
                          {service.category} · {service.duration_minutes} min · every{" "}
                          {service.slot_interval_minutes} min
                        </p>
                      </td>
                      <td className="px-4 py-4 text-xs text-ink-600">
                        <p>
                          {formatClockTime(service.opening_time)} –{" "}
                          {formatClockTime(service.closing_time)}
                        </p>
                        <p className="mt-1 flex flex-wrap gap-1">
                          {service.available_weekdays.map((day) => (
                            <span
                              key={day}
                              className="rounded bg-ink-100 px-1.5 py-0.5 text-[10px] font-medium text-ink-600"
                            >
                              {weekdayLabels[day]}
                            </span>
                          ))}
                        </p>
                      </td>
                      <td className="px-4 py-4 text-ink-700">{service.capacity}</td>
                      <td className="whitespace-nowrap px-4 py-4 text-right font-medium text-ink-900">
                        {formatMoney(service.price)}
                      </td>
                      <td className="px-4 py-4">
                        <Badge tone={service.is_active ? "green" : "red"}>
                          {service.is_active ? "Active" : "Inactive"}
                        </Badge>
                      </td>
                      <td className="px-4 py-4">
                        <div className="flex items-center justify-end gap-1">
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => openEdit(service)}
                            aria-label={`Edit ${service.name}`}
                          >
                            <Pencil aria-hidden="true" />
                            Edit
                          </Button>
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => toggleMutation.mutate(service)}
                            disabled={toggleMutation.isPending}
                          >
                            {service.is_active ? "Deactivate" : "Activate"}
                          </Button>
                          <Button
                            variant="ghost"
                            size="sm"
                            className="text-red-700 hover:bg-red-50"
                            onClick={() => setDeleting(service)}
                            aria-label={`Delete ${service.name}`}
                          >
                            <Trash2 aria-hidden="true" />
                          </Button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
          <Pagination
            page={servicesQuery.data.page}
            pages={servicesQuery.data.pages}
            total={servicesQuery.data.total}
            pageSize={servicesQuery.data.page_size}
            onPageChange={(next) => update({ page: next }, false)}
          />
        </>
      ) : q || activeFilter !== undefined ? (
        <EmptyState
          icon={FilterX}
          title="No services match those filters"
          description="Adjust the search or status filter."
          action={
            <Button variant="outline" onClick={() => setSearchParams(new URLSearchParams())}>
              Clear filters
            </Button>
          }
        />
      ) : (
        <EmptyState
          icon={Wrench}
          title="No services yet"
          description="Create the first service so customers can start booking."
          action={
            <Button onClick={openCreate}>
              <Plus aria-hidden="true" />
              Create a service
            </Button>
          }
        />
      )}

      <Dialog
        open={dialogOpen}
        onOpenChange={(open) => {
          setDialogOpen(open);
          if (!open) setEditing(null);
        }}
      >
        <DialogContent
          title={editing ? `Edit ${editing.name}` : "New service"}
          description="Opening hours use the business timezone (Asia/Kathmandu). Slots are generated on the chosen interval."
          className="max-w-2xl"
          footer={
            <>
              <Button variant="outline" onClick={() => setDialogOpen(false)}>
                Cancel
              </Button>
              <Button type="submit" form="service-form" disabled={saveMutation.isPending}>
                {saveMutation.isPending ? <Spinner /> : null}
                {editing ? "Save changes" : "Create service"}
              </Button>
            </>
          }
        >
          <form
            id="service-form"
            noValidate
            className="space-y-4"
            onSubmit={form.handleSubmit((values) => saveMutation.mutate(values))}
          >
            <div className="grid gap-4 sm:grid-cols-2">
              <Field
                label="Name"
                htmlFor="service-name"
                required
                error={form.formState.errors.name?.message}
              >
                <Input id="service-name" {...form.register("name")} />
              </Field>
              <Field
                label="Category"
                htmlFor="service-category"
                required
                error={form.formState.errors.category?.message}
              >
                <Input
                  id="service-category"
                  placeholder="Home Cleaning"
                  {...form.register("category")}
                />
              </Field>
            </div>

            <Field
              label="Description"
              htmlFor="service-description"
              required
              error={form.formState.errors.description?.message}
            >
              <Textarea id="service-description" rows={3} {...form.register("description")} />
            </Field>

            <div className="grid gap-4 sm:grid-cols-3">
              <Field
                label="Price (NPR)"
                htmlFor="service-price"
                required
                error={form.formState.errors.price?.message}
              >
                <Input id="service-price" inputMode="decimal" {...form.register("price")} />
              </Field>
              <Field
                label="Duration (min)"
                htmlFor="service-duration"
                required
                error={form.formState.errors.duration_minutes?.message}
              >
                <Input
                  id="service-duration"
                  type="number"
                  min={5}
                  max={1440}
                  {...form.register("duration_minutes", { valueAsNumber: true })}
                />
              </Field>
              <Field
                label="Slot interval (min)"
                htmlFor="service-interval"
                required
                error={form.formState.errors.slot_interval_minutes?.message}
              >
                <Input
                  id="service-interval"
                  type="number"
                  min={5}
                  max={1440}
                  {...form.register("slot_interval_minutes", { valueAsNumber: true })}
                />
              </Field>
            </div>

            <div className="grid gap-4 sm:grid-cols-3">
              <Field
                label="Capacity"
                htmlFor="service-capacity"
                required
                hint="Concurrent bookings"
                error={form.formState.errors.capacity?.message}
              >
                <Input
                  id="service-capacity"
                  type="number"
                  min={1}
                  max={1000}
                  {...form.register("capacity", { valueAsNumber: true })}
                />
              </Field>
              <Field
                label="Opens"
                htmlFor="service-opening"
                required
                error={form.formState.errors.opening_time?.message}
              >
                <Input id="service-opening" type="time" {...form.register("opening_time")} />
              </Field>
              <Field
                label="Closes"
                htmlFor="service-closing"
                required
                error={form.formState.errors.closing_time?.message}
              >
                <Input id="service-closing" type="time" {...form.register("closing_time")} />
              </Field>
            </div>

            <fieldset>
              <legend className="field-label">Available days</legend>
              <div className="flex flex-wrap gap-2">
                {Object.entries(weekdayLabels).map(([day, label]) => {
                  const numeric = Number(day);
                  const active = weekdays.includes(numeric);
                  return (
                    <button
                      key={day}
                      type="button"
                      aria-pressed={active}
                      onClick={() => toggleWeekday(numeric)}
                      className={`rounded-lg border px-3 py-1.5 text-xs font-semibold transition ${
                        active
                          ? "border-brand-700 bg-brand-700 text-white"
                          : "border-ink-300 bg-white text-ink-600 hover:border-ink-400"
                      }`}
                    >
                      {label}
                    </button>
                  );
                })}
              </div>
              {form.formState.errors.available_weekdays ? (
                <p className="field-error" role="alert">
                  {form.formState.errors.available_weekdays.message}
                </p>
              ) : null}
            </fieldset>

            <div className="flex items-center justify-between rounded-xl border border-ink-200 p-3">
              <div>
                <p className="text-sm font-medium text-ink-900">Accept new bookings</p>
                <p className="text-xs text-ink-500">
                  Deactivated services stay visible to administrators only.
                </p>
              </div>
              <Switch
                checked={form.watch("is_active")}
                onCheckedChange={(checked) =>
                  form.setValue("is_active", checked, { shouldDirty: true })
                }
                aria-label="Accept new bookings"
              />
            </div>

            {saveMutation.isError ? (
              <Alert
                tone="error"
                title={editing ? "Could not save changes" : "Could not create service"}
              >
                {errorMessage(saveMutation.error)}
              </Alert>
            ) : null}
          </form>
        </DialogContent>
      </Dialog>

      <Dialog open={Boolean(deleting)} onOpenChange={(open) => !open && setDeleting(null)}>
        <DialogContent
          title={`Delete ${deleting?.name ?? "service"}?`}
          description="Deleting is permanent. Services that already have bookings cannot be deleted — deactivate them instead."
          footer={
            <>
              <Button variant="outline" onClick={() => setDeleting(null)}>
                Keep service
              </Button>
              <Button
                variant="danger"
                disabled={deleteMutation.isPending}
                onClick={() => deleting && deleteMutation.mutate(deleting)}
              >
                {deleteMutation.isPending ? <Spinner /> : <Trash2 aria-hidden="true" />}
                Delete service
              </Button>
            </>
          }
        >
          <Alert tone="info">
            Inactive services keep their history and snapshots intact. Deleting is only allowed when
            no booking references the service.
          </Alert>
        </DialogContent>
      </Dialog>
    </div>
  );
}
