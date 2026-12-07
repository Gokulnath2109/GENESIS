import { Atom } from "lucide-react";
import { env } from "@/config/env";

export default function AuthLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-slate-50 px-4 py-10 dark:bg-[#090e1a]">
      <div className="mb-6 flex items-center gap-3">
        <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-sky-600 text-white dark:bg-sky-500 dark:text-slate-950">
          <Atom className="h-5 w-5" />
        </div>
        <div>
          <p className="text-lg font-bold tracking-wider text-slate-900 dark:text-slate-100">
            PROJECT GENESIS
          </p>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Autonomous Multi-Agent Scientific Discovery
          </p>
        </div>
      </div>

      {env.enableMockMode && (
        <div className="mb-4 w-full max-w-md rounded-lg border border-amber-200 bg-amber-50 px-3.5 py-2 text-center text-xs font-medium text-amber-800 dark:border-amber-900/60 dark:bg-amber-950/40 dark:text-amber-300">
          Development Mock Mode Enabled — Authentication uses local mock adapter
        </div>
      )}

      <div className="w-full max-w-md">{children}</div>
    </div>
  );
}
