import { CalendarCheck2, Clock3, ShieldCheck } from "lucide-react";
import type { ReactNode } from "react";
import { Link } from "react-router-dom";

import { Logo } from "./logo";

const highlights = [
  {
    icon: CalendarCheck2,
    title: "Real availability",
    body: "Slots respect opening hours, lead time and live capacity.",
  },
  {
    icon: Clock3,
    title: "Kathmandu time",
    body: "Every appointment is scheduled in Asia/Kathmandu.",
  },
  {
    icon: ShieldCheck,
    title: "Safe by default",
    body: "Short-lived tokens, rotating sessions and server-side rules.",
  },
];

export function AuthLayout({
  title,
  subtitle,
  children,
  footer,
}: {
  title: string;
  subtitle: string;
  children: ReactNode;
  footer: ReactNode;
}) {
  return (
    <div className="grid min-h-dvh lg:grid-cols-[1.05fr_1fr]">
      <div className="flex flex-col px-6 py-8 sm:px-10 lg:px-14">
        <Logo />
        <div className="mx-auto flex w-full max-w-md flex-1 flex-col justify-center py-10">
          <h1 className="text-3xl font-semibold tracking-tight text-ink-950">{title}</h1>
          <p className="mt-2 text-sm leading-relaxed text-ink-600">{subtitle}</p>
          <div className="mt-8">{children}</div>
          <div className="mt-6 text-sm text-ink-600">{footer}</div>
        </div>
        <p className="text-xs text-ink-400">
          <Link to="/" className="hover:text-ink-600">
            ServiceBook
          </Link>{" "}
          · Service booking, without the back-and-forth.
        </p>
      </div>

      <aside className="relative hidden overflow-hidden bg-brand-950 p-12 text-brand-50 lg:flex lg:flex-col lg:justify-between">
        <div
          className="pointer-events-none absolute -right-24 -top-24 size-96 rounded-full border border-white/10"
          aria-hidden="true"
        />
        <div
          className="pointer-events-none absolute -bottom-32 -left-16 size-[28rem] rounded-full border border-white/10"
          aria-hidden="true"
        />
        <div className="relative">
          <p className="text-xs font-semibold uppercase tracking-[0.22em] text-brand-300">
            ServiceBook
          </p>
          <p className="mt-6 max-w-md font-display text-4xl leading-tight text-white">
            Every appointment accounted for.
          </p>
          <p className="mt-4 max-w-sm text-sm leading-relaxed text-brand-100/80">
            A booking workspace for home services: transparent availability, honest capacity and a
            clear status history for every order.
          </p>
        </div>
        <ul className="relative mt-12 space-y-5">
          {highlights.map((item) => (
            <li key={item.title} className="flex gap-3">
              <span className="grid size-9 shrink-0 place-items-center rounded-xl bg-white/10 text-brand-200">
                <item.icon className="size-4" aria-hidden="true" />
              </span>
              <span>
                <span className="block text-sm font-semibold text-white">{item.title}</span>
                <span className="mt-0.5 block text-xs leading-relaxed text-brand-100/70">
                  {item.body}
                </span>
              </span>
            </li>
          ))}
        </ul>
      </aside>
    </div>
  );
}
