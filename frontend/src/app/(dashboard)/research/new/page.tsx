"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ArrowRight, FileUp, Sparkles } from "lucide-react";
import { toast } from "sonner";
import {
  createResearchProjectSchema,
  validateResearchFile,
  type CreateResearchProjectFormValues,
} from "@/schemas";
import { documentService } from "@/services/document.service";
import { researchService } from "@/services/research.service";
import { SCIENTIFIC_DOMAINS, type ScientificDomain } from "@/types";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Dialog } from "@/components/ui/dialog";
import { Input, Select, Textarea } from "@/components/ui/input";

export default function NewResearchPage() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [attachedFiles, setAttachedFiles] = useState<File[]>([]);
  const [pendingValues, setPendingValues] =
    useState<CreateResearchProjectFormValues | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<CreateResearchProjectFormValues>({
    resolver: zodResolver(createResearchProjectSchema),
    defaultValues: {
      domain: "Materials Science",
      startImmediately: true,
    },
  });

  const createMutation = useMutation({
    mutationFn: async (values: CreateResearchProjectFormValues) => {
      const objectives = values.objectivesText
        .split("\n")
        .map((line) => line.trim())
        .filter(Boolean);
      const keywords = values.keywordsText
        ? values.keywordsText
            .split(",")
            .map((k) => k.trim())
            .filter(Boolean)
        : [];
      const preferredDatasets = values.preferredDatasetsText
        ? values.preferredDatasetsText
            .split(",")
            .map((d) => d.trim())
            .filter(Boolean)
        : [];

      const project = await researchService.createProject({
        title: values.title,
        researchQuestion: values.researchQuestion,
        domain: values.domain as ScientificDomain,
        objectives,
        description: values.description,
        keywords,
        constraints: values.constraints || undefined,
        preferredDatasets,
        additionalInstructions: values.additionalInstructions || undefined,
        documentIds: [],
        startImmediately: values.startImmediately,
      });

      for (const file of attachedFiles) {
        await documentService.uploadDocument(file, project.id);
      }

      return project;
    },
    onSuccess: (project) => {
      toast.success(
        project.status === "running"
          ? "Research project created and multi-agent workflow initiated."
          : "Research project saved as draft."
      );
      setPendingValues(null);
      queryClient.invalidateQueries({ queryKey: ["projects"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard-overview"] });
      router.push(`/research/${project.id}`);
    },
    onError: (err: { message?: string }) => {
      toast.error(err?.message || "Failed to create research project.");
    },
  });

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(e.target.files ?? []);
    const validFiles: File[] = [];
    for (const file of files) {
      const check = validateResearchFile(file);
      if (!check.valid) {
        toast.error(`${file.name}: ${check.error}`);
      } else {
        validFiles.push(file);
      }
    }
    setAttachedFiles((prev) => [...prev, ...validFiles]);
  };

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div>
        <h2 className="text-xl font-bold text-slate-900 dark:text-slate-100">
          Initiate New Scientific Research
        </h2>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Define your research question, domain, objectives, and constraints for the GENESIS orchestration engine.
        </p>
      </div>

      <form
        onSubmit={handleSubmit((values) => setPendingValues(values))}
        className="space-y-6"
      >
        <Card>
          <CardHeader>
            <CardTitle>Core Scientific Specification</CardTitle>
            <CardDescription>
              Required parameters used by the literature, knowledge graph, and hypothesis agents.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div>
              <label
                htmlFor="title"
                className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300"
              >
                Research Project Title *
              </label>
              <Input
                id="title"
                placeholder="e.g., Solid-State Lithium-Ion Electrolyte Conductivity Screening"
                {...register("title")}
              />
              {errors.title && (
                <p className="mt-1 text-xs text-rose-500">{errors.title.message}</p>
              )}
            </div>

            <div>
              <label
                htmlFor="domain"
                className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300"
              >
                Scientific Domain *
              </label>
              <Select id="domain" {...register("domain")}>
                {SCIENTIFIC_DOMAINS.map((domain) => (
                  <option key={domain} value={domain}>
                    {domain}
                  </option>
                ))}
              </Select>
              {errors.domain && (
                <p className="mt-1 text-xs text-rose-500">{errors.domain.message}</p>
              )}
            </div>

            <div>
              <label
                htmlFor="researchQuestion"
                className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300"
              >
                Primary Research Question *
              </label>
              <Textarea
                id="researchQuestion"
                rows={3}
                placeholder="State the central scientific question to investigate..."
                {...register("researchQuestion")}
              />
              {errors.researchQuestion && (
                <p className="mt-1 text-xs text-rose-500">
                  {errors.researchQuestion.message}
                </p>
              )}
            </div>

            <div>
              <label
                htmlFor="objectivesText"
                className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300"
              >
                Research Objectives (one per line) *
              </label>
              <Textarea
                id="objectivesText"
                rows={4}
                placeholder={
                  "Survey 2020-2026 peer-reviewed benchmarks\nConstruct crystal-property knowledge graph\nScreen candidate stoichiometries"
                }
                {...register("objectivesText")}
              />
              {errors.objectivesText && (
                <p className="mt-1 text-xs text-rose-500">
                  {errors.objectivesText.message}
                </p>
              )}
            </div>

            <div>
              <label
                htmlFor="description"
                className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300"
              >
                Project Description *
              </label>
              <Textarea
                id="description"
                rows={3}
                placeholder="Provide methodology scope, background context, and expected outputs..."
                {...register("description")}
              />
              {errors.description && (
                <p className="mt-1 text-xs text-rose-500">
                  {errors.description.message}
                </p>
              )}
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Constraints, Datasets & Attachments</CardTitle>
            <CardDescription>
              Optional scientific boundaries and reference corpora.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label
                  htmlFor="keywordsText"
                  className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300"
                >
                  Keywords (comma-separated)
                </label>
                <Input
                  id="keywordsText"
                  placeholder="LLZO, garnet, ionic conductivity"
                  {...register("keywordsText")}
                />
              </div>
              <div>
                <label
                  htmlFor="preferredDatasetsText"
                  className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300"
                >
                  Preferred Datasets (comma-separated)
                </label>
                <Input
                  id="preferredDatasetsText"
                  placeholder="Materials Project, NOMAD"
                  {...register("preferredDatasetsText")}
                />
              </div>
            </div>

            <div>
              <label
                htmlFor="constraints"
                className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300"
              >
                Research Constraints
              </label>
              <Input
                id="constraints"
                placeholder="e.g., Exclude heavy metals (Pb, Cd); sintering temperature <= 1150 C"
                {...register("constraints")}
              />
            </div>

            <div>
              <label
                htmlFor="additionalInstructions"
                className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300"
              >
                Additional Instructions
              </label>
              <Textarea
                id="additionalInstructions"
                rows={2}
                placeholder="Any specific evaluation criteria or citation formatting preferences..."
                {...register("additionalInstructions")}
              />
            </div>

            <div>
              <label
                htmlFor="attachments"
                className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300"
              >
                Attach Seed Papers or Datasets (PDF, CSV, JSON, TXT, BIB — max 25 MB)
              </label>
              <label
                htmlFor="attachments"
                className="flex cursor-pointer items-center justify-center gap-2 rounded-lg border border-dashed border-slate-300 px-4 py-5 text-sm text-slate-500 transition-colors hover:border-sky-500 hover:text-sky-600 dark:border-slate-700 dark:text-slate-400"
              >
                <FileUp className="h-4 w-4" />
                <span>Select files to attach to this research project</span>
                <input
                  id="attachments"
                  type="file"
                  multiple
                  accept=".pdf,.csv,.json,.txt,.bib"
                  onChange={handleFileChange}
                  className="hidden"
                />
              </label>
              {attachedFiles.length > 0 && (
                <ul className="mt-2 space-y-1 text-xs text-slate-600 dark:text-slate-300">
                  {attachedFiles.map((f, idx) => (
                    <li key={`${f.name}-${idx}`} className="flex items-center justify-between">
                      <span>{f.name}</span>
                      <button
                        type="button"
                        onClick={() =>
                          setAttachedFiles((prev) => prev.filter((_, i) => i !== idx))
                        }
                        className="text-rose-500 hover:underline"
                      >
                        Remove
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <label className="flex items-center gap-2.5 pt-1 text-sm text-slate-700 dark:text-slate-300">
              <input
                type="checkbox"
                {...register("startImmediately")}
                className="h-4 w-4 rounded border-slate-300 accent-sky-600"
              />
              <span>Initiate multi-agent research workflow immediately upon creation</span>
            </label>
          </CardContent>
        </Card>

        <div className="flex justify-end gap-3">
          <Button type="button" variant="outline" onClick={() => router.back()}>
            Cancel
          </Button>
          <Button type="submit" size="lg">
            <Sparkles className="h-4 w-4" />
            Review & Create Project
          </Button>
        </div>
      </form>

      {/* Confirmation Dialog before starting workflow */}
      <Dialog
        open={!!pendingValues}
        onOpenChange={(open) => !open && setPendingValues(null)}
        title="Confirm Research Workflow Submission"
        description="Verify your scientific parameters before dispatching to the GENESIS orchestration engine."
      >
        {pendingValues && (
          <div className="space-y-4 text-sm">
            <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 dark:border-slate-800 dark:bg-slate-950">
              <p className="font-semibold text-slate-900 dark:text-slate-100">
                {pendingValues.title}
              </p>
              <p className="mt-1 text-xs text-sky-600 dark:text-sky-400">
                Domain: {pendingValues.domain}
              </p>
              <p className="mt-2 text-xs text-slate-600 dark:text-slate-300">
                {pendingValues.researchQuestion}
              </p>
              <p className="mt-2 text-xs text-slate-500">
                Mode:{" "}
                {pendingValues.startImmediately
                  ? "Create & Start Multi-Agent Workflow"
                  : "Save as Draft"}
              </p>
            </div>

            <div className="flex justify-end gap-2">
              <Button variant="outline" onClick={() => setPendingValues(null)}>
                Edit Parameters
              </Button>
              <Button
                disabled={createMutation.isPending}
                onClick={() => createMutation.mutate(pendingValues)}
              >
                {createMutation.isPending ? "Submitting..." : "Confirm & Submit"}
                <ArrowRight className="h-4 w-4" />
              </Button>
            </div>
          </div>
        )}
      </Dialog>
    </div>
  );
}
