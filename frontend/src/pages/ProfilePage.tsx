import { useNavigate } from "react-router-dom";
import {
  BadgeCheck,
  CalendarDays,
  KeyRound,
  LogOut,
  Mail,
  Phone,
  ShieldCheck,
  User,
} from "lucide-react";
import { toast } from "sonner";

import { useAuth } from "@/auth/AuthProvider";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { PageHeader } from "@/components/ui/page-header";
import { errorMessage } from "@/lib/api";
import { formatDateTime, initials } from "@/lib/format";

export function ProfilePage() {
  const { user, logout, isAdmin } = useAuth();
  const navigate = useNavigate();

  if (!user) return null;

  const handleLogout = async () => {
    try {
      await logout();
      navigate("/login", { replace: true });
    } catch (error) {
      toast.error(errorMessage(error));
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Account"
        title="Profile"
        description="Your account details and session security."
      />

      <div className="grid gap-6 lg:grid-cols-[minmax(0,1.5fr)_minmax(300px,1fr)]">
        <Card>
          <CardHeader>
            <CardTitle>Personal details</CardTitle>
            <Badge tone={isAdmin ? "brand" : "neutral"}>
              {isAdmin ? "Administrator" : "Customer"}
            </Badge>
          </CardHeader>
          <CardContent className="space-y-6">
            <div className="flex items-center gap-4">
              <span className="grid size-16 place-items-center rounded-2xl bg-brand-100 text-xl font-bold text-brand-800">
                {initials(user.full_name)}
              </span>
              <div>
                <p className="text-lg font-semibold text-ink-950">{user.full_name}</p>
                <p className="text-sm text-ink-500">{user.email}</p>
              </div>
            </div>

            <dl className="grid gap-4 sm:grid-cols-2">
              <div className="rounded-xl border border-ink-100 p-3">
                <dt className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-ink-500">
                  <User className="size-3.5" aria-hidden="true" /> Full name
                </dt>
                <dd className="mt-1 text-sm text-ink-900">{user.full_name}</dd>
              </div>
              <div className="rounded-xl border border-ink-100 p-3">
                <dt className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-ink-500">
                  <Mail className="size-3.5" aria-hidden="true" /> Email
                </dt>
                <dd className="mt-1 break-words text-sm text-ink-900">{user.email}</dd>
              </div>
              <div className="rounded-xl border border-ink-100 p-3">
                <dt className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-ink-500">
                  <Phone className="size-3.5" aria-hidden="true" /> Phone
                </dt>
                <dd className="mt-1 text-sm text-ink-900">{user.phone || "Not provided"}</dd>
              </div>
              <div className="rounded-xl border border-ink-100 p-3">
                <dt className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-ink-500">
                  <BadgeCheck className="size-3.5" aria-hidden="true" /> Account status
                </dt>
                <dd className="mt-1 text-sm text-ink-900">
                  {user.is_active ? "Active" : "Inactive"}
                </dd>
              </div>
            </dl>
          </CardContent>
        </Card>

        <div className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Session</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3 text-sm text-ink-600">
              <p className="flex items-center gap-2">
                <CalendarDays className="size-4 text-ink-400" aria-hidden="true" />
                Member since {formatDateTime(user.created_at)}
              </p>
              <p className="flex items-center gap-2">
                <KeyRound className="size-4 text-ink-400" aria-hidden="true" />
                Last sign-in{" "}
                {user.last_login_at ? formatDateTime(user.last_login_at) : "not recorded yet"}
              </p>
              <Button variant="outline" className="mt-2 w-full" onClick={handleLogout}>
                <LogOut aria-hidden="true" />
                Sign out
              </Button>
            </CardContent>
          </Card>

          <Alert tone="info" title="How your session stays safe">
            <p className="text-xs leading-relaxed">
              Access tokens are kept in memory and expire quickly. The rotating refresh token lives
              in an HttpOnly, SameSite cookie, so scripts cannot read it. Signing out revokes the
              token family server-side.
            </p>
          </Alert>

          <p className="flex items-start gap-2 px-1 text-xs leading-relaxed text-ink-500">
            <ShieldCheck className="mt-0.5 size-4 shrink-0 text-brand-600" aria-hidden="true" />
            Need a detail changed? Contact an administrator — profile edits are intentionally
            restricted in this release.
          </p>
        </div>
      </div>
    </div>
  );
}
