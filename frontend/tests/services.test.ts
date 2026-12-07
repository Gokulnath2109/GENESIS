import { beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("@/config/env", () => ({
  env: {
    apiBaseUrl: "http://localhost:8000/api/v1",
    wsBaseUrl: "ws://localhost:8000/api/v1",
    enableMockMode: true,
    appName: "PROJECT GENESIS",
    appEnv: "test",
  },
}));

import { authService } from "@/services/auth.service";
import { researchService } from "@/services/research.service";
import { agentService } from "@/services/agent.service";
import { documentService } from "@/services/document.service";
import { reportService } from "@/services/report.service";
import { useAuthStore } from "@/stores/auth-store";

describe("API Services & Auth Store (Mock Adapter)", () => {
  beforeEach(() => {
    window.localStorage.clear();
    useAuthStore.getState().clearSession();
  });

  it("authenticates and hydrates/expires session properly", async () => {
    const session = await authService.login({
      email: "dr.elena.vance@genesis-coe.edu",
      password: "Password1",
    });
    expect(session.accessToken).toBeTruthy();
    useAuthStore.getState().setSession(session);
    expect(useAuthStore.getState().session?.user.email).toBe(
      "dr.elena.vance@genesis-coe.edu"
    );

    // Simulate expired session
    window.localStorage.setItem(
      "genesis_auth_session",
      JSON.stringify({
        ...session,
        expiresAt: new Date(Date.now() - 60_000).toISOString(),
      })
    );
    useAuthStore.getState().hydrate();
    expect(useAuthStore.getState().session).toBeNull();
  });

  it("creates and retrieves research projects", async () => {
    const created = await researchService.createProject({
      title: "Perovskite Bandgap Optimization",
      researchQuestion: "How does Br/I halide mixing affect stability?",
      domain: "Materials Science",
      objectives: ["Analyze degradation kinetics"],
      description: "Automated screening of mixed-halide perovskite absorbers.",
      startImmediately: true,
    });
    expect(created.id).toBeTruthy();
    expect(created.status).toBe("running");

    const list = await researchService.listProjects();
    expect(list.some((p) => p.id === created.id)).toBe(true);
  });

  it("retrieves agent workflow and updates human review decision", async () => {
    const workflow = await agentService.getWorkflow("prj-001");
    expect(workflow.nodes.length).toBeGreaterThan(0);
    expect(workflow.edges.length).toBeGreaterThan(0);

    await agentService.submitHumanReviewDecision("prj-001", "agt-critic-06", "approve");
    const updated = await agentService.getWorkflow("prj-001");
    const critic = updated.nodes.find((n) => n.id === "agt-critic-06");
    expect(critic?.status).toBe("completed");
  });

  it("uploads and lists research documents with uploaded status", async () => {
    const file = new File(["col1,col2\n1,2"], "dataset.csv", { type: "text/csv" });
    const uploaded = await documentService.uploadDocument(file, "prj-001");
    expect(uploaded.status).toBe("uploaded");
    expect(uploaded.fileName).toBe("dataset.csv");
  });

  it("lists research reports with supported export formats", async () => {
    const reports = await reportService.listReports();
    expect(reports.length).toBeGreaterThan(0);
    expect(reports[0].supportedExports).toContain("pdf");
  });
});
