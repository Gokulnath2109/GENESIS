import { env } from "@/config/env";
import { apiClient } from "./api-client";
import { mockAdapter } from "./mock/mock-adapter";
import type {
  CreateResearchProjectRequest,
  DashboardOverviewResponse,
  ResearchProject,
  UpdateResearchProjectRequest,
} from "@/types";

export const researchService = {
  async getDashboardOverview(): Promise<DashboardOverviewResponse> {
    if (env.enableMockMode) {
      return mockAdapter.getDashboardOverview();
    }
    const { data } = await apiClient.get<DashboardOverviewResponse>("/dashboard/overview");
    return data;
  },

  async listProjects(): Promise<ResearchProject[]> {
    if (env.enableMockMode) {
      return mockAdapter.listProjects();
    }
    const { data } = await apiClient.get<ResearchProject[]>("/projects");
    return data;
  },

  async getProject(id: string): Promise<ResearchProject> {
    if (env.enableMockMode) {
      return mockAdapter.getProject(id);
    }
    const { data } = await apiClient.get<ResearchProject>(`/projects/${id}`);
    return data;
  },

  async createProject(payload: CreateResearchProjectRequest): Promise<ResearchProject> {
    if (env.enableMockMode) {
      return mockAdapter.createProject(payload);
    }
    const { data } = await apiClient.post<ResearchProject>("/projects", payload);
    return data;
  },

  async updateProject(
    id: string,
    payload: UpdateResearchProjectRequest
  ): Promise<ResearchProject> {
    if (env.enableMockMode) {
      return mockAdapter.updateProject(id, payload);
    }
    const { data } = await apiClient.patch<ResearchProject>(`/projects/${id}`, payload);
    return data;
  },

  async deleteProject(id: string): Promise<void> {
    if (env.enableMockMode) {
      return mockAdapter.deleteProject(id);
    }
    await apiClient.delete(`/projects/${id}`);
  },

  async startWorkflow(projectId: string): Promise<ResearchProject> {
    if (env.enableMockMode) {
      return mockAdapter.startWorkflow(projectId);
    }
    const { data } = await apiClient.post<ResearchProject>(
      `/projects/${projectId}/workflow/start`
    );
    return data;
  },
};
