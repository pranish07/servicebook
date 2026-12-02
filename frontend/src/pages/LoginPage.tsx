import { zodResolver } from "@hookform/resolvers/zod";
import { Eye, EyeOff, KeyRound, LogIn } from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { z } from "zod";

import { AuthLayout } from "@/components/auth-layout";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Spinner } from "@/components/ui/spinner";
import { errorMessage, ApiError } from "@/lib/api";
import { safeNextPath } from "@/lib/navigation";
import { homeForRole, useAuth } from "@/auth/AuthProvider";

const loginSchema = z.object({
  email: z.string().trim().min(1, "Enter your email.").email("Enter a valid email address."),
  password: z.string().min(1, "Enter your password."),
});

type LoginForm = z.infer<typeof loginSchema>;

interface DemoAccount {
  label: string;
  email: string;
  password: string;
}

const demoAccounts: DemoAccount[] = [
  { label: "Customer demo", email: "customer@servicebook.app", password: "CustomerService" },
  { label: "Admin demo", email: "admin@servicebook.app", password: "adminService" },
];

export function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const [showPassword, setShowPassword] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [retryAfter, setRetryAfter] = useState<number | null>(null);

  const form = useForm<LoginForm>({
    resolver: zodResolver(loginSchema),
    defaultValues: { email: "", password: "" },
  });

  const onSubmit = form.handleSubmit(async (values) => {
    setFormError(null);
    setRetryAfter(null);
    try {
      const user = await login(values);
      navigate(safeNextPath(searchParams.get("next"), homeForRole(user.role)), {
        replace: true,
      });
    } catch (error) {
      if (error instanceof ApiError && error.code === "ACCOUNT_LOCKED") {
        const seconds =
          error.retryAfter ??
          Number(error.details && (error.details as { retry_after?: number }).retry_after);
        setRetryAfter(Number.isFinite(seconds) ? seconds : null);
      }
      setFormError(errorMessage(error));
    }
  });

  const fillDemo = (account: DemoAccount) => {
    form.setValue("email", account.email, { shouldValidate: true });
    form.setValue("password", account.password, { shouldValidate: true });
    setFormError(null);
  };

  return (
    <AuthLayout
      title="Welcome back"
      subtitle="Sign in to manage appointments, track orders and keep your schedule in sync."
      footer={
        <p>
          New to ServiceBook?{" "}
          <Link to="/register" className="font-semibold text-brand-700 hover:underline">
            Create a customer account
          </Link>
        </p>
      }
    >
      <form onSubmit={onSubmit} noValidate className="space-y-4">
        {formError ? (
          <Alert tone="error" title="Sign-in failed">
            {formError}
            {retryAfter ? ` Try again in about ${Math.ceil(retryAfter / 60)} minute(s).` : null}
          </Alert>
        ) : null}

        <Field label="Email" htmlFor="email" required error={form.formState.errors.email?.message}>
          <Input
            id="email"
            type="email"
            autoComplete="email"
            placeholder="you@example.com"
            aria-invalid={Boolean(form.formState.errors.email)}
            {...form.register("email")}
          />
        </Field>

        <Field
          label="Password"
          htmlFor="password"
          required
          error={form.formState.errors.password?.message}
        >
          <div className="relative">
            <Input
              id="password"
              type={showPassword ? "text" : "password"}
              autoComplete="current-password"
              className="pr-11"
              aria-invalid={Boolean(form.formState.errors.password)}
              {...form.register("password")}
            />
            <button
              type="button"
              onClick={() => setShowPassword((value) => !value)}
              className="absolute right-1 top-1 grid size-8 place-items-center rounded-lg text-ink-500 hover:bg-ink-100"
              aria-label={showPassword ? "Hide password" : "Show password"}
            >
              {showPassword ? (
                <EyeOff className="size-4" aria-hidden="true" />
              ) : (
                <Eye className="size-4" aria-hidden="true" />
              )}
            </button>
          </div>
        </Field>

        <Button type="submit" size="lg" className="w-full" disabled={form.formState.isSubmitting}>
          {form.formState.isSubmitting ? (
            <Spinner />
          ) : (
            <LogIn className="size-4" aria-hidden="true" />
          )}
          Sign in
        </Button>
      </form>

      <div className="mt-6 rounded-xl border border-brand-200 bg-brand-50/70 p-4">
        <div className="flex items-center gap-2">
          <KeyRound className="size-4 text-brand-700" aria-hidden="true" />
          <p className="text-xs font-semibold uppercase tracking-wide text-brand-800">
            Demo accounts
          </p>
        </div>
        <p className="mt-1 text-xs text-ink-600">
          Click an account to fill in the email and password.
        </p>
        <div className="mt-3 grid gap-2 sm:grid-cols-2">
          {demoAccounts.map((account) => (
            <button
              key={account.email}
              type="button"
              onClick={() => fillDemo(account)}
              className="rounded-lg border border-ink-200 bg-white px-3 py-2 text-left transition hover:border-brand-400 hover:shadow-sm"
            >
              <span className="block text-xs font-semibold text-ink-800">{account.label}</span>
              <span className="mt-1 block break-all font-mono text-[11px] text-ink-600">
                {account.email}
              </span>
              <span className="block font-mono text-[11px] text-ink-600">
                pw: {account.password}
              </span>
            </button>
          ))}
        </div>
      </div>
    </AuthLayout>
  );
}
