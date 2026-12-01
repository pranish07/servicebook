import { LogoMark } from "./logo";
import { Spinner } from "./ui/spinner";

export function FullPageLoader({ label = "Loading…" }: { label?: string }) {
  return (
    <div
      className="grid min-h-dvh place-items-center bg-ink-50 px-6"
      role="status"
      aria-live="polite"
    >
      <div className="flex flex-col items-center gap-4 text-center">
        <LogoMark className="size-12" />
        <div className="flex items-center gap-2 text-sm font-medium text-ink-600">
          <Spinner />
          {label}
        </div>
      </div>
    </div>
  );
}
