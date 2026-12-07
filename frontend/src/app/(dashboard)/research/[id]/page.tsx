"use client";

import { useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft,
  BookOpenCheck,
  Cpu,
  FileText,
  Lightbulb,
  Play,
  TestTubes,
} from "lucide-react";
import { toast } from "sonner";
import { agentService } from "@/services/agent.service";
import { documentService } from "@/services/document.service";
import { experimentService } from "@/services/experiment.service";
import { hypothesisService } from "@/services/hypothesis.service";
import { reportService } from "@/services/report.service";
import { researchService } from "@/services/research.service";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { ErrorPanel, LoadingPanel } from "@/components/ui/state-panels";
import {
  AgentStatusBadge,
  DocumentStatusBadge,
  ProjectStatusBadge,
  ReportValidationBadge,
} from "@/components/layout/status-badge";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/utils/cn";
import { formatBytes, formatDateTime } from "@/utils/format";

type WorkspaceTab =
  | "overview"
  | "documents"
  | "agents"
  | "hypotheses"
  | "experiments"
  | "reports";

export default function ResearchWorkspacePage() {
  const params = useParams<{ id: string }>();
  const projectId = params.id;
  const queryClient = useQueryClient();
  const [activeTab, setActiveTab] = useState<WorkspaceTab>("overview");

  const { data: project, isLoading, isError, error, refetch } = useQuery({
    queryKey: ["project", projectId],
    queryFn: () => researchService.getProject(projectId),
  });

  const { data: documents = [] } = useQuery({
    queryKey: ["documents", projectId],
    queryFn: () => documentService.listDocuments(projectId),
  });

  const { data: workflow } = useQuery({
    queryKey: ["agent-workflow", projectId],
    queryFn: () => agentService.getWorkflow(projectId),
  });

  const { data: hypotheses = [] } = useQuery({
    queryKey: ["hypotheses", projectId],
    queryFn: () => hypothesisService.listHypotheses(projectId),
  });

  const { data: experiments = [] } = useQuery({
    queryKey: ["experiments", projectId],
    queryFn: () => experimentService.listExperiments(projectId),
  });

  const { data: reports = [] } = useQuery({
    queryKey: ["reports", projectId],
    queryFn: () => reportService.listReports(projectId),
  });

  const startWorkflowMutation = useMutation({
    mutationFn: () => researchService.startWorkflow(projectId),
    onSuccess: () => {
      toast.success("Multi-agent research workflow started.");
      queryClient.invalidateQueries({ queryKey: ["project", projectId] });
      queryClient.invalidateQueries({ queryKey: ["agent-workflow", projectId] });
    },
    onError: (err: { message?: string }) => {
      toast.error(err?.message || "Failed to start workflow.");
    },
  });

  if (isLoading) return <LoadingPanel label="Loading research workspace..." />;
  if (isError || !project) {
    return (
      <ErrorPanel
        message={(error as { message?: string })?.message || "Project not found."}
        onRetry={() => refetch()}
      />
    );
  }

  const tabs: { id: WorkspaceTab; label: string; count?: number }[] = [
    { id: "overview", label: "Overview & Objectives" },
    { id: "documents", label: "Documents", count: documents.length },
    { id: "agents", label: "Agent Execution", count: workflow?.nodes.length },
    { id: "hypotheses", label: "Hypotheses", count: hypotheses.length },
    { id: "experiments", label: "Experiments", count: experiments.length },
    { id: "reports", label: "Reports", count: reports.length },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-start">
        <div className="space-y-2">
          <Link
            href="/research"
            className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-500 hover:text-sky-600 dark:text-slate-400"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to My Research
          </Link>
          <div className="flex flex-wrap items-center gap-3">
            <h2 className="text-xl font-bold text-slate-900 dark:text-slate-100">
              {project.title}
            </h2>
            <ProjectStatusBadge status={project.status} />
          </div>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            {project.domain} • Stage: {project.currentStage}
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <Link href="/agents">
            <Button variant="outline">
              <Cpu className="h-4 w-4" />
              Open Agent Graph
            </Button>
          </Link>
          {project.status !== "running" && project.status !== "completed" && (
            <Button
              onClick={() => startWorkflowMutation.mutate()}
              disabled={startWorkflowMutation.isPending}
            >
              <Play className="h-4 w-4" />
              Start Workflow
            </Button>
          )}
        </div>
      </div>

      {/* Tab Bar */}
      <div className="flex gap-1 overflow-x-auto border-b border-slate-200 dark:border-slate-800">
        {tabs.map((tab) => (
          <button
            key={tab.id}
            type="button"
            onClick={() => setActiveTab(tab.id)}
            className={cn(
              "flex shrink-0 items-center gap-2 border-b-2 px-4 py-2.5 text-sm font-medium transition-colors",
              activeTab === tab.id
                ? "border-sky-500 text-sky-600 dark:text-sky-400"
                : "border-transparent text-slate-500 hover:text-slate-800 dark:text-slate-400 dark:hover:text-slate-200"
            )}
          >
            <span>{tab.label}</span>
            {typeof tab.count === "number" && (
              <Badge variant="default" className="px-1.5 py-0 text-[10px]">
                {tab.count}
              </Badge>
            )}
          </button>
        ))}
      </div>

      {/* Tab Content */}
      {activeTab === "overview" && (
        <div className="grid gap-6 lg:grid-cols-3">
          <Card className="lg:col-span-2">
            <CardHeader>
              <CardTitle>Research Question & Scope</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="rounded-lg border border-slate-100 bg-slate-50 p-4 dark:border-slate-800 dark:bg-slate-950">
                <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  Primary Research Question
                </p>
                <p className="mt-1.5 text-sm font-medium text-slate-900 dark:text-slate-100">
                  {project.researchQuestion}
                </p>
              </div>
              <div>
                <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  Description
                </p>
                <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">
                  {project.description}
                </p>
              </div>
              <div>
                <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  Objectives
                </p>
                <ul className="mt-2 list-disc space-y-1.5 pl-5 text-sm text-slate-700 dark:text-slate-300">
                  {project.objectives.map((obj, idx) => (
                    <li key={idx}>{obj}</li>
                  ))}
                </ul>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Parameters & Metadata</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4 text-sm">
              <div>
                <p className="text-xs text-slate-500">Keywords</p>
                <div className="mt-1.5 flex flex-wrap gap-1.5">
                  {project.keywords.length > 0 ? (
                    project.keywords.map((kw) => <Badge key={kw}>{kw}</Badge>)
                  ) : (
                    <span className="text-xs text-slate-400">None specified</span>
                  )}
                </div>
              </div>
              <div>
                <p className="text-xs text-slate-500">Constraints</p>
                <p className="mt-1 text-xs text-slate-700 dark:text-slate-300">
                  {project.constraints || "No constraints specified."}
                </p>
              </div>
              <div>
                <p className="text-xs text-slate-500">Preferred Datasets</p>
                <p className="mt-1 text-xs text-slate-700 dark:text-slate-300">
                  {project.preferredDatasets?.join(", ") || "Default corpus"}
                </p>
              </div>
              <div className="border-t border-slate-100 pt-3 text-xs text-slate-400 dark:border-slate-800">
                <p>Created: {formatDateTime(project.createdAt)}</p>
                <p>Updated: {formatDateTime(project.updatedAt)}</p>
              </div>
            </CardContent>
          </Card>
        </div>
      )}

      {activeTab === "documents" && (
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <div>
              <CardTitle>Project Corpus & Datasets</CardTitle>
              <CardDescription>Documents linked to this investigation</CardDescription>
            </div>
            <Link href="/documents">
              <Button variant="outline" size="sm">
                <FileText className="h-4 w-4" />
                Manage Documents
              </Button>
            </Link>
          </CardHeader>
          <CardContent className="space-y-2.5">
            {documents.length === 0 ? (
              <p className="text-sm text-slate-500">No documents attached yet.</p>
            ) : (
              documents.map((doc) => (
                <div
                  key={doc.id}
                  className="flex items-center justify-between rounded-lg border border-slate-100 p-3 dark:border-slate-800"
                >
                  <div>
                    <p className="text-sm font-medium">{doc.fileName}</p>
                    <p className="text-xs text-slate-500">
                      {formatBytes(doc.fileSizeBytes)} • Uploaded{" "}
                      {formatDateTime(doc.uploadedAt)}
                    </p>
                  </div>
                  <DocumentStatusBadge status={doc.status} />
                </div>
              ))
            )}
          </CardContent>
        </Card>
      )}

      {activeTab === "agents" && (
        <Card>
          <CardHeader>
            <CardTitle>Agent Execution History</CardTitle>
            <CardDescription>
              Per-agent task status for this research project
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {(workflow?.nodes ?? []).map((agent) => (
              <div
                key={agent.id}
                className="flex flex-col justify-between gap-2 rounded-lg border border-slate-100 p-3.5 sm:flex-row sm:items-center dark:border-slate-800"
              >
                <div>
                  <p className="text-sm font-semibold">{agent.name}</p>
                  <p className="text-xs text-slate-500">{agent.currentTask}</p>
                </div>
                <AgentStatusBadge status={agent.status} />
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      {activeTab === "hypotheses" && (
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <div>
              <CardTitle>Generated Hypotheses</CardTitle>
              <CardDescription>
                Full hypothesis synthesis integrates with Module 03 (Hypothesis Engine).
              </CardDescription>
            </div>
            <Link href="/hypotheses">
              <Button variant="outline" size="sm">
                <Lightbulb className="h-4 w-4" />
                Hypothesis Lab
              </Button>
            </Link>
          </CardHeader>
          <CardContent className="space-y-3">
            {hypotheses.length === 0 ? (
              <p className="text-sm text-slate-500">
                Coming in a later module — no hypotheses generated for this project yet.
              </p>
            ) : (
              hypotheses.map((h) => (
                <div
                  key={h.id}
                  className="rounded-lg border border-slate-100 p-4 dark:border-slate-800"
                >
                  <p className="text-sm font-semibold">{h.title}</p>
                  <p className="mt-1 text-xs text-slate-600 dark:text-slate-300">
                    {h.statement}
                  </p>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      )}

      {activeTab === "experiments" && (
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <div>
              <CardTitle>Computational Experiments</CardTitle>
              <CardDescription>
                Full simulation execution integrates with Module 04 (Experiment Studio).
              </CardDescription>
            </div>
            <Link href="/experiments">
              <Button variant="outline" size="sm">
                <TestTubes className="h-4 w-4" />
                Experiment Studio
              </Button>
            </Link>
          </CardHeader>
          <CardContent className="space-y-3">
            {experiments.length === 0 ? (
              <p className="text-sm text-slate-500">
                Coming in a later module — no computational experiments recorded yet.
              </p>
            ) : (
              experiments.map((exp) => (
                <div
                  key={exp.id}
                  className="rounded-lg border border-slate-100 p-4 dark:border-slate-800"
                >
                  <p className="text-sm font-semibold">{exp.name}</p>
                  <p className="mt-1 font-mono text-xs text-slate-500">
                    Dataset: {exp.datasetName} • Reproducibility: {exp.reproducibilityHash}
                  </p>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      )}

      {activeTab === "reports" && (
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <div>
              <CardTitle>Research Reports</CardTitle>
              <CardDescription>Compiled deliverables and citations</CardDescription>
            </div>
            <Link href="/reports">
              <Button variant="outline" size="sm">
                <BookOpenCheck className="h-4 w-4" />
                All Reports
              </Button>
            </Link>
          </CardHeader>
          <CardContent className="space-y-3">
            {reports.length === 0 ? (
              <p className="text-sm text-slate-500">No reports generated yet.</p>
            ) : (
              reports.map((rep) => (
                <div
                  key={rep.id}
                  className="flex items-center justify-between rounded-lg border border-slate-100 p-3 dark:border-slate-800"
                >
                  <div>
                    <p className="text-sm font-semibold">{rep.title}</p>
                    <p className="text-xs text-slate-500">{rep.summary}</p>
                  </div>
                  <ReportValidationBadge status={rep.validationStatus} />
                </div>
              ))
            )}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
