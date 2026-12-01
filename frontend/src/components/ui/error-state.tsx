import { AlertTriangle, RotateCcw } from "lucide-react";

import { errorMessage, ApiError } from "@/lib/api";
import { Button } from "./button";

interface ErrorStateProps {
  error: unknown;
  onRetry?: () => void;
  title?: string;
}

export function ErrorState({ error, onRetry, title = "We could not load this" }: ErrorStateProps) {
  const requestId = error instanceof ApiError ? error.requestId : null;
  return (
    <div
      className="flex flex-col items-center justify-center rounded-2xl border border-red-200 bg-red-50/60 px-6 py-12 text-center"
      role="alert"
    >
      <span className="mb-4 grid size-12 place-items-center rounded-2xl bg-red-100 text-red-600">
        <AlertTriangle className="size-6" aria-hidden="true" />
      </span>
      <h3 className="text-base font-semibold text-red-900">{title}</h3>
      <p className="mt-1.5 max-w-md text-sm text-red-700">{errorMessage(error)}</p>
      {requestId ? (
        <p className="mt-3 font-mono text-xs text-red-600/80">Request ID: {requestId}</p>
      ) : null}
      {onRetry ? (
        <Button variant="outline" className="mt-5 border-red-300 text-red-800" onClick={onRetry}>
          <RotateCcw aria-hidden="true" />
          Try again
        </Button>
      ) : null}
    </div>
  );
}
