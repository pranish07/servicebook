import { forwardRef, type InputHTMLAttributes } from "react";

import { cn } from "@/lib/cn";

export const Input = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement>>(
  ({ className, type = "text", ...props }, ref) => (
    <input
      ref={ref}
      type={type}
      className={cn(
        "h-10 w-full rounded-xl border border-ink-300 bg-white px-3 text-sm text-ink-900 shadow-sm transition placeholder:text-ink-400 focus:border-brand-500 disabled:cursor-not-allowed disabled:bg-ink-100 disabled:text-ink-500",
        className,
      )}
      {...props}
    />
  ),
);
Input.displayName = "Input";
