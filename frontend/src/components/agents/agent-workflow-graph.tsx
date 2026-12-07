"use client";

import { useMemo } from "react";
import {
  Background,
  Controls,
  Handle,
  MarkerType,
  MiniMap,
  Position,
  ReactFlow,
  type Edge,
  type Node,
  type NodeProps,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import type { AgentNodeRecord, AgentWorkflowEdge } from "@/types";
import { AgentStatusBadge } from "@/components/layout/status-badge";
import { cn } from "@/utils/cn";

type AgentNodeData = {
  record: AgentNodeRecord;
  selected: boolean;
};

function AgentFlowNode({ data }: NodeProps<Node<AgentNodeData>>) {
  const { record, selected } = data;

  return (
    <div
      className={cn(
        "w-64 rounded-xl border bg-white p-3.5 shadow-sm transition-all dark:bg-slate-900",
        selected
          ? "border-sky-500 ring-2 ring-sky-500/30"
          : "border-slate-200 hover:border-slate-300 dark:border-slate-700 dark:hover:border-slate-600",
        record.status === "failed" && "border-rose-400 dark:border-rose-700",
        record.status === "requires_human_review" &&
          "border-amber-400 dark:border-amber-600"
      )}
    >
      <Handle
        type="target"
        position={Position.Left}
        className="!h-2.5 !w-2.5 !bg-sky-500"
      />
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="truncate text-xs font-bold text-slate-900 dark:text-slate-100">
            {record.name}
          </p>
          <p className="truncate text-[11px] text-slate-500 dark:text-slate-400">
            {record.role}
          </p>
        </div>
        <AgentStatusBadge status={record.status} />
      </div>
      <p className="mt-2 line-clamp-2 text-[11px] text-slate-600 dark:text-slate-300">
        {record.currentTask}
      </p>
      <p className="mt-2 font-mono text-[10px] text-slate-400">{record.id}</p>
      <Handle
        type="source"
        position={Position.Right}
        className="!h-2.5 !w-2.5 !bg-sky-500"
      />
    </div>
  );
}

const nodeTypes = {
  agentNode: AgentFlowNode,
};

export function AgentWorkflowGraph({
  nodes,
  edges,
  selectedAgentId,
  onSelectAgent,
}: {
  nodes: AgentNodeRecord[];
  edges: AgentWorkflowEdge[];
  selectedAgentId: string | null;
  onSelectAgent: (agent: AgentNodeRecord) => void;
}) {
  const flowNodes: Node<AgentNodeData>[] = useMemo(
    () =>
      nodes.map((record) => ({
        id: record.id,
        type: "agentNode",
        position: record.position,
        data: {
          record,
          selected: record.id === selectedAgentId,
        },
      })),
    [nodes, selectedAgentId]
  );

  const flowEdges: Edge[] = useMemo(
    () =>
      edges.map((edge) => ({
        id: edge.id,
        source: edge.source,
        target: edge.target,
        label: edge.label,
        animated: false,
        markerEnd: {
          type: MarkerType.ArrowClosed,
          color: "#0ea5e9",
        },
        style: { stroke: "#0ea5e9", strokeWidth: 1.5 },
        labelStyle: { fontSize: 10, fill: "#64748b" },
      })),
    [edges]
  );

  return (
    <div className="h-[460px] w-full overflow-hidden rounded-xl border border-slate-200 bg-slate-50 dark:border-slate-800 dark:bg-slate-950">
      <ReactFlow
        nodes={flowNodes}
        edges={flowEdges}
        nodeTypes={nodeTypes}
        fitView
        onNodeClick={(_, node) => {
          const found = nodes.find((n) => n.id === node.id);
          if (found) onSelectAgent(found);
        }}
      >
        <Background gap={18} size={1} color="rgba(148,163,184,0.22)" />
        <Controls />
        <MiniMap
          nodeColor={() => "#0ea5e9"}
          maskColor="rgba(15, 23, 42, 0.25)"
          className="!bg-white/80 dark:!bg-slate-900/80"
        />
      </ReactFlow>
    </div>
  );
}
