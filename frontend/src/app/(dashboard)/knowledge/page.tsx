"use client";

import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  Background,
  Controls,
  MarkerType,
  ReactFlow,
  type Edge,
  type Node,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { Info, Search } from "lucide-react";
import { knowledgeService } from "@/services/knowledge.service";
import type { KnowledgeNode } from "@/types";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input, Select } from "@/components/ui/input";
import { ErrorPanel, LoadingPanel } from "@/components/ui/state-panels";

export default function KnowledgeExplorerPage() {
  const [search, setSearch] = useState("");
  const [entityFilter, setEntityFilter] = useState("all");
  const [selectedNode, setSelectedNode] = useState<KnowledgeNode | null>(null);

  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: ["knowledge-graph"],
    queryFn: () => knowledgeService.getGraph(),
  });

  const filteredNodes = useMemo(() => {
    const nodes = data?.nodes ?? [];
    return nodes.filter((n) => {
      const matchesType = entityFilter === "all" || n.entityType === entityFilter;
      const matchesSearch =
        !search.trim() ||
        n.label.toLowerCase().includes(search.toLowerCase()) ||
        n.summary.toLowerCase().includes(search.toLowerCase());
      return matchesType && matchesSearch;
    });
  }, [data, entityFilter, search]);

  const flowNodes: Node[] = useMemo(
    () =>
      filteredNodes.map((n) => ({
        id: n.id,
        position: n.position,
        data: { label: `${n.label} (${n.entityType})` },
        style: {
          borderRadius: "10px",
          border: "1px solid #0ea5e9",
          padding: "8px 12px",
          fontSize: "12px",
          fontWeight: 600,
        },
      })),
    [filteredNodes]
  );

  const flowEdges: Edge[] = useMemo(() => {
    const visibleIds = new Set(filteredNodes.map((n) => n.id));
    return (data?.edges ?? [])
      .filter((e) => visibleIds.has(e.source) && visibleIds.has(e.target))
      .map((e) => ({
        id: e.id,
        source: e.source,
        target: e.target,
        label: e.relationship,
        markerEnd: { type: MarkerType.ArrowClosed, color: "#0ea5e9" },
        style: { stroke: "#0ea5e9" },
      }));
  }, [data, filteredNodes]);

  if (isLoading) return <LoadingPanel label="Loading scientific knowledge graph..." />;
  if (isError || !data) {
    return (
      <ErrorPanel
        message={(error as { message?: string })?.message || "Failed to load knowledge graph."}
        onRetry={() => refetch()}
      />
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-slate-900 dark:text-slate-100">
          Knowledge Explorer
        </h2>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Inspect extracted scientific entities, typed relationships, and source paper provenance.
        </p>
      </div>

      {!data.moduleAvailable && (
        <div className="flex items-start gap-3 rounded-xl border border-sky-200 bg-sky-50 p-4 text-sm text-sky-900 dark:border-sky-900/60 dark:bg-sky-950/40 dark:text-sky-200">
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-sky-500" />
          <div>
            <p className="font-semibold">Integration-Ready Interface (Module 02 Pending)</p>
            <p className="mt-0.5 text-xs opacity-90">
              Live knowledge graph construction will connect to the GENESIS Knowledge Engine endpoint (<code className="font-mono">/knowledge/graph</code>). Displaying sample structural fixtures in mock mode.
            </p>
          </div>
        </div>
      )}

      <div className="flex flex-col gap-3 sm:flex-row">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <Input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search compounds, methods, concepts..."
            className="pl-9"
          />
        </div>
        <Select
          value={entityFilter}
          onChange={(e) => setEntityFilter(e.target.value)}
          className="sm:w-52"
          aria-label="Filter by entity type"
        >
          <option value="all">All Entity Types</option>
          <option value="compound">Compound</option>
          <option value="method">Method</option>
          <option value="metric">Metric</option>
          <option value="concept">Concept</option>
        </Select>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="h-[420px] overflow-hidden rounded-xl border border-slate-200 bg-slate-50 lg:col-span-2 dark:border-slate-800 dark:bg-slate-950">
          <ReactFlow
            nodes={flowNodes}
            edges={flowEdges}
            fitView
            onNodeClick={(_, node) => {
              const found = data.nodes.find((n) => n.id === node.id);
              if (found) setSelectedNode(found);
            }}
          >
            <Background gap={18} size={1} />
            <Controls />
          </ReactFlow>
        </div>

        <Card>
          <CardHeader>
            <CardTitle>Entity & Relationship Inspector</CardTitle>
            <CardDescription>
              Click any node in the graph to view provenance
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {selectedNode ? (
              <>
                <div className="flex items-center justify-between gap-2">
                  <p className="font-semibold text-slate-900 dark:text-slate-100">
                    {selectedNode.label}
                  </p>
                  <Badge variant="info">{selectedNode.entityType}</Badge>
                </div>
                <p className="text-sm text-slate-600 dark:text-slate-300">
                  {selectedNode.summary}
                </p>
                <div>
                  <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                    Paper References
                  </p>
                  <ul className="mt-1.5 list-disc space-y-1 pl-4 text-xs text-slate-600 dark:text-slate-300">
                    {selectedNode.paperReferences.map((ref) => (
                      <li key={ref}>{ref}</li>
                    ))}
                  </ul>
                </div>
              </>
            ) : (
              <p className="text-sm text-slate-500">
                Select a knowledge node to inspect its definition and paper citations.
              </p>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
