import { env } from "@/config/env";
import { apiClient } from "./api-client";
import { mockAdapter } from "./mock/mock-adapter";
import type { AgentStatus, AgentWorkflowResponse } from "@/types";

export const agentService = {
  async getWorkflow(projectId: string): Promise<AgentWorkflowResponse> {
    if (env.enableMockMode) {
      return mockAdapter.getAgentWorkflow(projectId);
    }
    const { data } = await apiClient.get<AgentWorkflowResponse>(
      `/projects/${projectId}/agents/workflow`
    );
    return data;
  },

  async submitHumanReviewDecision(
    projectId: string,
    agentId: string,
    decision: "approve" | "reject"
  ): Promise<void> {
    if (env.enableMockMode) {
      const nextStatus: AgentStatus = decision === "approve" ? "completed" : "failed";
      return mockAdapter.updateAgentStatus(agentId, nextStatus);
    }
    await apiClient.post(`/projects/${projectId}/agents/${agentId}/review`, {
      decision,
    });
  },

  /**
   * Subscribes to live agent workflow updates via Server-Sent Events (SSE)
   * when running against a live FastAPI backend.
   * In mock mode, returns a no-op cleanup without simulating fake live events.
   */
  subscribeToWorkflowEvents(
    projectId: string,
    onUpdate: (workflow: AgentWorkflowResponse) => void,
    onError?: (error: Event) => void
  ): () => void {
    if (env.enableMockMode || typeof window === "undefined") {
      return () => {};
    }

    const eventSource = new EventSource(
      `${env.apiBaseUrl}/projects/${projectId}/agents/stream`,
      { withCredentials: true }
    );

    eventSource.onmessage = (event) => {
      try {
        const parsed = JSON.parse(event.data) as AgentWorkflowResponse;
        onUpdate(parsed);
      } catch {
        // Ignore malformed heartbeat frames
      }
    };

    eventSource.onerror = (err) => {
      onError?.(err);
    };

    return () => {
      eventSource.close();
    };
  },
};
