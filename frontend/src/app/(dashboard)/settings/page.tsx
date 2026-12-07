"use client";

import { useRouter } from "next/navigation";
import { useTheme } from "next-themes";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Activity, LogOut, RefreshCw, Save, ShieldCheck } from "lucide-react";
import { toast } from "sonner";
import { profileSettingsSchema, type ProfileSettingsFormValues } from "@/schemas";
import { authService } from "@/services/auth.service";
import { notificationService } from "@/services/notification.service";
import { userService } from "@/services/user.service";
import { useAuthStore } from "@/stores/auth-store";
import type { NotificationPreferences } from "@/types";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { formatDateTime } from "@/utils/format";

export default function SettingsPage() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const { theme, setTheme } = useTheme();
  const session = useAuthStore((s) => s.session);
  const updateUser = useAuthStore((s) => s.updateUser);
  const clearSession = useAuthStore((s) => s.clearSession);

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<ProfileSettingsFormValues>({
    resolver: zodResolver(profileSettingsSchema),
    defaultValues: {
      fullName: session?.user.fullName ?? "",
      institution: session?.user.institution ?? "",
    },
  });

  const { data: apiHealth, refetch: recheckHealth } = useQuery({
    queryKey: ["api-health"],
    queryFn: () => userService.checkApiHealth(),
  });

  const { data: notifPrefs } = useQuery({
    queryKey: ["notification-preferences"],
    queryFn: () => notificationService.getPreferences(),
  });

  const profileMutation = useMutation({
    mutationFn: (values: ProfileSettingsFormValues) =>
      userService.updateProfile(values),
    onSuccess: (updated) => {
      updateUser(updated);
      toast.success("Profile updated.");
    },
    onError: (err: { message?: string }) => {
      toast.error(err?.message || "Failed to update profile.");
    },
  });

  const prefsMutation = useMutation({
    mutationFn: (prefs: NotificationPreferences) =>
      notificationService.updatePreferences(prefs),
    onSuccess: () => {
      toast.success("Notification preferences saved.");
      queryClient.invalidateQueries({ queryKey: ["notification-preferences"] });
    },
  });

  const handleLogout = async () => {
    try {
      await authService.logout();
    } finally {
      clearSession();
      router.push("/login");
    }
  };

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div>
        <h2 className="text-xl font-bold text-slate-900 dark:text-slate-100">
          Profile & System Settings
        </h2>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Manage your researcher profile, interface theme, notifications, and backend connectivity.
        </p>
      </div>

      {/* User Profile */}
      <Card>
        <CardHeader>
          <CardTitle>Researcher Profile</CardTitle>
          <CardDescription>
            Account email: {session?.user.email} • Role: {session?.user.role}
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form
            onSubmit={handleSubmit((values) => profileMutation.mutate(values))}
            className="space-y-4"
          >
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label
                  htmlFor="fullName"
                  className="mb-1 block text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300"
                >
                  Full Name
                </label>
                <Input id="fullName" {...register("fullName")} />
                {errors.fullName && (
                  <p className="mt-1 text-xs text-rose-500">{errors.fullName.message}</p>
                )}
              </div>
              <div>
                <label
                  htmlFor="institution"
                  className="mb-1 block text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300"
                >
                  Institution / Laboratory
                </label>
                <Input id="institution" {...register("institution")} />
              </div>
            </div>
            <Button type="submit" disabled={profileMutation.isPending}>
              <Save className="h-4 w-4" />
              {profileMutation.isPending ? "Saving..." : "Save Profile"}
            </Button>
          </form>
        </CardContent>
      </Card>

      {/* Theme & Notifications */}
      <div className="grid gap-6 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Theme Preference</CardTitle>
            <CardDescription>Select light, dark, or system appearance</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-wrap gap-2">
            {(["light", "dark", "system"] as const).map((mode) => (
              <Button
                key={mode}
                type="button"
                variant={theme === mode ? "default" : "outline"}
                onClick={() => setTheme(mode)}
                className="capitalize"
              >
                {mode}
              </Button>
            ))}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Notification Preferences</CardTitle>
            <CardDescription>Configure workflow & review alerts</CardDescription>
          </CardHeader>
          <CardContent className="space-y-2.5 text-sm">
            {notifPrefs &&
              (
                [
                  { key: "emailAlerts", label: "Email Alerts" },
                  { key: "workflowCompletion", label: "Workflow Completion" },
                  { key: "agentFailureAlerts", label: "Agent Failure Alerts" },
                  { key: "humanReviewRequired", label: "Human Review Checkpoints" },
                ] as const
              ).map((item) => (
                <label key={item.key} className="flex items-center justify-between">
                  <span className="text-slate-700 dark:text-slate-300">{item.label}</span>
                  <input
                    type="checkbox"
                    checked={notifPrefs[item.key]}
                    onChange={(e) =>
                      prefsMutation.mutate({
                        ...notifPrefs,
                        [item.key]: e.target.checked,
                      })
                    }
                    className="h-4 w-4 accent-sky-600"
                  />
                </label>
              ))}
          </CardContent>
        </Card>
      </div>

      {/* API Connectivity & Session */}
      <div className="grid gap-6 md:grid-cols-2">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <div>
              <CardTitle className="flex items-center gap-2">
                <Activity className="h-4 w-4 text-sky-500" />
                API Connectivity
              </CardTitle>
              <CardDescription>FastAPI backend status</CardDescription>
            </div>
            <Button variant="ghost" size="icon" onClick={() => recheckHealth()} aria-label="Recheck API health">
              <RefreshCw className="h-4 w-4" />
            </Button>
          </CardHeader>
          <CardContent className="space-y-2 text-xs">
            <div className="flex items-center justify-between">
              <span className="text-slate-500">Status</span>
              <Badge variant={apiHealth?.connected ? "success" : "destructive"}>
                {apiHealth?.connected ? "Connected" : "Unreachable"}
              </Badge>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-slate-500">Adapter Mode</span>
              <span className="font-mono uppercase">{apiHealth?.mode ?? "—"}</span>
            </div>
            <div className="flex items-center justify-between gap-2">
              <span className="text-slate-500">Endpoint</span>
              <span className="truncate font-mono">{apiHealth?.apiBaseUrl ?? "—"}</span>
            </div>
            <p className="pt-1 text-slate-500">{apiHealth?.message}</p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-emerald-500" />
              Session Management
            </CardTitle>
            <CardDescription>Active client authentication state</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3 text-xs">
            <p className="text-slate-500">
              Session expires:{" "}
              <span className="font-mono text-slate-800 dark:text-slate-200">
                {session?.expiresAt ? formatDateTime(session.expiresAt) : "—"}
              </span>
            </p>
            <Button variant="destructive" size="sm" onClick={handleLogout}>
              <LogOut className="h-4 w-4" />
              Sign Out of Session
            </Button>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
