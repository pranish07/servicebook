import { ArrowUpRight, Clock3, Users } from "lucide-react";
import { Link } from "react-router-dom";

import { formatDuration, formatMoney } from "@/lib/format";
import type { Service } from "@/types/api";
import { Badge } from "./ui/badge";

export function ServiceCard({ service }: { service: Service }) {
  return (
    <article className="group surface flex h-full flex-col p-5 transition hover:-translate-y-0.5 hover:shadow-lift">
      <div className="flex items-start justify-between gap-3">
        <Badge tone="brand">{service.category}</Badge>
        {!service.is_active ? <Badge tone="red">Inactive</Badge> : null}
      </div>
      <h3 className="mt-4 text-lg font-semibold tracking-tight text-ink-950">
        <Link
          to={`/services/${service.id}`}
          className="rounded focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500"
        >
          {service.name}
        </Link>
      </h3>
      <p className="mt-2 line-clamp-2 text-sm leading-relaxed text-ink-600">
        {service.description}
      </p>
      <dl className="mt-5 flex flex-wrap items-center gap-x-4 gap-y-2 text-xs text-ink-500">
        <div className="flex items-center gap-1.5">
          <Clock3 className="size-3.5" aria-hidden="true" />
          <dt className="sr-only">Duration</dt>
          <dd>{formatDuration(service.duration_minutes)}</dd>
        </div>
        <div className="flex items-center gap-1.5">
          <Users className="size-3.5" aria-hidden="true" />
          <dt className="sr-only">Capacity</dt>
          <dd>{service.capacity} at a time</dd>
        </div>
      </dl>
      <div className="mt-5 flex items-end justify-between border-t border-ink-100 pt-4">
        <p>
          <span className="sr-only">Price</span>
          <span className="text-lg font-semibold text-ink-950">{formatMoney(service.price)}</span>
          <span className="ml-1 text-xs text-ink-500">/ visit</span>
        </p>
        <Link
          to={`/services/${service.id}`}
          className="inline-flex items-center gap-1 text-sm font-semibold text-brand-700 hover:text-brand-900"
        >
          Book
          <ArrowUpRight className="size-4" aria-hidden="true" />
        </Link>
      </div>
    </article>
  );
}
