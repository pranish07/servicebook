import { ShieldAlert } from "lucide-react";
import { Link } from "react-router-dom";

import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { homeForRole, useAuth } from "@/auth/AuthProvider";

export function ForbiddenPage() {
  const { user } = useAuth();
  return (
    <div className="mx-auto max-w-2xl py-16">
      <EmptyState
        icon={ShieldAlert}
        title="You do not have access to this page"
        description="This area is restricted to administrators. If you believe this is a mistake, contact the ServiceBook team."
        action={
          <Button asChild>
            <Link to={homeForRole(user?.role)}>Go to my workspace</Link>
          </Button>
        }
      />
    </div>
  );
}
