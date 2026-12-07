import { env } from "@/config/env";
import { apiClient } from "./api-client";
import { mockAdapter } from "./mock/mock-adapter";
import type { HypothesisRecord } from "@/types";

export const hypothesisService = {
  async listHypotheses(projectId?: string): Promise<HypothesisRecord[]> {
    if (env.enableMockMode) {
      return mockAdapter.listHypotheses(projectId);
    }
    const { data } = await apiClient.get<HypothesisRecord[]>("/hypotheses", {
      params: projectId ? { project_id: projectId } : undefined,
    });
    return data;
  },
};
