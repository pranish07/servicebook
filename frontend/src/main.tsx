import { QueryClientProvider } from "@tanstack/react-query";
import { ReactQueryDevtools } from "@tanstack/react-query-devtools";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import { Toaster } from "sonner";

import { App } from "./App";
import { AuthProvider } from "./auth/AuthProvider";
import { ErrorBoundary } from "./components/error-boundary";
import "./index.css";
import { createQueryClient } from "./lib/queryClient";
import { RealtimeProvider } from "./realtime/RealtimeProvider";

const queryClient = createQueryClient();
const rootElement = document.getElementById("root");
if (!rootElement) throw new Error("Root element not found");

createRoot(rootElement).render(
  <StrictMode>
    <ErrorBoundary>
      <QueryClientProvider client={queryClient}>
        <BrowserRouter>
          <AuthProvider>
            <RealtimeProvider>
              <App />
              <Toaster
                position="top-right"
                richColors
                closeButton
                toastOptions={{ className: "font-sans" }}
              />
              {import.meta.env.DEV ? <ReactQueryDevtools initialIsOpen={false} /> : null}
            </RealtimeProvider>
          </AuthProvider>
        </BrowserRouter>
      </QueryClientProvider>
    </ErrorBoundary>
  </StrictMode>,
);
