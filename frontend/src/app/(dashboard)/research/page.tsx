"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Play, PlusCircle, Search, Trash2 } from "lucide-react";
import { toast } from "sonner";
import { researchService } from "@/services/research.service";
import { useUiStore } from "@/stores/ui-store";
import { SCIENTIFIC_DOMAINS } from "@/types";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader } from "@/components/ui/card";
import { Dialog } from "@/components/ui/dialog";
import { Input, Select } from "@/components/ui/input";
import { EmptyPanel, ErrorPanel, LoadingPanel } from "@/components/ui/state-panels";
import { ProjectStatusBadge } from "@/components/layout/status-badge";
import { formatDate } from "@/utils/format";

export default function ResearchListPage() {
  const queryClient = useQueryClient();
  const globalSearchQuery = useUiStore((s) => s.globalSearchQuery);
  const [localSearch, setLocalSearch] = useState("");
  const [domainFilter, setDomainFilter] = useState<string>("all");
  const [deleteTargetId, setDeleteTargetId] = useState<string | null>(null);

  const effectiveSearch = (localSearch || globalSearchQuery).trim().toLowerCase();

  const { data: projects = [], isLoading, isError, error, refetch } = useQuery({
    queryKey: ["projects"],
    queryFn: () => researchService.listProjects(),
  });

  const startMutation = useMutation({
    mutationFn: (id: string) => researchService.startWorkflow(id),
    onSuccess: (updated) => {
      toast.success(`Workflow initiated for "${updated.title}"`);
      queryClient.invalidateQueries({ queryKey: ["projects"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard-overview"] });
    },
    onError: (err: { message?: string }) => {
      toast.error(err?.message || "Failed to start workflow.");
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => researchService.deleteProject(id),
    onSuccess: () => {
      toast.success("Research project deleted.");
      setDeleteTargetId(null);
      queryClient.invalidateQueries({ queryKey: ["projects"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard-overview"] });
    },
    onError: (err: { message?: string }) => {
      toast.error(err?.message || "Failed to delete project.");
    },
  });

  const filtered = useMemo(() => {
    return projects.filter((p) => {
      const matchesDomain = domainFilter === "all" || p.domain === domainFilter;
      const matchesQuery =
        !effectiveSearch ||
        p.title.toLowerCase().includes(effectiveSearch) ||
        p.researchQuestion.toLowerCase().includes(effectiveSearch) ||
        p.keywords.some((k) => k.toLowerCase().includes(effectiveSearch));
      return matchesDomain && matchesQuery;
    });
  }, [projects, domainFilter, effectiveSearch]);

  if (isLoading) return <LoadingPanel label="Loading research projects..." />;
  if (isError) {
    return (
      <ErrorPanel
        message={(error as { message?: string })?.message || "Failed to load projects."}
        onRetry={() => refetch()}
      />
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h2 className="text-xl font-bold text-slate-900 dark:text-slate-100">
            My Research Projects
          </h2>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Browse, filter, and manage autonomous multi-agent investigations.
          </p>
        </div>
        <Link href="/research/new">
          <Button>
            <PlusCircle className="h-4 w-4" />
            New Research
          </Button>
        </Link>
      </div>

      {/* Filters */}
      <div className="flex flex-col gap-3 sm:flex-row">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <Input
            value={localSearch}
            onChange={(e) => setLocalSearch(e.target.value)}
            placeholder="Filter by title, research question, or keyword..."
            className="pl-9"
          />
        </div>
        <Select
          value={domainFilter}
          onChange={(e) => setDomainFilter(e.target.value)}
          className="sm:w-56"
          aria-label="Filter by scientific domain"
        >
          <option value="all">All Scientific Domains</option>
          {SCIENTIFIC_DOMAINS.map((domain) => (
            <option key={domain} value={domain}>
              {domain}
            </option>
          ))}
        </Select>
      </div>

      {filtered.length === 0 ? (
        <EmptyPanel
          title="No matching research projects"
          description="Adjust your search filters or start a new multi-agent research investigation."
          action={
            <Link href="/research/new">
              <Button>Create Research Project</Button>
            </Link>
          }
        />
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {filtered.map((project) => (
            <Card key={project.id} className="flex flex-col justify-between">
              <CardHeader className="pb-3">
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <Link
                      href={`/research/${project.id}`}
                      className="text-base font-semibold text-slate-900 hover:text-sky-600 dark:text-slate-100 dark:hover:text-sky-400"
                    >
                      {project.title}
                    </Link>
                    <p className="mt-1 text-xs font-medium text-sky-600 dark:text-sky-400">
                      {project.domain}
                    </p>
                  </div>
                  <ProjectStatusBadge status={project.status} />
                </div>
              </CardHeader>

              <CardContent className="space-y-4">
                <p className="line-clamp-2 text-sm text-slate-600 dark:text-slate-300">
                  {project.researchQuestion}
                </p>

                <div>
                  <div className="mb-1 flex justify-between text-xs text-slate-500">
                    <span>{project.currentStage}</span>
                    <span className="font-mono">{project.progressPercent}%</span>
                  </div>
                  <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
                    <div
                      className="h-full rounded-full bg-sky-500 transition-all"
                      style={{ width: `${project.progressPercent}%` }}
                    />
                  </div>
                </div>

                <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3 text-xs text-slate-500 dark:border-slate-800">
                  <span>
                    {project.documentCount} docs • Updated {formatDate(project.updatedAt)}
                  </span>
                  <div className="flex items-center gap-2">
                    {project.status === "draft" && (
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => startMutation.mutate(project.id)}
                        disabled={startMutation.isPending}
                      >
                        <Play className="h-3.5 w-3.5" />
                        Start
                      </Button>
                    )}
                    <Link href={`/research/${project.id}`}>
                      <Button size="sm" variant="secondary">
                        Open Workspace
                      </Button>
                    </Link>
                    <Button
                      size="icon"
                      variant="ghost"
                      aria-label={`Delete ${project.title}`}
                      onClick={() => setDeleteTargetId(project.id)}
                    >
                      <Trash2 className="h-4 w-4 text-rose-500" />
                    </Button>
                  </div>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      <Dialog
        open={!!deleteTargetId}
        onOpenChange={(open) => !open && setDeleteTargetId(null)}
        title="Delete Research Project"
        description="This action removes the project configuration and cannot be undone."
      >
        <div className="flex justify-end gap-2">
          <Button variant="outline" onClick={() => setDeleteTargetId(null)}>
            Cancel
          </Button>
          <Button
            variant="destructive"
            disabled={deleteMutation.isPending}
            onClick={() => deleteTargetId && deleteMutation.mutate(deleteTargetId)}
          >
            {deleteMutation.isPending ? "Deleting..." : "Confirm Delete"}
          </Button>
        </div>
      </Dialog>
    </div>
  );
}
