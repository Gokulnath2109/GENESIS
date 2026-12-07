import { env } from "@/config/env";
import { apiClient } from "./api-client";
import { mockAdapter } from "./mock/mock-adapter";
import type { ExperimentRecord } from "@/types";

export const experimentService = {
  async listExperiments(projectId?: string): Promise<ExperimentRecord[]> {
    if (env.enableMockMode) {
      return mockAdapter.listExperiments(projectId);
    }
    const { data } = await apiClient.get<ExperimentRecord[]>("/experiments", {
      params: projectId ? { project_id: projectId } : undefined,
    });
    return data;
  },
};
