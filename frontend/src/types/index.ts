export type ScientificDomain =
  | "Materials Science"
  | "Biotechnology"
  | "Chemistry"
  | "Physics"
  | "Computer Science"
  | "Environmental Science"
  | "Other";

export const SCIENTIFIC_DOMAINS: ScientificDomain[] = [
  "Materials Science",
  "Biotechnology",
  "Chemistry",
  "Physics",
  "Computer Science",
  "Environmental Science",
  "Other",
];

export type ProjectStatus =
  | "draft"
  | "queued"
  | "running"
  | "paused"
  | "completed"
  | "failed";

export interface User {
  id: string;
  email: string;
  fullName: string;
  institution?: string;
  role: "researcher" | "principal_investigator" | "student" | "admin";
  avatarInitials: string;
  createdAt: string;
}

export interface AuthSession {
  accessToken: string;
  refreshToken?: string;
  expiresAt: string;
  user: User;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface RegisterRequest {
  fullName: string;
  email: string;
  institution?: string;
  password: string;
}

export interface ForgotPasswordRequest {
  email: string;
}

export interface ResetPasswordRequest {
  token: string;
  newPassword: string;
}

export interface ResearchProject {
  id: string;
  title: string;
  researchQuestion: string;
  domain: ScientificDomain;
  objectives: string[];
  description: string;
  keywords: string[];
  constraints?: string;
  preferredDatasets?: string[];
  additionalInstructions?: string;
  status: ProjectStatus;
  currentStage: string;
  progressPercent: number;
  documentCount: number;
  activeAgentCount: number;
  createdAt: string;
  updatedAt: string;
}

export interface CreateResearchProjectRequest {
  title: string;
  researchQuestion: string;
  domain: ScientificDomain;
  objectives: string[];
  description: string;
  keywords?: string[];
  constraints?: string;
  preferredDatasets?: string[];
  additionalInstructions?: string;
  documentIds?: string[];
  startImmediately?: boolean;
}

export interface UpdateResearchProjectRequest {
  title?: string;
  researchQuestion?: string;
  domain?: ScientificDomain;
  objectives?: string[];
  description?: string;
  keywords?: string[];
  constraints?: string;
  preferredDatasets?: string[];
  additionalInstructions?: string;
}

export type AgentStatus =
  | "idle"
  | "waiting"
  | "running"
  | "completed"
  | "failed"
  | "requires_human_review";

export interface AgentNodeRecord {
  id: string;
  projectId: string;
  name: string;
  role: string;
  responsibility: string;
  currentTask: string;
  status: AgentStatus;
  dependencies: string[];
  startedAt?: string | null;
  completedAt?: string | null;
  durationMs?: number | null;
  inputSummary?: string;
  outputSummary?: string;
  errorMessage?: string | null;
  position: { x: number; y: number };
}

export interface AgentWorkflowEdge {
  id: string;
  source: string;
  target: string;
  label?: string;
}

export interface AgentWorkflowResponse {
  projectId: string;
  projectTitle: string;
  workflowStatus: ProjectStatus;
  nodes: AgentNodeRecord[];
  edges: AgentWorkflowEdge[];
  lastUpdatedAt: string;
}

export type DocumentStatus = "uploaded" | "processing" | "processed" | "failed";

export interface ResearchDocument {
  id: string;
  projectId?: string;
  fileName: string;
  fileType: string;
  fileSizeBytes: number;
  status: DocumentStatus;
  uploadedAt: string;
  uploadedBy: string;
  pageCount?: number;
  errorMessage?: string | null;
}

export interface KnowledgeNode {
  id: string;
  label: string;
  entityType: "concept" | "compound" | "method" | "paper" | "organism" | "metric";
  summary: string;
  paperReferences: string[];
  position: { x: number; y: number };
}

export interface KnowledgeEdge {
  id: string;
  source: string;
  target: string;
  relationship: string;
  confidence?: number;
}

export interface KnowledgeGraphResponse {
  projectId?: string;
  moduleAvailable: boolean;
  nodes: KnowledgeNode[];
  edges: KnowledgeEdge[];
}

export interface HypothesisRecord {
  id: string;
  projectId: string;
  title: string;
  statement: string;
  variables: string[];
  proposedMethodology: string;
  supportingEvidence: string[];
  relatedPapers: string[];
  validationStatus: "pending" | "under_review" | "validated" | "refuted";
  criticFeedback?: string;
  createdAt: string;
}

export interface ExperimentRecord {
  id: string;
  projectId: string;
  name: string;
  configuration: Record<string, string | number | boolean>;
  datasetName: string;
  status: "queued" | "running" | "completed" | "failed";
  logs: string[];
  metrics: { label: string; value: number }[];
  reproducibilityHash: string;
  createdAt: string;
}

export type ReportValidationStatus = "draft" | "peer_review" | "validated" | "rejected";
export type ReportExportFormat = "pdf" | "docx";

export interface ResearchReport {
  id: string;
  projectId: string;
  projectTitle: string;
  title: string;
  summary: string;
  contentMarkdown: string;
  references: string[];
  status: "generating" | "ready" | "failed";
  validationStatus: ReportValidationStatus;
  supportedExports: ReportExportFormat[];
  createdAt: string;
}

export interface ActivityItem {
  id: string;
  projectId?: string;
  projectTitle?: string;
  actor: string;
  action: string;
  timestamp: string;
  severity: "info" | "success" | "warning" | "error";
}

export interface WorkflowAnalyticsPoint {
  date: string;
  completedTasks: number;
  failedTasks: number;
  activeWorkflows: number;
}

export interface DashboardOverviewResponse {
  totalProjects: number;
  activeProjects: number;
  completedTasks: number;
  totalReports: number;
  recentProjects: ResearchProject[];
  recentActivity: ActivityItem[];
  recentReports: ResearchReport[];
  workflowAnalytics: WorkflowAnalyticsPoint[];
  agentSummary: {
    running: number;
    waiting: number;
    completed: number;
    failed: number;
    requiresHumanReview: number;
  };
}

export interface NotificationItem {
  id: string;
  title: string;
  message: string;
  read: boolean;
  createdAt: string;
  href?: string;
}

export interface NotificationPreferences {
  emailAlerts: boolean;
  workflowCompletion: boolean;
  agentFailureAlerts: boolean;
  humanReviewRequired: boolean;
}

export interface ApiHealthStatus {
  connected: boolean;
  mode: "mock" | "live";
  apiBaseUrl: string;
  latencyMs?: number;
  checkedAt: string;
  message: string;
}

export interface ApiError {
  status: number;
  code: string;
  message: string;
  details?: Record<string, unknown>;
}
