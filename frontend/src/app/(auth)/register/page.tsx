"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { useMutation } from "@tanstack/react-query";
import { UserPlus } from "lucide-react";
import { toast } from "sonner";
import { registerSchema, type RegisterFormValues } from "@/schemas";
import { authService } from "@/services/auth.service";
import { useAuthStore } from "@/stores/auth-store";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";

export default function RegisterPage() {
  const router = useRouter();
  const setSession = useAuthStore((s) => s.setSession);

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<RegisterFormValues>({
    resolver: zodResolver(registerSchema),
  });

  const registerMutation = useMutation({
    mutationFn: (values: RegisterFormValues) =>
      authService.register({
        fullName: values.fullName,
        email: values.email,
        institution: values.institution,
        password: values.password,
      }),
    onSuccess: (session) => {
      setSession(session);
      toast.success("Researcher account registered.");
      router.push("/overview");
    },
    onError: (err: { message?: string }) => {
      toast.error(err?.message || "Registration failed.");
    },
  });

  return (
    <Card>
      <CardHeader>
        <CardTitle>Create Researcher Account</CardTitle>
        <CardDescription>
          Register for access to the PROJECT GENESIS laboratory workspace.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <form
          onSubmit={handleSubmit((values) => registerMutation.mutate(values))}
          className="space-y-3.5"
        >
          <div>
            <label
              htmlFor="fullName"
              className="mb-1 block text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300"
            >
              Full Name *
            </label>
            <Input id="fullName" placeholder="Dr. Elena Vance" {...register("fullName")} />
            {errors.fullName && (
              <p className="mt-1 text-xs text-rose-500">{errors.fullName.message}</p>
            )}
          </div>

          <div>
            <label
              htmlFor="email"
              className="mb-1 block text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300"
            >
              Institutional Email *
            </label>
            <Input
              id="email"
              type="email"
              placeholder="researcher@institution.edu"
              {...register("email")}
            />
            {errors.email && (
              <p className="mt-1 text-xs text-rose-500">{errors.email.message}</p>
            )}
          </div>

          <div>
            <label
              htmlFor="institution"
              className="mb-1 block text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300"
            >
              Institution / Lab
            </label>
            <Input
              id="institution"
              placeholder="Centre of Excellence for Autonomous Discovery"
              {...register("institution")}
            />
          </div>

          <div>
            <label
              htmlFor="password"
              className="mb-1 block text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300"
            >
              Password *
            </label>
            <Input
              id="password"
              type="password"
              placeholder="Min 8 chars, 1 uppercase, 1 number"
              {...register("password")}
            />
            {errors.password && (
              <p className="mt-1 text-xs text-rose-500">{errors.password.message}</p>
            )}
          </div>

          <div>
            <label
              htmlFor="confirmPassword"
              className="mb-1 block text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300"
            >
              Confirm Password *
            </label>
            <Input
              id="confirmPassword"
              type="password"
              placeholder="Repeat password"
              {...register("confirmPassword")}
            />
            {errors.confirmPassword && (
              <p className="mt-1 text-xs text-rose-500">
                {errors.confirmPassword.message}
              </p>
            )}
          </div>

          <Button
            type="submit"
            className="w-full"
            disabled={registerMutation.isPending}
          >
            <UserPlus className="h-4 w-4" />
            {registerMutation.isPending ? "Creating Account..." : "Register"}
          </Button>
        </form>

        <p className="text-center text-xs text-slate-500 dark:text-slate-400">
          Already registered?{" "}
          <Link
            href="/login"
            className="font-medium text-sky-600 hover:underline dark:text-sky-400"
          >
            Sign In
          </Link>
        </p>
      </CardContent>
    </Card>
  );
}
