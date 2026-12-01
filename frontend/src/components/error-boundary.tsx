import { Component, type ErrorInfo, type ReactNode } from "react";

import { Button } from "./ui/button";
import { EmptyState } from "./ui/empty-state";

interface ErrorBoundaryState {
  error: Error | null;
}

export class ErrorBoundary extends Component<{ children: ReactNode }, ErrorBoundaryState> {
  override state: ErrorBoundaryState = { error: null };

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return { error };
  }

  override componentDidCatch(error: Error, info: ErrorInfo): void {
    console.error("Unhandled UI error", error, info.componentStack);
  }

  override render(): ReactNode {
    if (this.state.error) {
      return (
        <div className="grid min-h-dvh place-items-center bg-ink-50 px-6">
          <div className="w-full max-w-xl">
            <EmptyState
              title="Something went wrong"
              description="The page hit an unexpected error. Reloading usually fixes it; if not, contact support."
              action={<Button onClick={() => window.location.reload()}>Reload the page</Button>}
            />
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}
