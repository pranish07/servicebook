import { AlertCircle, CheckCircle2, Info } from "lucide-react";
import type { ReactNode } from "react";

import { cn } from "@/lib/cn";

interface AlertProps {
  tone?: "info" | "success" | "error";
  title?: string;
  children: ReactNode;
  className?: string;
}

const tones = {
  info: "border-sky-200 bg-sky-50 text-sky-900",
  success: "border-emerald-200 bg-emerald-50 text-emerald-900",
  error: "border-red-200 bg-red-50 text-red-900",
};

const icons = { info: Info, success: CheckCircle2, error: AlertCircle };

export function Alert({ tone = "info", title, children, className }: AlertProps) {
  const Icon = icons[tone];
  return (
    <div
      className={cn("flex gap-3 rounded-xl border p-4 text-sm", tones[tone], className)}
      role="status"
    >
      <Icon className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
      <div className="min-w-0">
        {title ? <p className="font-semibold">{title}</p> : null}
        <div className={title ? "mt-1" : undefined}>{children}</div>
      </div>
    </div>
  );
}
