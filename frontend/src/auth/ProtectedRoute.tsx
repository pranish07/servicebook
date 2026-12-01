import type { ReactNode } from "react";
import { Navigate, useLocation } from "react-router-dom";

import { FullPageLoader } from "@/components/full-page-loader";
import { ForbiddenPage } from "@/pages/ForbiddenPage";
import type { UserRole } from "@/types/api";
import { homeForRole, useAuth } from "./AuthProvider";

interface ProtectedRouteProps {
  children: ReactNode;
  roles?: UserRole[];
}

export function ProtectedRoute({ children, roles }: ProtectedRouteProps) {
  const { status, user } = useAuth();
  const location = useLocation();

  if (status === "loading") return <FullPageLoader label="Restoring your session…" />;
  if (status === "anonymous" || !user) {
    const next = `${location.pathname}${location.search}`;
    return <Navigate to={`/login?next=${encodeURIComponent(next)}`} replace />;
  }
  if (roles && !roles.includes(user.role)) return <ForbiddenPage />;
  return <>{children}</>;
}

export function GuestRoute({ children }: { children: ReactNode }) {
  const { status, user } = useAuth();
  if (status === "loading") return <FullPageLoader label="Checking your session…" />;
  if (user) return <Navigate to={homeForRole(user.role)} replace />;
  return <>{children}</>;
}
