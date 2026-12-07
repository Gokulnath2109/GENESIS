"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { useMutation } from "@tanstack/react-query";
import { KeyRound, Mail } from "lucide-react";
import { toast } from "sonner";
import {
  forgotPasswordSchema,
  resetPasswordSchema,
  type ForgotPasswordFormValues,
  type ResetPasswordFormValues,
} from "@/schemas";
import { authService } from "@/services/auth.service";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";

export default function ForgotPasswordPage() {
  const router = useRouter();
  const [step, setStep] = useState<"request" | "reset">("request");

  const requestForm = useForm<ForgotPasswordFormValues>({
    resolver: zodResolver(forgotPasswordSchema),
  });

  const resetForm = useForm<ResetPasswordFormValues>({
    resolver: zodResolver(resetPasswordSchema),
  });

  const requestMutation = useMutation({
    mutationFn: (values: ForgotPasswordFormValues) =>
      authService.forgotPassword(values),
    onSuccess: (res) => {
      toast.success(res.message);
      setStep("reset");
    },
    onError: (err: { message?: string }) => {
      toast.error(err?.message || "Unable to send reset request.");
    },
  });

  const resetMutation = useMutation({
    mutationFn: (values: ResetPasswordFormValues) =>
      authService.resetPassword({
        token: values.token,
        newPassword: values.newPassword,
      }),
    onSuccess: (res) => {
      toast.success(res.message);
      router.push("/login");
    },
    onError: (err: { message?: string }) => {
      toast.error(err?.message || "Password reset failed.");
    },
  });

  return (
    <Card>
      <CardHeader>
        <CardTitle>
          {step === "request" ? "Reset Your Password" : "Enter Reset Token"}
        </CardTitle>
        <CardDescription>
          {step === "request"
            ? "Request a password reset token for your GENESIS account."
            : "Provide the reset token and choose a new password."}
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {step === "request" ? (
          <form
            onSubmit={requestForm.handleSubmit((v) => requestMutation.mutate(v))}
            className="space-y-4"
          >
            <div>
              <label
                htmlFor="reset-email"
                className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300"
              >
                Email Address
              </label>
              <Input
                id="reset-email"
                type="email"
                placeholder="researcher@institution.edu"
                {...requestForm.register("email")}
              />
              {requestForm.formState.errors.email && (
                <p className="mt-1 text-xs text-rose-500">
                  {requestForm.formState.errors.email.message}
                </p>
              )}
            </div>
            <Button
              type="submit"
              className="w-full"
              disabled={requestMutation.isPending}
            >
              <Mail className="h-4 w-4" />
              {requestMutation.isPending ? "Sending..." : "Send Reset Token"}
            </Button>
          </form>
        ) : (
          <form
            onSubmit={resetForm.handleSubmit((v) => resetMutation.mutate(v))}
            className="space-y-3.5"
          >
            <div>
              <label
                htmlFor="token"
                className="mb-1 block text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300"
              >
                Reset Token
              </label>
              <Input id="token" placeholder="Paste reset token" {...resetForm.register("token")} />
              {resetForm.formState.errors.token && (
                <p className="mt-1 text-xs text-rose-500">
                  {resetForm.formState.errors.token.message}
                </p>
              )}
            </div>

            <div>
              <label
                htmlFor="newPassword"
                className="mb-1 block text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300"
              >
                New Password
              </label>
              <Input
                id="newPassword"
                type="password"
                {...resetForm.register("newPassword")}
              />
              {resetForm.formState.errors.newPassword && (
                <p className="mt-1 text-xs text-rose-500">
                  {resetForm.formState.errors.newPassword.message}
                </p>
              )}
            </div>

            <div>
              <label
                htmlFor="confirmResetPassword"
                className="mb-1 block text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300"
              >
                Confirm New Password
              </label>
              <Input
                id="confirmResetPassword"
                type="password"
                {...resetForm.register("confirmPassword")}
              />
              {resetForm.formState.errors.confirmPassword && (
                <p className="mt-1 text-xs text-rose-500">
                  {resetForm.formState.errors.confirmPassword.message}
                </p>
              )}
            </div>

            <Button
              type="submit"
              className="w-full"
              disabled={resetMutation.isPending}
            >
              <KeyRound className="h-4 w-4" />
              {resetMutation.isPending ? "Updating..." : "Update Password"}
            </Button>
          </form>
        )}

        <div className="flex items-center justify-between text-xs text-slate-500">
          <Link href="/login" className="text-sky-600 hover:underline dark:text-sky-400">
            Back to Sign In
          </Link>
          {step === "request" ? (
            <button
              type="button"
              onClick={() => setStep("reset")}
              className="text-slate-500 hover:underline"
            >
              Already have a token?
            </button>
          ) : (
            <button
              type="button"
              onClick={() => setStep("request")}
              className="text-slate-500 hover:underline"
            >
              Request new token
            </button>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
