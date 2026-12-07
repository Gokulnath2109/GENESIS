"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { useMutation } from "@tanstack/react-query";
import { LogIn } from "lucide-react";
import { toast } from "sonner";
import { env } from "@/config/env";
import { loginSchema, type LoginFormValues } from "@/schemas";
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

export default function LoginPage() {
  const router = useRouter();
  const setSession = useAuthStore((s) => s.setSession);

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<LoginFormValues>({
    resolver: zodResolver(loginSchema),
  });

  const loginMutation = useMutation({
    mutationFn: (values: LoginFormValues) => authService.login(values),
    onSuccess: (session) => {
      setSession(session);
      toast.success(`Welcome back, ${session.user.fullName}`);
      router.push("/overview");
    },
    onError: (err: { message?: string }) => {
      toast.error(err?.message || "Authentication failed.");
    },
  });

  return (
    <Card>
      <CardHeader>
        <CardTitle>Sign In to Research Workspace</CardTitle>
        <CardDescription>
          Enter your institutional credentials to access GENESIS.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <form
          onSubmit={handleSubmit((values) => loginMutation.mutate(values))}
          className="space-y-4"
        >
          <div>
            <label
              htmlFor="email"
              className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300"
            >
              Email Address
            </label>
            <Input
              id="email"
              type="email"
              autoComplete="email"
              placeholder="researcher@institution.edu"
              {...register("email")}
            />
            {errors.email && (
              <p className="mt-1 text-xs text-rose-500">{errors.email.message}</p>
            )}
          </div>

          <div>
            <div className="mb-1.5 flex items-center justify-between">
              <label
                htmlFor="password"
                className="block text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300"
              >
                Password
              </label>
              <Link
                href="/forgot-password"
                className="text-xs text-sky-600 hover:underline dark:text-sky-400"
              >
                Forgot password?
              </Link>
            </div>
            <Input
              id="password"
              type="password"
              autoComplete="current-password"
              placeholder="••••••••"
              {...register("password")}
            />
            {errors.password && (
              <p className="mt-1 text-xs text-rose-500">{errors.password.message}</p>
            )}
          </div>

          <Button
            type="submit"
            className="w-full"
            disabled={loginMutation.isPending}
          >
            <LogIn className="h-4 w-4" />
            {loginMutation.isPending ? "Signing In..." : "Sign In"}
          </Button>
        </form>

        {env.enableMockMode && (
          <Button
            type="button"
            variant="outline"
            className="w-full"
            disabled={loginMutation.isPending}
            onClick={() =>
              loginMutation.mutate({
                email: "dr.elena.vance@genesis-coe.edu",
                password: "DevMockPassword1",
              })
            }
          >
            Continue with Dev Mock Researcher
          </Button>
        )}

        <p className="text-center text-xs text-slate-500 dark:text-slate-400">
          Need a researcher account?{" "}
          <Link
            href="/register"
            className="font-medium text-sky-600 hover:underline dark:text-sky-400"
          >
            Register
          </Link>
        </p>
      </CardContent>
    </Card>
  );
}
