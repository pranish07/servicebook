import { Compass } from "lucide-react";
import { Link } from "react-router-dom";

import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { useAuth } from "@/auth/AuthProvider";
import { homeForRole } from "@/auth/AuthProvider";

export function NotFoundPage() {
  const { user, status } = useAuth();
  const target = status === "authenticated" ? homeForRole(user?.role) : "/login";
  return (
    <div className="grid min-h-dvh place-items-center bg-ink-50 px-6">
      <div className="w-full max-w-xl">
        <EmptyState
          icon={Compass}
          title="This page wandered off"
          description="The page you are looking for does not exist, or you may not have permission to see it."
          action={
            <Button asChild>
              <Link to={target}>
                {status === "authenticated" ? "Back to my workspace" : "Sign in"}
              </Link>
            </Button>
          }
        />
      </div>
    </div>
  );
}
