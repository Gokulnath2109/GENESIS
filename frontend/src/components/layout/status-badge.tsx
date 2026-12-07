import { Badge } from "@/components/ui/badge";
import type {
  AgentStatus,
  DocumentStatus,
  ProjectStatus,
  ReportValidationStatus,
} from "@/types";

export function ProjectStatusBadge({ status }: { status: ProjectStatus }) {
  const map: Record<
    ProjectStatus,
    { label: string; variant: "default" | "info" | "success" | "warning" | "destructive" }
  > = {
    draft: { label: "Draft", variant: "default" },
    queued: { label: "Queued", variant: "info" },
    running: { label: "Running", variant: "info" },
    paused: { label: "Paused", variant: "warning" },
    completed: { label: "Completed", variant: "success" },
    failed: { label: "Failed", variant: "destructive" },
  };
  const cfg = map[status];
  return <Badge variant={cfg.variant}>{cfg.label}</Badge>;
}

export function AgentStatusBadge({ status }: { status: AgentStatus }) {
  const map: Record<
    AgentStatus,
    { label: string; variant: "default" | "info" | "success" | "warning" | "destructive" }
  > = {
    idle: { label: "Idle", variant: "default" },
    waiting: { label: "Waiting", variant: "default" },
    running: { label: "Running", variant: "info" },
    completed: { label: "Completed", variant: "success" },
    failed: { label: "Failed", variant: "destructive" },
    requires_human_review: { label: "Requires Human Review", variant: "warning" },
  };
  const cfg = map[status];
  return <Badge variant={cfg.variant}>{cfg.label}</Badge>;
}

export function DocumentStatusBadge({ status }: { status: DocumentStatus }) {
  const map: Record<
    DocumentStatus,
    { label: string; variant: "default" | "info" | "success" | "warning" | "destructive" }
  > = {
    uploaded: { label: "Uploaded", variant: "default" },
    processing: { label: "Processing", variant: "info" },
    processed: { label: "Processed", variant: "success" },
    failed: { label: "Failed", variant: "destructive" },
  };
  const cfg = map[status];
  return <Badge variant={cfg.variant}>{cfg.label}</Badge>;
}

export function ReportValidationBadge({ status }: { status: ReportValidationStatus }) {
  const map: Record<
    ReportValidationStatus,
    { label: string; variant: "default" | "info" | "success" | "warning" | "destructive" }
  > = {
    draft: { label: "Draft", variant: "default" },
    peer_review: { label: "Peer Review", variant: "warning" },
    validated: { label: "Validated", variant: "success" },
    rejected: { label: "Rejected", variant: "destructive" },
  };
  const cfg = map[status];
  return <Badge variant={cfg.variant}>{cfg.label}</Badge>;
}
