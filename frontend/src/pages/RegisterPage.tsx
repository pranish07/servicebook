import { zodResolver } from "@hookform/resolvers/zod";
import { UserPlus } from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useNavigate } from "react-router-dom";
import { z } from "zod";

import { AuthLayout } from "@/components/auth-layout";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Spinner } from "@/components/ui/spinner";
import { errorMessage } from "@/lib/api";
import { useAuth } from "@/auth/AuthProvider";

const registerSchema = z
  .object({
    full_name: z
      .string()
      .trim()
      .min(2, "Tell us your name (at least 2 characters).")
      .max(200, "Keep your name under 200 characters."),
    email: z.string().trim().min(1, "Enter your email.").email("Enter a valid email address."),
    phone: z
      .string()
      .trim()
      .max(32, "Phone number is too long.")
      .regex(/^[0-9+()\-\s]*$/, "Use digits, spaces and + ( ) - only.")
      .optional(),
    password: z
      .string()
      .min(10, "Use at least 10 characters.")
      .max(128, "Keep the password under 128 characters."),
    confirmPassword: z.string(),
  })
  .refine((values) => values.password === values.confirmPassword, {
    path: ["confirmPassword"],
    message: "Passwords do not match.",
  });

type RegisterForm = z.infer<typeof registerSchema>;

export function RegisterPage() {
  const { register: createAccount } = useAuth();
  const navigate = useNavigate();
  const [formError, setFormError] = useState<string | null>(null);

  const form = useForm<RegisterForm>({
    resolver: zodResolver(registerSchema),
    defaultValues: {
      full_name: "",
      email: "",
      phone: "",
      password: "",
      confirmPassword: "",
    },
  });

  const onSubmit = form.handleSubmit(async (values) => {
    setFormError(null);
    try {
      await createAccount({
        email: values.email,
        full_name: values.full_name,
        phone: values.phone?.trim() ? values.phone.trim() : null,
        password: values.password,
      });
      navigate("/services", { replace: true });
    } catch (error) {
      setFormError(errorMessage(error));
    }
  });

  return (
    <AuthLayout
      title="Create your account"
      subtitle="Book trusted home services in a few taps. Customer accounts are created instantly."
      footer={
        <p>
          Already have an account?{" "}
          <Link to="/login" className="font-semibold text-brand-700 hover:underline">
            Sign in instead
          </Link>
        </p>
      }
    >
      <form onSubmit={onSubmit} noValidate className="space-y-4">
        {formError ? (
          <Alert tone="error" title="Could not create your account">
            {formError}
          </Alert>
        ) : null}

        <Field
          label="Full name"
          htmlFor="full_name"
          required
          error={form.formState.errors.full_name?.message}
        >
          <Input
            id="full_name"
            autoComplete="name"
            placeholder="Asha Sharma"
            aria-invalid={Boolean(form.formState.errors.full_name)}
            {...form.register("full_name")}
          />
        </Field>

        <div className="grid gap-4 sm:grid-cols-2">
          <Field
            label="Email"
            htmlFor="email"
            required
            error={form.formState.errors.email?.message}
          >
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
            label="Phone"
            htmlFor="phone"
            hint="Optional, used for appointment contact."
            error={form.formState.errors.phone?.message}
          >
            <Input
              id="phone"
              type="tel"
              autoComplete="tel"
              placeholder="+977 98…"
              aria-invalid={Boolean(form.formState.errors.phone)}
              {...form.register("phone")}
            />
          </Field>
        </div>

        <Field
          label="Password"
          htmlFor="password"
          required
          hint="At least 10 characters."
          error={form.formState.errors.password?.message}
        >
          <Input
            id="password"
            type="password"
            autoComplete="new-password"
            aria-invalid={Boolean(form.formState.errors.password)}
            {...form.register("password")}
          />
        </Field>

        <Field
          label="Confirm password"
          htmlFor="confirmPassword"
          required
          error={form.formState.errors.confirmPassword?.message}
        >
          <Input
            id="confirmPassword"
            type="password"
            autoComplete="new-password"
            aria-invalid={Boolean(form.formState.errors.confirmPassword)}
            {...form.register("confirmPassword")}
          />
        </Field>

        <Button type="submit" size="lg" className="w-full" disabled={form.formState.isSubmitting}>
          {form.formState.isSubmitting ? (
            <Spinner />
          ) : (
            <UserPlus className="size-4" aria-hidden="true" />
          )}
          Create account
        </Button>
        <p className="text-center text-xs text-ink-500">
          By continuing you agree to keep appointments honest and cancel early when plans change.
        </p>
      </form>
    </AuthLayout>
  );
}
