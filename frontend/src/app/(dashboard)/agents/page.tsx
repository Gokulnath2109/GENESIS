"use client";

import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertCircle,
  CheckCircle2,
  Clock,
  RefreshCw,
  ShieldAlert,
  X,
} from "lucide-react";
import { toast } from "sonner";
import { env } from "@/config/env";
import { agentService } from "@/services/agent.service";
import { researchService } from "@/services/research.service";
import type { AgentNodeRecord } from "@/types";
import { AgentWorkflowGraph } from "@/components/agents/agent-workflow-graph";
import {
  AgentStatusBadge,
  ProjectStatusBadge,
} from "@/components/layout/status-badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Select } from "@/components/ui/input";
import { ErrorPanel, LoadingPanel } from "@/components/ui/state-panels";
import { formatDateTime, formatDurationMs } from "@/utils/format";

export default function AgentMonitorPage() {
  const queryClient = useQueryClient();
  const [selectedProjectId, setSelectedProjectId] = useState<string>("");
  const [selectedAgent, setSelectedAgent] = useState<AgentNodeRecord | null>(null);

  const { data: projects = [] } = useQuery({
    queryKey: ["projects"],
    queryFn: () => researchService.listProjects(),
  });

  const activeProjectId = selectedProjectId || projects[0]?.id || "prj-001";

  const {
    data: workflow,
    isLoading,
    isError,
    error,
    refetch,
  } = useQuery({
    queryKey: ["agent-workflow", activeProjectId],
    queryFn: () => agentService.getWorkflow(activeProjectId),
    enabled: !!activeProjectId,
  });

  useEffect(() => {
    if (!activeProjectId || env.enableMockMode) return;
    const unsubscribe = agentService.subscribeToWorkflowEvents(
      activeProjectId,
      (updated) => {
        queryClient.setQueryData(["agent-workflow", activeProjectId], updated);
      }
    );
    return unsubscribe;
  }, [activeProjectId, queryClient]);

  const reviewMutation = useMutation({
    mutationFn: ({
      agentId,
      decision,
    }: {
      agentId: string;
      decision: "approve" | "reject";
    }) => agentService.submitHumanReviewDecision(activeProjectId, agentId, decision),
    onSuccess: (_, vars) => {
      toast.success(
        vars.decision === "approve"
          ? "Agent output approved."
          : "Agent task marked as failed."
      );
      queryClient.invalidateQueries({ queryKey: ["agent-workflow", activeProjectId] });
      setSelectedAgent(null);
    },
    onError: (err: { message?: string }) => {
      toast.error(err?.message || "Failed to submit review decision.");
    },
  });

  if (isLoading) return <LoadingPanel label="Loading multi-agent workflow graph..." />;
  if (isError || !workflow) {
    return (
      <ErrorPanel
        message={(error as { message?: string })?.message || "Unable to load agent workflow."}
        onRetry={() => refetch()}
      />
    );
  }

  const nodes = workflow.nodes;
  const counts = {
    running: nodes.filter((n) => n.status === "running").length,
    waiting: nodes.filter((n) => n.status === "waiting" || n.status === "idle").length,
    completed: nodes.filter((n) => n.status === "completed").length,
    failed: nodes.filter((n) => n.status === "failed").length,
    review: nodes.filter((n) => n.status === "requires_human_review").length,
  };

  return (
    <div className="space-y-6">
      {/* Header Controls */}
      <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-center">
        <div>
          <div className="flex items-center gap-2.5">
            <h2 className="text-xl font-bold text-slate-900 dark:text-slate-100">
              Multi-Agent Workflow Monitor
            </h2>
            <ProjectStatusBadge status={workflow.workflowStatus} />
          </div>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Inspect agent dependencies, execution timelines, and human-in-the-loop checkpoints.
            {env.enableMockMode
              ? " (Mock fixture mode: live SSE streaming disabled)"
              : " (Live SSE stream connected)"}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Select
            value={activeProjectId}
            onChange={(e) => {
              setSelectedProjectId(e.target.value);
              setSelectedAgent(null);
            }}
            className="w-72"
            aria-label="Select research project"
          >
            {projects.map((p) => (
              <option key={p.id} value={p.id}>
                {p.title}
              </option>
            ))}
          </Select>
          <Button variant="outline" size="icon" onClick={() => refetch()} aria-label="Refresh workflow">
            <RefreshCw className="h-4 w-4" />
          </Button>
        </div>
      </div>

      {/* Status Summary Strip */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
        {[
          { label: "Running", value: counts.running, color: "text-sky-500" },
          { label: "Waiting / Idle", value: counts.waiting, color: "text-slate-400" },
          { label: "Completed", value: counts.completed, color: "text-emerald-500" },
          { label: "Human Review", value: counts.review, color: "text-amber-500" },
          { label: "Failed", value: counts.failed, color: "text-rose-500" },
        ].map((item) => (
          <Card key={item.label} className="p-3.5">
            <p className="text-xs text-slate-500 dark:text-slate-400">{item.label}</p>
            <p className={`mt-1 font-mono text-xl font-bold ${item.color}`}>
              {item.value}
            </p>
          </Card>
        ))}
      </div>

      {/* React Flow Graph + Detail Drawer */}
      <div className="grid gap-6 xl:grid-cols-3">
        <div className={selectedAgent ? "xl:col-span-2" : "xl:col-span-3"}>
          <AgentWorkflowGraph
            nodes={workflow.nodes}
            edges={workflow.edges}
            selectedAgentId={selectedAgent?.id ?? null}
            onSelectAgent={(agent) => setSelectedAgent(agent)}
          />
        </div>

        {selectedAgent && (
          <Card className="h-fit">
            <CardHeader className="flex flex-row items-start justify-between gap-2 pb-3">
              <div>
                <p className="font-mono text-xs text-sky-500">{selectedAgent.id}</p>
                <CardTitle className="mt-0.5">{selectedAgent.name}</CardTitle>
                <CardDescription>{selectedAgent.role}</CardDescription>
              </div>
              <Button
                variant="ghost"
                size="icon"
                onClick={() => setSelectedAgent(null)}
                aria-label="Close agent detail panel"
              >
                <X className="h-4 w-4" />
              </Button>
            </CardHeader>
            <CardContent className="space-y-4 text-sm">
              <div className="flex items-center justify-between">
                <span className="text-xs text-slate-500">Execution Status</span>
                <AgentStatusBadge status={selectedAgent.status} />
              </div>

              <div>
                <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  Responsibility
                </p>
                <p className="mt-1 text-xs text-slate-700 dark:text-slate-300">
                  {selectedAgent.responsibility}
                </p>
              </div>

              <div>
                <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  Assigned Task
                </p>
                <p className="mt-1 text-xs text-slate-700 dark:text-slate-300">
                  {selectedAgent.currentTask}
                </p>
              </div>

              <div className="grid grid-cols-2 gap-2 rounded-lg border border-slate-100 p-2.5 text-xs dark:border-slate-800">
                <div>
                  <span className="text-slate-400">Started</span>
                  <p className="font-mono text-[11px]">
                    {selectedAgent.startedAt
                      ? formatDateTime(selectedAgent.startedAt)
                      : "—"}
                  </p>
                </div>
                <div>
                  <span className="text-slate-400">Duration</span>
                  <p className="font-mono text-[11px]">
                    {formatDurationMs(selectedAgent.durationMs)}
                  </p>
                </div>
              </div>

              <div>
                <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  Input Summary
                </p>
                <p className="mt-1 rounded-md bg-slate-50 p-2 text-xs text-slate-600 dark:bg-slate-950 dark:text-slate-300">
                  {selectedAgent.inputSummary || "—"}
                </p>
              </div>

              <div>
                <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  Output Summary
                </p>
                <p className="mt-1 rounded-md bg-slate-50 p-2 text-xs text-slate-600 dark:bg-slate-950 dark:text-slate-300">
                  {selectedAgent.outputSummary || "—"}
                </p>
              </div>

              {selectedAgent.errorMessage && (
                <div className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-700 dark:border-rose-900/60 dark:bg-rose-950/40 dark:text-rose-300">
                  <div className="flex items-center gap-1.5 font-semibold">
                    <AlertCircle className="h-3.5 w-3.5" />
                    Execution Error
                  </div>
                  <p className="mt-1">{selectedAgent.errorMessage}</p>
                </div>
              )}

              {selectedAgent.status === "requires_human_review" && (
                <div className="space-y-2 rounded-lg border border-amber-200 bg-amber-50 p-3 dark:border-amber-900/60 dark:bg-amber-950/40">
                  <div className="flex items-center gap-1.5 text-xs font-semibold text-amber-800 dark:text-amber-300">
                    <ShieldAlert className="h-4 w-4" />
                    Human Review Checkpoint
                  </div>
                  <div className="flex gap-2">
                    <Button
                      size="sm"
                      className="flex-1"
                      disabled={reviewMutation.isPending}
                      onClick={() =>
                        reviewMutation.mutate({
                          agentId: selectedAgent.id,
                          decision: "approve",
                        })
                      }
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      Approve
                    </Button>
                    <Button
                      size="sm"
                      variant="destructive"
                      className="flex-1"
                      disabled={reviewMutation.isPending}
                      onClick={() =>
                        reviewMutation.mutate({
                          agentId: selectedAgent.id,
                          decision: "reject",
                        })
                      }
                    >
                      Reject
                    </Button>
                  </div>
                </div>
              )}
            </CardContent>
          </Card>
        )}
      </div>

      {/* Accessible Tabular Agent Roster */}
      <Card>
        <CardHeader>
          <CardTitle>Agent Execution Roster</CardTitle>
          <CardDescription>
            Click any agent row or graph node to inspect inputs, outputs, and dependencies.
          </CardDescription>
        </CardHeader>
        <CardContent className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-slate-200 text-xs uppercase text-slate-500 dark:border-slate-800">
                <th className="py-2.5 pr-4">Agent</th>
                <th className="py-2.5 pr-4">Current Task</th>
                <th className="py-2.5 pr-4">Dependencies</th>
                <th className="py-2.5 pr-4">Duration</th>
                <th className="py-2.5">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {workflow.nodes.map((node) => (
                <tr
                  key={node.id}
                  onClick={() => setSelectedAgent(node)}
                  className="cursor-pointer transition-colors hover:bg-slate-50 dark:hover:bg-slate-800/50"
                >
                  <td className="py-3 pr-4">
                    <p className="font-semibold text-slate-900 dark:text-slate-100">
                      {node.name}
                    </p>
                    <p className="font-mono text-[11px] text-slate-400">{node.id}</p>
                  </td>
                  <td className="max-w-md py-3 pr-4 text-xs text-slate-600 dark:text-slate-300">
                    {node.currentTask}
                  </td>
                  <td className="py-3 pr-4 font-mono text-xs text-slate-500">
                    {node.dependencies.length > 0 ? node.dependencies.join(", ") : "Root"}
                  </td>
                  <td className="py-3 pr-4 font-mono text-xs text-slate-500">
                    <span className="inline-flex items-center gap-1">
                      <Clock className="h-3 w-3" />
                      {formatDurationMs(node.durationMs)}
                    </span>
                  </td>
                  <td className="py-3">
                    <AgentStatusBadge status={node.status} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </CardContent>
      </Card>
    </div>
  );
}
