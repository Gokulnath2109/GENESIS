"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  ArrowRight,
  BookOpenCheck,
  CheckCircle2,
  Cpu,
  FlaskConical,
  PlusCircle,
} from "lucide-react";
import { env } from "@/config/env";
import { researchService } from "@/services/research.service";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { EmptyPanel, ErrorPanel, LoadingPanel } from "@/components/ui/state-panels";
import {
  ProjectStatusBadge,
  ReportValidationBadge,
} from "@/components/layout/status-badge";
import { WorkflowAnalyticsChart } from "@/components/dashboard/workflow-analytics-chart";
import { formatDate, formatDateTime } from "@/utils/format";

export default function OverviewPage() {
  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: ["dashboard-overview"],
    queryFn: () => researchService.getDashboardOverview(),
  });

  if (isLoading) {
    return <LoadingPanel label="Loading GENESIS research overview..." />;
  }

  if (isError) {
    return (
      <ErrorPanel
        title="Failed to load research overview"
        message={(error as { message?: string })?.message || "Backend request failed."}
        onRetry={() => refetch()}
      />
    );
  }

  if (!data) {
    return (
      <EmptyPanel
        title="No research telemetry available"
        description="Start a new multi-agent research project to populate your workspace."
        action={
          <Link href="/research/new">
            <Button>
              <PlusCircle className="h-4 w-4" />
              Start New Research
            </Button>
          </Link>
        }
      />
    );
  }

  const kpis = [
    {
      label: "Total Research Projects",
      value: data.totalProjects,
      icon: FlaskConical,
      href: "/research",
    },
    {
      label: "Active Research Sessions",
      value: data.activeProjects,
      icon: Activity,
      href: "/agents",
    },
    {
      label: "Completed Agent Tasks",
      value: data.completedTasks,
      icon: CheckCircle2,
      href: "/agents",
    },
    {
      label: "Research Reports",
      value: data.totalReports,
      icon: BookOpenCheck,
      href: "/reports",
    },
  ];

  return (
    <div className="space-y-6">
      {/* Top Action Bar */}
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h2 className="text-xl font-bold tracking-tight text-slate-900 dark:text-slate-100">
            Scientific Discovery Workspace
          </h2>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Monitor autonomous research pipelines, literature synthesis, and validated findings.
            {env.enableMockMode && " (Showing development mock fixtures)"}
          </p>
        </div>
        <Link href="/research/new">
          <Button size="lg">
            <PlusCircle className="h-4 w-4" />
            Start New Research
          </Button>
        </Link>
      </div>

      {/* KPI Summary */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {kpis.map((kpi) => {
          const Icon = kpi.icon;
          return (
            <Link key={kpi.label} href={kpi.href}>
              <Card className="transition-colors hover:border-sky-400/60 dark:hover:border-sky-500/50">
                <CardHeader className="flex flex-row items-center justify-between pb-2">
                  <CardDescription className="text-xs font-medium uppercase tracking-wider">
                    {kpi.label}
                  </CardDescription>
                  <Icon className="h-4 w-4 text-sky-500" />
                </CardHeader>
                <CardContent>
                  <p className="text-2xl font-bold text-slate-900 dark:text-slate-100">
                    {kpi.value}
                  </p>
                </CardContent>
              </Card>
            </Link>
          );
        })}
      </div>

      {/* Analytics + Agent Overview */}
      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Workflow Execution Analytics</CardTitle>
            <CardDescription>
              Daily completed vs. failed multi-agent tasks across active workflows
            </CardDescription>
          </CardHeader>
          <CardContent>
            <WorkflowAnalyticsChart data={data.workflowAnalytics} />
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div className="flex items-center justify-between">
              <CardTitle>Agent Execution Overview</CardTitle>
              <Cpu className="h-4 w-4 text-sky-500" />
            </div>
            <CardDescription>Current multi-agent orchestrator state</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {[
              { label: "Running", count: data.agentSummary.running, tone: "text-sky-500" },
              { label: "Waiting on Dependencies", count: data.agentSummary.waiting, tone: "text-slate-400" },
              { label: "Completed", count: data.agentSummary.completed, tone: "text-emerald-500" },
              { label: "Requires Human Review", count: data.agentSummary.requiresHumanReview, tone: "text-amber-500" },
              { label: "Failed", count: data.agentSummary.failed, tone: "text-rose-500" },
            ].map((row) => (
              <div
                key={row.label}
                className="flex items-center justify-between rounded-lg border border-slate-100 px-3 py-2 text-sm dark:border-slate-800"
              >
                <span className="text-slate-600 dark:text-slate-300">{row.label}</span>
                <span className={`font-mono font-semibold ${row.tone}`}>{row.count}</span>
              </div>
            ))}
            <Link href="/agents" className="block pt-2">
              <Button variant="outline" className="w-full" size="sm">
                Open Agent Monitor
                <ArrowRight className="h-3.5 w-3.5" />
              </Button>
            </Link>
          </CardContent>
        </Card>
      </div>

      {/* Recent Projects + Recent Activity */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <div>
              <CardTitle>Recent Research Projects</CardTitle>
              <CardDescription>Latest scientific investigations</CardDescription>
            </div>
            <Link href="/research">
              <Button variant="ghost" size="sm">
                View All
              </Button>
            </Link>
          </CardHeader>
          <CardContent className="space-y-3">
            {data.recentProjects.length === 0 ? (
              <p className="text-sm text-slate-500">No research projects created yet.</p>
            ) : (
              data.recentProjects.map((project) => (
                <Link
                  key={project.id}
                  href={`/research/${project.id}`}
                  className="block rounded-lg border border-slate-100 p-3.5 transition-colors hover:bg-slate-50 dark:border-slate-800 dark:hover:bg-slate-800/50"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <p className="truncate text-sm font-semibold text-slate-900 dark:text-slate-100">
                        {project.title}
                      </p>
                      <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
                        {project.domain} • {project.currentStage}
                      </p>
                    </div>
                    <ProjectStatusBadge status={project.status} />
                  </div>
                  <div className="mt-2.5 flex items-center justify-between text-xs text-slate-400">
                    <span>Progress: {project.progressPercent}%</span>
                    <span>Updated {formatDate(project.updatedAt)}</span>
                  </div>
                </Link>
              ))
            )}
          </CardContent>
        </Card>

        <div className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle>Recent Research Activity</CardTitle>
              <CardDescription>Audit log of agent and pipeline events</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              {data.recentActivity.map((item) => (
                <div
                  key={item.id}
                  className="rounded-lg border border-slate-100 p-3 dark:border-slate-800"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-slate-800 dark:text-slate-200">
                      {item.actor}
                    </span>
                    <span className="text-[11px] text-slate-400">
                      {formatDateTime(item.timestamp)}
                    </span>
                  </div>
                  <p className="mt-1 text-xs text-slate-600 dark:text-slate-400">
                    {item.action}
                  </p>
                </div>
              ))}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between">
              <div>
                <CardTitle>Recent Reports</CardTitle>
                <CardDescription>Synthesized scientific deliverables</CardDescription>
              </div>
              <Link href="/reports">
                <Button variant="ghost" size="sm">
                  Library
                </Button>
              </Link>
            </CardHeader>
            <CardContent className="space-y-2.5">
              {data.recentReports.map((rep) => (
                <Link
                  key={rep.id}
                  href="/reports"
                  className="flex items-center justify-between gap-3 rounded-lg border border-slate-100 p-3 transition-colors hover:bg-slate-50 dark:border-slate-800 dark:hover:bg-slate-800/50"
                >
                  <div className="min-w-0">
                    <p className="truncate text-xs font-semibold text-slate-900 dark:text-slate-100">
                      {rep.title}
                    </p>
                    <p className="truncate text-[11px] text-slate-500">
                      {rep.projectTitle}
                    </p>
                  </div>
                  <ReportValidationBadge status={rep.validationStatus} />
                </Link>
              ))}
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
