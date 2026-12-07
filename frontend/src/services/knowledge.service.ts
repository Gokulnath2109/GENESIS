import { env } from "@/config/env";
import { apiClient } from "./api-client";
import { mockAdapter } from "./mock/mock-adapter";
import type { KnowledgeGraphResponse } from "@/types";

export const knowledgeService = {
  async getGraph(projectId?: string): Promise<KnowledgeGraphResponse> {
    if (env.enableMockMode) {
      return mockAdapter.getKnowledgeGraph(projectId);
    }
    const { data } = await apiClient.get<KnowledgeGraphResponse>("/knowledge/graph", {
      params: projectId ? { project_id: projectId } : undefined,
    });
    return data;
  },
};
