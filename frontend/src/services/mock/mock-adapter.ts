import type {
  AgentStatus,
  AgentWorkflowResponse,
  ApiHealthStatus,
  AuthSession,
  CreateResearchProjectRequest,
  DashboardOverviewResponse,
  DocumentStatus,
  ExperimentRecord,
  HypothesisRecord,
  KnowledgeGraphResponse,
  LoginRequest,
  NotificationItem,
  NotificationPreferences,
  RegisterRequest,
  ResearchDocument,
  ResearchProject,
  ResearchReport,
  UpdateResearchProjectRequest,
  User,
} from "@/types";
import {
  MOCK_ACTIVITY,
  MOCK_AGENT_EDGES,
  MOCK_AGENT_NODES,
  MOCK_ANALYTICS,
  MOCK_DOCUMENTS,
  MOCK_EXPERIMENTS,
  MOCK_HYPOTHESES,
  MOCK_KNOWLEDGE_EDGES,
  MOCK_KNOWLEDGE_NODES,
  MOCK_NOTIFICATION_PREFS,
  MOCK_NOTIFICATIONS,
  MOCK_PROJECTS,
  MOCK_REPORTS,
  MOCK_USER,
} from "./mock-data";

const delay = (ms = 220) => new Promise((resolve) => setTimeout(resolve, ms));

let userState: User = { ...MOCK_USER };
let projectsState: ResearchProject[] = [...MOCK_PROJECTS];
let agentNodesState = [...MOCK_AGENT_NODES];
let documentsState: ResearchDocument[] = [...MOCK_DOCUMENTS];
const reportsState: ResearchReport[] = [...MOCK_REPORTS];
let notificationsState: NotificationItem[] = [...MOCK_NOTIFICATIONS];
let notificationPrefsState: NotificationPreferences = { ...MOCK_NOTIFICATION_PREFS };

export const mockAdapter = {
  async login(payload: LoginRequest): Promise<AuthSession> {
    await delay(300);
    if (!payload.email.includes("@")) {
      throw { status: 400, code: "INVALID_EMAIL", message: "Invalid email format." };
    }
    const expiresAt = new Date(Date.now() + 24 * 60 * 60 * 1000).toISOString();
    return {
      accessToken: "mock-dev-jwt-token-genesis-module-01",
      refreshToken: "mock-dev-refresh-token",
      expiresAt,
      user: { ...userState, email: payload.email },
    };
  },

  async register(payload: RegisterRequest): Promise<AuthSession> {
    await delay(350);
    const initials = payload.fullName
      .split(" ")
      .filter(Boolean)
      .slice(0, 2)
      .map((part) => part[0]?.toUpperCase() ?? "")
      .join("");
    userState = {
      id: `usr-${Date.now()}`,
      email: payload.email,
      fullName: payload.fullName,
      institution: payload.institution || "Independent Researcher",
      role: "researcher",
      avatarInitials: initials || "GR",
      createdAt: new Date().toISOString(),
    };
    const expiresAt = new Date(Date.now() + 24 * 60 * 60 * 1000).toISOString();
    return {
      accessToken: "mock-dev-jwt-token-genesis-module-01",
      expiresAt,
      user: userState,
    };
  },

  async forgotPassword(): Promise<{ message: string }> {
    await delay(250);
    return {
      message:
        "[Mock Mode] If an account exists for that email, a password reset token has been dispatched.",
    };
  },

  async resetPassword(): Promise<{ message: string }> {
    await delay(250);
    return { message: "[Mock Mode] Password updated successfully." };
  },

  async getProfile(): Promise<User> {
    await delay(150);
    return { ...userState };
  },

  async updateProfile(patch: Partial<Pick<User, "fullName" | "institution">>): Promise<User> {
    await delay(200);
    userState = { ...userState, ...patch };
    return { ...userState };
  },

  async getDashboardOverview(): Promise<DashboardOverviewResponse> {
    await delay(220);
    const activeProjects = projectsState.filter((p) => p.status === "running").length;
    const completedTasks = agentNodesState.filter((a) => a.status === "completed").length + 24;
    return {
      totalProjects: projectsState.length,
      activeProjects,
      completedTasks,
      totalReports: reportsState.length,
      recentProjects: projectsState.slice(0, 5),
      recentActivity: MOCK_ACTIVITY,
      recentReports: reportsState,
      workflowAnalytics: MOCK_ANALYTICS,
      agentSummary: {
        running: agentNodesState.filter((a) => a.status === "running").length,
        waiting: agentNodesState.filter((a) => a.status === "waiting").length,
        completed: agentNodesState.filter((a) => a.status === "completed").length,
        failed: agentNodesState.filter((a) => a.status === "failed").length,
        requiresHumanReview: agentNodesState.filter(
          (a) => a.status === "requires_human_review"
        ).length,
      },
    };
  },

  async listProjects(): Promise<ResearchProject[]> {
    await delay(200);
    return [...projectsState];
  },

  async getProject(id: string): Promise<ResearchProject> {
    await delay(180);
    const found = projectsState.find((p) => p.id === id);
    if (!found) {
      throw { status: 404, code: "NOT_FOUND", message: `Research project ${id} not found.` };
    }
    return { ...found };
  },

  async createProject(payload: CreateResearchProjectRequest): Promise<ResearchProject> {
    await delay(300);
    const now = new Date().toISOString();
    const created: ResearchProject = {
      id: `prj-${String(projectsState.length + 1).padStart(3, "0")}`,
      title: payload.title,
      researchQuestion: payload.researchQuestion,
      domain: payload.domain,
      objectives: payload.objectives,
      description: payload.description,
      keywords: payload.keywords ?? [],
      constraints: payload.constraints,
      preferredDatasets: payload.preferredDatasets ?? [],
      additionalInstructions: payload.additionalInstructions,
      status: payload.startImmediately ? "running" : "draft",
      currentStage: payload.startImmediately
        ? "Literature Retrieval Initiated"
        : "Draft Saved",
      progressPercent: payload.startImmediately ? 10 : 0,
      documentCount: payload.documentIds?.length ?? 0,
      activeAgentCount: payload.startImmediately ? 1 : 0,
      createdAt: now,
      updatedAt: now,
    };
    projectsState = [created, ...projectsState];
    return created;
  },

  async updateProject(
    id: string,
    payload: UpdateResearchProjectRequest
  ): Promise<ResearchProject> {
    await delay(220);
    const idx = projectsState.findIndex((p) => p.id === id);
    if (idx === -1) {
      throw { status: 404, code: "NOT_FOUND", message: `Research project ${id} not found.` };
    }
    projectsState[idx] = {
      ...projectsState[idx],
      ...payload,
      updatedAt: new Date().toISOString(),
    };
    return { ...projectsState[idx] };
  },

  async deleteProject(id: string): Promise<void> {
    await delay(200);
    projectsState = projectsState.filter((p) => p.id !== id);
  },

  async startWorkflow(projectId: string): Promise<ResearchProject> {
    await delay(250);
    const idx = projectsState.findIndex((p) => p.id === projectId);
    if (idx === -1) {
      throw { status: 404, code: "NOT_FOUND", message: `Research project ${projectId} not found.` };
    }
    projectsState[idx] = {
      ...projectsState[idx],
      status: "running",
      currentStage: "Multi-Agent Orchestration Active",
      activeAgentCount: Math.max(projectsState[idx].activeAgentCount, 2),
      updatedAt: new Date().toISOString(),
    };
    return { ...projectsState[idx] };
  },

  async getAgentWorkflow(projectId: string): Promise<AgentWorkflowResponse> {
    await delay(200);
    const project = projectsState.find((p) => p.id === projectId) ?? projectsState[0];
    return {
      projectId: project?.id ?? projectId,
      projectTitle: project?.title ?? "Selected Research Project",
      workflowStatus: project?.status ?? "running",
      nodes: agentNodesState.map((n) => ({ ...n })),
      edges: MOCK_AGENT_EDGES,
      lastUpdatedAt: new Date().toISOString(),
    };
  },

  async updateAgentStatus(agentId: string, status: AgentStatus): Promise<void> {
    await delay(180);
    agentNodesState = agentNodesState.map((node) =>
      node.id === agentId
        ? {
            ...node,
            status,
            completedAt: status === "completed" ? new Date().toISOString() : node.completedAt,
          }
        : node
    );
  },

  async listDocuments(projectId?: string): Promise<ResearchDocument[]> {
    await delay(180);
    if (projectId) {
      return documentsState.filter((d) => d.projectId === projectId);
    }
    return [...documentsState];
  },

  async uploadDocument(
    file: File,
    projectId?: string,
    onProgress?: (percent: number) => void
  ): Promise<ResearchDocument> {
    for (const pct of [25, 60, 90, 100]) {
      onProgress?.(pct);
      await delay(90);
    }
    const newDoc: ResearchDocument = {
      id: `doc-${Date.now()}`,
      projectId: projectId || projectsState[0]?.id,
      fileName: file.name,
      fileType: file.type || "application/octet-stream",
      fileSizeBytes: file.size,
      status: "uploaded" as DocumentStatus,
      uploadedAt: new Date().toISOString(),
      uploadedBy: userState.fullName,
      errorMessage: null,
    };
    documentsState = [newDoc, ...documentsState];
    return newDoc;
  },

  async deleteDocument(id: string): Promise<void> {
    await delay(180);
    documentsState = documentsState.filter((d) => d.id !== id);
  },

  async getKnowledgeGraph(projectId?: string): Promise<KnowledgeGraphResponse> {
    await delay(200);
    return {
      projectId,
      moduleAvailable: false,
      nodes: MOCK_KNOWLEDGE_NODES,
      edges: MOCK_KNOWLEDGE_EDGES,
    };
  },

  async listHypotheses(projectId?: string): Promise<HypothesisRecord[]> {
    await delay(180);
    if (projectId) {
      return MOCK_HYPOTHESES.filter((h) => h.projectId === projectId);
    }
    return [...MOCK_HYPOTHESES];
  },

  async listExperiments(projectId?: string): Promise<ExperimentRecord[]> {
    await delay(180);
    if (projectId) {
      return MOCK_EXPERIMENTS.filter((e) => e.projectId === projectId);
    }
    return [...MOCK_EXPERIMENTS];
  },

  async listReports(projectId?: string): Promise<ResearchReport[]> {
    await delay(180);
    if (projectId) {
      return reportsState.filter((r) => r.projectId === projectId);
    }
    return [...reportsState];
  },

  async listNotifications(): Promise<NotificationItem[]> {
    await delay(120);
    return [...notificationsState];
  },

  async markNotificationRead(id: string): Promise<void> {
    await delay(100);
    notificationsState = notificationsState.map((n) =>
      n.id === id ? { ...n, read: true } : n
    );
  },

  async getNotificationPreferences(): Promise<NotificationPreferences> {
    await delay(120);
    return { ...notificationPrefsState };
  },

  async updateNotificationPreferences(
    prefs: NotificationPreferences
  ): Promise<NotificationPreferences> {
    await delay(150);
    notificationPrefsState = { ...prefs };
    return { ...notificationPrefsState };
  },

  async getApiHealth(apiBaseUrl: string): Promise<ApiHealthStatus> {
    await delay(120);
    return {
      connected: true,
      mode: "mock",
      apiBaseUrl,
      latencyMs: 12,
      checkedAt: new Date().toISOString(),
      message:
        "Development Mock Adapter active. Switch NEXT_PUBLIC_ENABLE_MOCK_MODE=false to connect to FastAPI.",
    };
  },
};
