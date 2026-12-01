import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft,
  CalendarDays,
  CheckCircle2,
  Clock3,
  Info,
  MapPin,
  ShieldCheck,
  Users,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { z } from "zod";

import { useAuth } from "@/auth/AuthProvider";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorState } from "@/components/ui/error-state";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { PageSkeleton } from "@/components/ui/skeleton";
import { Spinner } from "@/components/ui/spinner";
import { Textarea } from "@/components/ui/textarea";
import { ApiError, bookingsApi, errorMessage, servicesApi } from "@/lib/api";
import {
  addDaysToIsoDate,
  formatClockTime,
  formatDate,
  formatDuration,
  formatMoney,
  formatTime,
  todayInBusinessTimezone,
} from "@/lib/format";
import { firstParam, withFilters } from "@/lib/filters";
import { queryKeys } from "@/lib/queryKeys";
import type { AvailabilitySlot } from "@/types/api";

const bookingSchema = z.object({
  contact_name: z
    .string()
    .trim()
    .min(2, "Enter the name we should ask for.")
    .max(200, "Keep the name under 200 characters."),
  contact_phone: z
    .string()
    .trim()
    .min(7, "Enter a contact phone number.")
    .max(32, "Phone number is too long.")
    .regex(/^[0-9+()\-\s]{7,32}$/, "Use digits, spaces and + ( ) - only."),
  service_address: z.string().trim().max(500, "Keep the address under 500 characters.").optional(),
  notes: z.string().trim().max(2000, "Keep notes under 2000 characters.").optional(),
});

type BookingForm = z.infer<typeof bookingSchema>;

const reasonLabels: Record<string, string> = {
  PAST: "Time has passed",
  LEAD_TIME: "Too soon to book",
  FULL: "Fully booked",
  CLOSED_DAY: "Closed this day",
};

function defaultBookingDate(): string {
  return addDaysToIsoDate(todayInBusinessTimezone(), 1);
}

export function ServiceDetailPage() {
  const { serviceId = "" } = useParams();
  const { user } = useAuth();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [searchParams, setSearchParams] = useSearchParams();
  const today = todayInBusinessTimezone();
  const selectedDate = firstParam(searchParams, "date") || defaultBookingDate();
  const [selectedSlot, setSelectedSlot] = useState<AvailabilitySlot | null>(null);
  const idempotencyKey = useRef<string>(crypto.randomUUID());

  const serviceQuery = useQuery({
    queryKey: queryKeys.services.detail(serviceId),
    queryFn: () => servicesApi.get(serviceId),
    enabled: Boolean(serviceId),
  });

  const availabilityQuery = useQuery({
    queryKey: queryKeys.services.availability(serviceId, selectedDate),
    queryFn: () => servicesApi.availability(serviceId, selectedDate),
    enabled: Boolean(serviceId),
  });

  const form = useForm<BookingForm>({
    resolver: zodResolver(bookingSchema),
    defaultValues: {
      contact_name: user?.full_name ?? "",
      contact_phone: user?.phone ?? "",
      service_address: "",
      notes: "",
    },
  });

  useEffect(() => {
    setSelectedSlot(null);
  }, [selectedDate]);

  useEffect(() => {
    if (user) {
      form.reset({
        contact_name: user.full_name,
        contact_phone: user.phone ?? "",
        service_address: "",
        notes: "",
      });
    }
  }, [user, form]);

  const createMutation = useMutation({
    mutationFn: (values: BookingForm) => {
      if (!selectedSlot) throw new Error("Pick an available time first.");
      return bookingsApi.create(
        {
          service_id: serviceId,
          scheduled_start: selectedSlot.start,
          contact_name: values.contact_name,
          contact_phone: values.contact_phone,
          service_address: values.service_address?.trim() ? values.service_address.trim() : null,
          notes: values.notes?.trim() ? values.notes.trim() : null,
        },
        idempotencyKey.current,
      );
    },
    onSuccess: (booking) => {
      toast.success(`Booking ${booking.reference} created`);
      void queryClient.invalidateQueries({ queryKey: queryKeys.bookings.all });
      void queryClient.invalidateQueries({
        queryKey: queryKeys.services.availability(serviceId, selectedDate),
      });
      navigate(`/bookings/${booking.id}`);
    },
    onError: (error) => {
      if (
        error instanceof ApiError &&
        ["SLOT_UNAVAILABLE", "DUPLICATE_BOOKING"].includes(error.code)
      ) {
        setSelectedSlot(null);
        idempotencyKey.current = crypto.randomUUID();
        void availabilityQuery.refetch();
      }
      toast.error(errorMessage(error));
    },
  });

  if (serviceQuery.isLoading) return <PageSkeleton />;
  if (serviceQuery.isError) {
    return (
      <ErrorState
        error={serviceQuery.error}
        onRetry={() => void serviceQuery.refetch()}
        title="Could not load this service"
      />
    );
  }
  if (!serviceQuery.data) return <EmptyState title="Service not found" />;

  const service = serviceQuery.data;
  const availableSlots = availabilityQuery.data?.slots.filter((slot) => slot.available) ?? [];
  const closedDay =
    availabilityQuery.data?.slots.length === 0 ||
    availabilityQuery.data?.slots.every((slot) => slot.reason === "CLOSED_DAY");

  const setDate = (next: string) => {
    setSearchParams((previous) => withFilters(previous, { date: next }, { resetPage: false }), {
      replace: true,
    });
  };

  return (
    <div className="space-y-6">
      <Link
        to="/services"
        className="inline-flex items-center gap-1.5 rounded text-sm font-medium text-ink-600 hover:text-ink-900"
      >
        <ArrowLeft className="size-4" aria-hidden="true" />
        Back to services
      </Link>

      <div className="grid gap-6 lg:grid-cols-[minmax(0,1.55fr)_minmax(320px,1fr)]">
        <div className="space-y-6">
          <section className="surface overflow-hidden">
            <div className="bg-gradient-to-br from-brand-900 via-brand-800 to-brand-700 p-6 text-white sm:p-8">
              <p className="text-xs font-semibold uppercase tracking-[0.18em] text-brand-200">
                {service.category}
              </p>
              <h1 className="mt-2 font-display text-3xl leading-tight sm:text-4xl">
                {service.name}
              </h1>
              <p className="mt-3 max-w-2xl text-sm leading-relaxed text-brand-50/85">
                {service.description}
              </p>
              <div className="mt-5 flex flex-wrap gap-4 text-sm text-brand-50">
                <span className="inline-flex items-center gap-1.5">
                  <Clock3 className="size-4" aria-hidden="true" />
                  {formatDuration(service.duration_minutes)}
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <Users className="size-4" aria-hidden="true" />
                  {service.capacity} booking{service.capacity === 1 ? "" : "s"} at a time
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <CalendarDays className="size-4" aria-hidden="true" />
                  Opens {formatClockTime(service.opening_time)} –{" "}
                  {formatClockTime(service.closing_time)}
                </span>
              </div>
            </div>
            {!service.is_active ? (
              <div className="p-5">
                <Alert tone="error" title="This service is paused">
                  It is not accepting new bookings right now. Please choose another service.
                </Alert>
              </div>
            ) : null}
          </section>

          <Card>
            <CardHeader>
              <div>
                <CardTitle>Choose a slot</CardTitle>
                <p className="mt-1 text-sm text-ink-500">
                  Times are shown in Asia/Kathmandu. The list updates as bookings come in.
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <Button variant="outline" size="sm" onClick={() => setDate(today)}>
                  Today
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => setDate(addDaysToIsoDate(today, 1))}
                >
                  Tomorrow
                </Button>
                <Input
                  type="date"
                  value={selectedDate}
                  min={today}
                  onChange={(event) => event.target.value && setDate(event.target.value)}
                  className="h-9 w-40 text-xs"
                  aria-label="Appointment date"
                />
              </div>
            </CardHeader>
            <CardContent>
              {availabilityQuery.isLoading ? (
                <div className="grid grid-cols-2 gap-2 sm:grid-cols-4" aria-busy="true">
                  {Array.from({ length: 8 }, (_, index) => (
                    <div key={index} className="h-16 animate-pulse rounded-xl bg-ink-100" />
                  ))}
                </div>
              ) : availabilityQuery.isError ? (
                <ErrorState
                  error={availabilityQuery.error}
                  onRetry={() => void availabilityQuery.refetch()}
                  title="Availability is unavailable"
                />
              ) : closedDay ? (
                <Alert tone="info" title={`Closed on ${formatDate(`${selectedDate}T12:00:00Z`)}`}>
                  This service does not run on the selected day. Try another date.
                </Alert>
              ) : (
                <>
                  <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                    {availabilityQuery.data?.slots.map((slot) => {
                      const active = selectedSlot?.start === slot.start;
                      return (
                        <button
                          key={slot.start}
                          type="button"
                          disabled={!slot.available}
                          onClick={() => setSelectedSlot(slot)}
                          aria-pressed={active}
                          aria-label={`${formatTime(slot.start)}${slot.available ? `, ${slot.remaining} left` : `, unavailable: ${reasonLabels[slot.reason ?? ""] ?? slot.reason}`}`}
                          className={`rounded-xl border px-2 py-3 text-center transition ${
                            active
                              ? "border-brand-700 bg-brand-700 text-white shadow-sm"
                              : slot.available
                                ? "border-ink-200 bg-white text-ink-800 hover:border-brand-400 hover:text-brand-800"
                                : "cursor-not-allowed border-ink-100 bg-ink-50 text-ink-300"
                          }`}
                        >
                          <span className="block text-sm font-semibold">
                            {formatTime(slot.start)}
                          </span>
                          <span className="mt-0.5 block text-[10px] uppercase tracking-wide">
                            {slot.available
                              ? `${slot.remaining} left`
                              : (reasonLabels[slot.reason ?? ""] ?? "Unavailable")}
                          </span>
                        </button>
                      );
                    })}
                  </div>
                  <p className="mt-3 flex items-center gap-1.5 text-xs text-ink-500">
                    <Info className="size-3.5" aria-hidden="true" />
                    {availableSlots.length} slot{availableSlots.length === 1 ? "" : "s"} available
                    on {formatDate(`${selectedDate}T12:00:00Z`)}
                  </p>
                </>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <div>
                <CardTitle>Appointment details</CardTitle>
                <p className="mt-1 text-sm text-ink-500">
                  We share these details with the assigned professional.
                </p>
              </div>
            </CardHeader>
            <CardContent>
              <form
                id="booking-form"
                noValidate
                className="space-y-4"
                onSubmit={form.handleSubmit((values) => {
                  if (!selectedSlot) {
                    toast.error("Pick an available time first.");
                    return;
                  }
                  createMutation.mutate(values);
                })}
              >
                <div className="grid gap-4 sm:grid-cols-2">
                  <Field
                    label="Contact name"
                    htmlFor="contact_name"
                    required
                    error={form.formState.errors.contact_name?.message}
                  >
                    <Input
                      id="contact_name"
                      autoComplete="name"
                      aria-invalid={Boolean(form.formState.errors.contact_name)}
                      {...form.register("contact_name")}
                    />
                  </Field>
                  <Field
                    label="Contact phone"
                    htmlFor="contact_phone"
                    required
                    error={form.formState.errors.contact_phone?.message}
                  >
                    <Input
                      id="contact_phone"
                      type="tel"
                      autoComplete="tel"
                      placeholder="+977 98…"
                      aria-invalid={Boolean(form.formState.errors.contact_phone)}
                      {...form.register("contact_phone")}
                    />
                  </Field>
                </div>
                <Field
                  label="Service address"
                  htmlFor="service_address"
                  hint="Optional. Add a landmark or apartment number."
                  error={form.formState.errors.service_address?.message}
                >
                  <div className="relative">
                    <MapPin
                      className="pointer-events-none absolute left-3 top-3 size-4 text-ink-400"
                      aria-hidden="true"
                    />
                    <Input
                      id="service_address"
                      className="pl-9"
                      autoComplete="street-address"
                      {...form.register("service_address")}
                    />
                  </div>
                </Field>
                <Field
                  label="Notes for the team"
                  htmlFor="notes"
                  hint="Optional. Access instructions, pets, preferences."
                  error={form.formState.errors.notes?.message}
                >
                  <Textarea id="notes" rows={3} {...form.register("notes")} />
                </Field>
              </form>
            </CardContent>
          </Card>
        </div>

        <aside className="lg:sticky lg:top-24 lg:self-start">
          <Card className="overflow-hidden">
            <CardHeader>
              <CardTitle>Order summary</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <dl className="space-y-3 text-sm">
                <div className="flex justify-between gap-3">
                  <dt className="text-ink-500">Service</dt>
                  <dd className="text-right font-medium text-ink-900">{service.name}</dd>
                </div>
                <div className="flex justify-between gap-3">
                  <dt className="text-ink-500">Duration</dt>
                  <dd className="text-right font-medium text-ink-900">
                    {formatDuration(service.duration_minutes)}
                  </dd>
                </div>
                <div className="flex justify-between gap-3">
                  <dt className="text-ink-500">Date</dt>
                  <dd className="text-right font-medium text-ink-900">
                    {formatDate(`${selectedDate}T12:00:00Z`)}
                  </dd>
                </div>
                <div className="flex justify-between gap-3">
                  <dt className="text-ink-500">Time</dt>
                  <dd className="text-right font-medium text-ink-900">
                    {selectedSlot ? formatTime(selectedSlot.start) : "Not selected"}
                  </dd>
                </div>
              </dl>
              <div className="flex items-end justify-between border-t border-ink-100 pt-4">
                <span className="text-sm text-ink-500">Total</span>
                <span className="text-2xl font-semibold tracking-tight text-ink-950">
                  {formatMoney(service.price)}
                </span>
              </div>

              {selectedSlot ? (
                <Alert tone="success" title="Slot selected">
                  {formatTime(selectedSlot.start)}–{formatTime(selectedSlot.end)} ·{" "}
                  {selectedSlot.remaining} place{selectedSlot.remaining === 1 ? "" : "s"} left
                </Alert>
              ) : (
                <p className="rounded-xl bg-ink-50 px-3 py-2.5 text-xs text-ink-500">
                  Select a time above to continue. The booking is created as PENDING until an
                  administrator confirms it.
                </p>
              )}

              <Button
                type="submit"
                form="booking-form"
                size="lg"
                className="w-full"
                disabled={!selectedSlot || createMutation.isPending || !service.is_active}
              >
                {createMutation.isPending ? <Spinner /> : <CheckCircle2 aria-hidden="true" />}
                {selectedSlot ? "Request booking" : "Select a time"}
              </Button>

              <p className="flex items-start gap-1.5 text-[11px] leading-relaxed text-ink-500">
                <ShieldCheck className="mt-px size-3.5 shrink-0" aria-hidden="true" />
                Free cancellation before the start time while pending. Confirmed bookings can be
                cancelled up to the cancellation window.
              </p>
            </CardContent>
          </Card>
        </aside>
      </div>
    </div>
  );
}
