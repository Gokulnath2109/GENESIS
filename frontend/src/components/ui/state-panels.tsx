import { AlertTriangle, Inbox, Loader2 } from "lucide-react";
import { Button } from "./button";
import { Card } from "./card";

export function LoadingPanel({ label = "Loading scientific data..." }: { label?: string }) {
  return (
    <Card className="flex flex-col items-center justify-center gap-3 p-10 text-center">
      <Loader2 className="h-6 w-6 animate-spin text-sky-500" />
      <p className="text-sm text-slate-500 dark:text-slate-400">{label}</p>
    </Card>
  );
}

export function ErrorPanel({
  title = "Unable to load data",
  message,
  onRetry,
}: {
  title?: string;
  message: string;
  onRetry?: () => void;
}) {
  return (
    <Card className="flex flex-col items-center justify-center gap-3 border-rose-200 p-8 text-center dark:border-rose-900/60">
      <AlertTriangle className="h-6 w-6 text-rose-500" />
      <div>
        <p className="text-sm font-semibold text-slate-900 dark:text-slate-100">{title}</p>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">{message}</p>
      </div>
      {onRetry && (
        <Button variant="outline" size="sm" onClick={onRetry}>
          Retry Request
        </Button>
      )}
    </Card>
  );
}

export function EmptyPanel({
  title,
  description,
  action,
}: {
  title: string;
  description: string;
  action?: React.ReactNode;
}) {
  return (
    <Card className="flex flex-col items-center justify-center gap-3 p-10 text-center">
      <div className="flex h-10 w-10 items-center justify-center rounded-full bg-slate-100 dark:bg-slate-800">
        <Inbox className="h-5 w-5 text-slate-500 dark:text-slate-400" />
      </div>
      <div>
        <p className="text-sm font-semibold text-slate-900 dark:text-slate-100">{title}</p>
        <p className="mt-1 max-w-md text-sm text-slate-500 dark:text-slate-400">
          {description}
        </p>
      </div>
      {action && <div className="mt-1">{action}</div>}
    </Card>
  );
}
