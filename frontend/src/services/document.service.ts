import { env } from "@/config/env";
import { apiClient } from "./api-client";
import { mockAdapter } from "./mock/mock-adapter";
import type { ResearchDocument } from "@/types";

export const documentService = {
  async listDocuments(projectId?: string): Promise<ResearchDocument[]> {
    if (env.enableMockMode) {
      return mockAdapter.listDocuments(projectId);
    }
    const { data } = await apiClient.get<ResearchDocument[]>("/documents", {
      params: projectId ? { project_id: projectId } : undefined,
    });
    return data;
  },

  async uploadDocument(
    file: File,
    projectId?: string,
    onProgress?: (percent: number) => void
  ): Promise<ResearchDocument> {
    if (env.enableMockMode) {
      return mockAdapter.uploadDocument(file, projectId, onProgress);
    }
    const formData = new FormData();
    formData.append("file", file);
    if (projectId) {
      formData.append("project_id", projectId);
    }

    const { data } = await apiClient.post<ResearchDocument>("/documents/upload", formData, {
      headers: { "Content-Type": "multipart/form-data" },
      onUploadProgress: (progressEvent) => {
        if (progressEvent.total && onProgress) {
          const percent = Math.round((progressEvent.loaded * 100) / progressEvent.total);
          onProgress(percent);
        }
      },
    });
    return data;
  },

  async deleteDocument(id: string): Promise<void> {
    if (env.enableMockMode) {
      return mockAdapter.deleteDocument(id);
    }
    await apiClient.delete(`/documents/${id}`);
  },
};
