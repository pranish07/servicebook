import { useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

import { refreshSession } from "@/lib/api";
import { queryKeys } from "@/lib/queryKeys";
import { tokenStore } from "@/lib/token";
import { useAuth } from "@/auth/AuthProvider";

export type RealtimeStatus = "connecting" | "open" | "closed";

interface RealtimeContextValue {
  status: RealtimeStatus;
  lastEventAt: number | null;
}

const RealtimeContext = createContext<RealtimeContextValue>({
  status: "closed",
  lastEventAt: null,
});

interface ServerEvent {
  type?: string;
  payload?: Record<string, unknown>;
}

function websocketUrl(): string {
  const override = (import.meta.env.VITE_WS_BASE_URL ?? "").replace(/\/+$/, "");
  if (override) return `${override.replace(/^http/, "ws")}/api/v1/ws`;
  const apiBase = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/+$/, "");
  if (apiBase) {
    const origin = new URL(apiBase, window.location.origin);
    const protocol = origin.protocol === "https:" ? "wss:" : "ws:";
    return `${protocol}//${origin.host}/api/v1/ws`;
  }
  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  return `${protocol}//${window.location.host}/api/v1/ws`;
}

function tokenExpiry(token: string | null): number | null {
  if (!token) return null;
  const part = token.split(".")[1];
  if (!part) return null;
  try {
    const payload = JSON.parse(atob(part.replace(/-/g, "+").replace(/_/g, "/"))) as {
      exp?: number;
    };
    return typeof payload.exp === "number" ? payload.exp * 1000 : null;
  } catch {
    return null;
  }
}

export function RealtimeProvider({ children }: { children: ReactNode }) {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const [status, setStatus] = useState<RealtimeStatus>("closed");
  const [lastEventAt, setLastEventAt] = useState<number | null>(null);

  useEffect(() => {
    if (!user) {
      setStatus("closed");
      return;
    }

    let socket: WebSocket | null = null;
    let disposed = false;
    let reconnectTimer: number | undefined;
    let refreshTimer: number | undefined;
    let attempts = 0;

    const handleEvent = (event: ServerEvent) => {
      setLastEventAt(Date.now());
      if (event.type?.startsWith("booking.")) {
        void queryClient.invalidateQueries({ queryKey: queryKeys.bookings.all });
        void queryClient.invalidateQueries({ queryKey: queryKeys.admin.all });
        void queryClient.invalidateQueries({ queryKey: ["services", "availability"] });
      }
      if (event.type === "notification.created") {
        void queryClient.invalidateQueries({ queryKey: queryKeys.notifications.all });
        const title = typeof event.payload?.title === "string" ? event.payload.title : null;
        if (title && document.visibilityState === "visible") toast.info(title);
      }
    };

    const scheduleReconnect = () => {
      if (disposed) return;
      attempts += 1;
      const delay = Math.min(30_000, 1_000 * 2 ** Math.min(attempts, 5));
      setStatus("connecting");
      reconnectTimer = window.setTimeout(connect, delay);
    };

    function connect() {
      if (disposed) return;
      setStatus((current) => (current === "open" ? current : "connecting"));
      socket = new WebSocket(websocketUrl());

      socket.onopen = () => {
        attempts = 0;
        const token = tokenStore.get();
        if (!token) {
          socket?.close();
          return;
        }
        socket?.send(JSON.stringify({ type: "auth", token }));
        const expiry = tokenExpiry(token);
        if (expiry) {
          const delay = Math.max(5_000, expiry - Date.now() - 30_000);
          refreshTimer = window.setTimeout(() => {
            void refreshSession().then((session) => {
              if (session && !disposed) {
                socket?.close();
                connect();
              }
            });
          }, delay);
        }
      };

      socket.onmessage = (message) => {
        let parsed: unknown;
        try {
          parsed = JSON.parse(String(message.data));
        } catch {
          return;
        }
        if (typeof parsed !== "object" || parsed === null) return;
        const event = parsed as ServerEvent & { type: string };
        if (event.type === "ready") {
          setStatus("open");
          return;
        }
        if (event.type === "ping") {
          socket?.send(JSON.stringify({ type: "pong" }));
          return;
        }
        handleEvent(event);
      };

      socket.onerror = () => socket?.close();
      socket.onclose = (closeEvent) => {
        window.clearTimeout(refreshTimer);
        setStatus("closed");
        socket = null;
        if (disposed) return;
        if (closeEvent.code === 4401) {
          void refreshSession().then((session) => {
            if (session && !disposed) connect();
          });
          return;
        }
        scheduleReconnect();
      };
    }

    connect();
    const onOnline = () => {
      if (!socket || socket.readyState > WebSocket.OPEN) {
        window.clearTimeout(reconnectTimer);
        connect();
      }
    };
    window.addEventListener("online", onOnline);
    return () => {
      disposed = true;
      window.clearTimeout(reconnectTimer);
      window.clearTimeout(refreshTimer);
      window.removeEventListener("online", onOnline);
      socket?.close();
    };
  }, [user, queryClient]);

  const value = useMemo(() => ({ status, lastEventAt }), [status, lastEventAt]);
  return <RealtimeContext.Provider value={value}>{children}</RealtimeContext.Provider>;
}

export function useRealtime(): RealtimeContextValue {
  return useContext(RealtimeContext);
}
