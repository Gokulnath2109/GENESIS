"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuthStore } from "@/stores/auth-store";
import { LoadingPanel } from "@/components/ui/state-panels";

export function AuthGuard({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const session = useAuthStore((s) => s.session);
  const isHydrated = useAuthStore((s) => s.isHydrated);

  useEffect(() => {
    if (isHydrated && !session) {
      router.replace("/login");
    }
  }, [isHydrated, session, router]);

  if (!isHydrated) {
    return (
      <div className="flex min-h-screen items-center justify-center p-6">
        <LoadingPanel label="Verifying GENESIS research session..." />
      </div>
    );
  }

  if (!session) {
    return null;
  }

  return <>{children}</>;
}
