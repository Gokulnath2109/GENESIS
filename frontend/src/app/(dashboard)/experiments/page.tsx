"use client";

import { useQuery } from "@tanstack/react-query";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Info, TestTubes } from "lucide-react";
import { experimentService } from "@/services/experiment.service";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { EmptyPanel, ErrorPanel, LoadingPanel } from "@/components/ui/state-panels";

export default function ExperimentStudioPage() {
  const {
    data: experiments = [],
    isLoading,
    isError,
    error,
    refetch,
  } = useQuery({
    queryKey: ["experiments"],
    queryFn: () => experimentService.listExperiments(),
  });

  if (isLoading) return <LoadingPanel label="Loading experiment studio..." />;
  if (isError) {
    return (
      <ErrorPanel
        message={(error as { message?: string })?.message || "Failed to load experiments."}
        onRetry={() => refetch()}
      />
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-slate-900 dark:text-slate-100">
          Experiment Studio
        </h2>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Inspect computational simulation configurations, dataset provenance, execution logs, and reproducibility hashes.
        </p>
      </div>

      <div className="flex items-start gap-3 rounded-xl border border-sky-200 bg-sky-50 p-4 text-sm text-sky-900 dark:border-sky-900/60 dark:bg-sky-950/40 dark:text-sky-200">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-sky-500" />
        <div>
          <p className="font-semibold">Integration-Ready Interface (Module 04 Pending)</p>
          <p className="mt-0.5 text-xs opacity-90">
            Simulation orchestration connects to <code className="font-mono">/experiments</code> when the computational engine module is deployed.
          </p>
        </div>
      </div>

      {experiments.length === 0 ? (
        <EmptyPanel
          title="No computational experiments recorded"
          description="Executed simulations and validation runs will appear here."
        />
      ) : (
        <div className="space-y-6">
          {experiments.map((exp) => (
            <Card key={exp.id}>
              <CardHeader>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <TestTubes className="h-5 w-5 text-sky-500" />
                    <CardTitle>{exp.name}</CardTitle>
                  </div>
                  <Badge variant="success">{exp.status}</Badge>
                </div>
                <CardDescription>
                  Dataset: {exp.datasetName} • Reproducibility:{" "}
                  <span className="font-mono">{exp.reproducibilityHash}</span>
                </CardDescription>
              </CardHeader>
              <CardContent className="grid gap-6 lg:grid-cols-2">
                <div className="space-y-4">
                  <div>
                    <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                      Configuration Parameters
                    </p>
                    <div className="mt-2 grid grid-cols-2 gap-2 rounded-lg border border-slate-100 p-3 text-xs dark:border-slate-800">
                      {Object.entries(exp.configuration).map(([k, v]) => (
                        <div key={k}>
                          <span className="text-slate-400">{k}: </span>
                          <span className="font-mono font-semibold">{String(v)}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                  <div>
                    <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                      Execution Logs
                    </p>
                    <pre className="mt-2 overflow-x-auto rounded-lg bg-slate-950 p-3 font-mono text-[11px] text-slate-200">
                      {exp.logs.join("\n")}
                    </pre>
                  </div>
                </div>

                <div>
                  <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
                    Result Metrics (mS/cm)
                  </p>
                  <div className="h-56 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <LineChart data={exp.metrics}>
                        <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.2)" />
                        <XAxis dataKey="label" tick={{ fontSize: 12, fill: "#94a3b8" }} />
                        <YAxis tick={{ fontSize: 12, fill: "#94a3b8" }} />
                        <Tooltip />
                        <Line
                          type="monotone"
                          dataKey="value"
                          stroke="#0ea5e9"
                          strokeWidth={2}
                        />
                      </LineChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
