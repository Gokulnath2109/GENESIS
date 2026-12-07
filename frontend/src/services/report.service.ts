import { env } from "@/config/env";
import { apiClient } from "./api-client";
import { mockAdapter } from "./mock/mock-adapter";
import type { ReportExportFormat, ResearchReport } from "@/types";

export const reportService = {
  async listReports(projectId?: string): Promise<ResearchReport[]> {
    if (env.enableMockMode) {
      return mockAdapter.listReports(projectId);
    }
    const { data } = await apiClient.get<ResearchReport[]>("/reports", {
      params: projectId ? { project_id: projectId } : undefined,
    });
    return data;
  },

  async downloadReport(report: ResearchReport, format: ReportExportFormat): Promise<void> {
    if (env.enableMockMode) {
      const content =
        format === "pdf"
          ? `PROJECT GENESIS [MOCK EXPORT]\nReport: ${report.title}\n\n${report.contentMarkdown}`
          : `${report.title}\n\n${report.contentMarkdown}`;
      const blob = new Blob([content], { type: "text/plain;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${report.id}.${format === "pdf" ? "txt" : "doc.txt"}`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      return;
    }

    const response = await apiClient.get<Blob>(`/reports/${report.id}/export`, {
      params: { format },
      responseType: "blob",
    });
    const url = URL.createObjectURL(response.data);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${report.id}.${format}`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  },
};
