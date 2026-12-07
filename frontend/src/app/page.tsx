"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuthStore } from "@/stores/auth-store";
import { LoadingPanel } from "@/components/ui/state-panels";

export default function HomePage() {
  const router = useRouter();
  const session = useAuthStore((s) => s.session);
  const isHydrated = useAuthStore((s) => s.isHydrated);

  useEffect(() => {
    if (!isHydrated) return;
    router.replace(session ? "/overview" : "/login");
  }, [isHydrated, session, router]);

  return (
    <div className="flex min-h-screen items-center justify-center p-6">
      <LoadingPanel label="Initializing PROJECT GENESIS..." />
    </div>
  );
}
