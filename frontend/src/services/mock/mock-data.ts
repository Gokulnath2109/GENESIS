import type {
  ActivityItem,
  AgentNodeRecord,
  AgentWorkflowEdge,
  DocumentStatus,
  ExperimentRecord,
  HypothesisRecord,
  KnowledgeEdge,
  KnowledgeNode,
  NotificationItem,
  NotificationPreferences,
  ResearchDocument,
  ResearchProject,
  ResearchReport,
  User,
  WorkflowAnalyticsPoint,
} from "@/types";

export const MOCK_USER: User = {
  id: "usr-coe-001",
  email: "dr.elena.vance@genesis-coe.edu",
  fullName: "Dr. Elena Vance",
  institution: "Centre of Excellence for Autonomous Discovery",
  role: "principal_investigator",
  avatarInitials: "EV",
  createdAt: "2026-01-15T08:30:00Z",
};

export const MOCK_PROJECTS: ResearchProject[] = [
  {
    id: "prj-001",
    title: "Solid-State Lithium-Ion Electrolyte Conductivity Screening",
    researchQuestion:
      "Which garnet-type doped oxide compositions maximize room-temperature ionic conductivity while suppressing dendrite propagation?",
    domain: "Materials Science",
    objectives: [
      "Survey 2020-2026 LLZO doping literature and extract ionic conductivity benchmarks",
      "Construct a crystal-structure-to-conductivity knowledge graph",
      "Screen candidate Ta/Nb/Ga co-doped stoichiometries via DFT descriptors",
    ],
    description:
      "Multi-agent computational literature synthesis and descriptor-based screening of garnet-type solid electrolytes for next-generation high-energy-density batteries.",
    keywords: ["LLZO", "solid-state electrolyte", "ionic conductivity", "garnet", "dendrite"],
    constraints: "Exclude toxic heavy metals (Pb, Cd); target sintering temperature <= 1150 C.",
    preferredDatasets: ["Materials Project", "NOMAD", "Open Quantum Materials Database"],
    additionalInstructions: "Prioritize experimental synthesis reproducibility metrics.",
    status: "running",
    currentStage: "Evidence Validation & Hypothesis Ranking",
    progressPercent: 68,
    documentCount: 4,
    activeAgentCount: 3,
    createdAt: "2026-11-28T09:15:00Z",
    updatedAt: "2026-12-07T03:10:00Z",
  },
  {
    id: "prj-002",
    title: "CRISPR-Cas9 Off-Target Cleavage Modeling in Primary T-Cells",
    researchQuestion:
      "How do chromatin accessibility and epigenetic methylation patterns alter Cas9 off-target cleavage specificity in human primary T-cells?",
    domain: "Biotechnology",
    objectives: [
      "Aggregate GUIDE-seq and CHANGE-seq datasets from primary human T-cell studies",
      "Identify sequence-chromatin interaction gaps in existing scoring models",
      "Generate testable sgRNA design hypotheses for clinical-grade editing",
    ],
    description:
      "Systematic multi-agent evaluation of epigenetic determinants of CRISPR-Cas9 off-target activity in primary immune cells.",
    keywords: ["CRISPR-Cas9", "off-target", "GUIDE-seq", "chromatin", "T-cells"],
    constraints: "Focus on human hg38 reference assembly; exclude immortalized cell lines.",
    preferredDatasets: ["ENCODE", "GEO GSE145821"],
    status: "completed",
    currentStage: "Final Report Validated",
    progressPercent: 100,
    documentCount: 3,
    activeAgentCount: 0,
    createdAt: "2026-11-12T14:00:00Z",
    updatedAt: "2026-12-04T18:45:00Z",
  },
  {
    id: "prj-003",
    title: "Photocatalytic CO2 Reduction Over Cu-Single-Atom Catalysts",
    researchQuestion:
      "What coordination environments stabilize Cu-N4 single-atom sites for selective CO2-to-C2H4 photoreduction under visible light?",
    domain: "Chemistry",
    objectives: [
      "Extract turnover frequency and Faradaic efficiency data from recent catalysis papers",
      "Compare Cu-N3, Cu-N4, and Cu-O2 coordination motifs",
    ],
    description:
      "Investigation of single-atom copper catalysts anchored on carbon nitride supports for solar-driven CO2 valorization.",
    keywords: ["photocatalysis", "CO2 reduction", "single-atom catalyst", "Cu-N4"],
    status: "paused",
    currentStage: "Awaiting Human Review on Literature Corpus",
    progressPercent: 42,
    documentCount: 2,
    activeAgentCount: 1,
    createdAt: "2026-12-01T11:20:00Z",
    updatedAt: "2026-12-06T16:05:00Z",
  },
];

export const MOCK_AGENT_NODES: AgentNodeRecord[] = [
  {
    id: "agt-lit-01",
    projectId: "prj-001",
    name: "Literature Retriever",
    role: "Bibliographic Search & Triage",
    responsibility: "Query indexed scientific corpora and rank relevant peer-reviewed papers.",
    currentTask: "Completed retrieval of 142 LLZO electrolyte publications (2020-2026).",
    status: "completed",
    dependencies: [],
    startedAt: "2026-12-07T02:40:00Z",
    completedAt: "2026-12-07T02:44:12Z",
    durationMs: 252000,
    inputSummary: "Query: garnet LLZO ionic conductivity doping dendrite; Constraints: no Pb/Cd.",
    outputSummary: "142 papers ranked; 38 full-text PDFs queued for extraction.",
    errorMessage: null,
    position: { x: 40, y: 140 },
  },
  {
    id: "agt-parse-02",
    projectId: "prj-001",
    name: "Paper Understanding Agent",
    role: "Structured Claim & Table Extraction",
    responsibility: "Parse methodologies, stoichiometries, sintering temperatures, and metrics.",
    currentTask: "Completed extraction of 312 conductivity-temperature data points.",
    status: "completed",
    dependencies: ["agt-lit-01"],
    startedAt: "2026-12-07T02:44:15Z",
    completedAt: "2026-12-07T02:51:40Z",
    durationMs: 445000,
    inputSummary: "38 full-text PDFs + 2 uploaded CSV benchmark tables.",
    outputSummary: "312 structured experimental records normalized to S/cm at 298 K.",
    errorMessage: null,
    position: { x: 320, y: 60 },
  },
  {
    id: "agt-kg-03",
    projectId: "prj-001",
    name: "Knowledge Graph Builder",
    role: "Entity & Relationship Linking",
    responsibility: "Construct typed scientific knowledge graph across dopants and properties.",
    currentTask: "Linking Ga/Ta co-doping crystal phase transitions to grain-boundary resistance.",
    status: "running",
    dependencies: ["agt-parse-02"],
    startedAt: "2026-12-07T02:52:00Z",
    completedAt: null,
    durationMs: null,
    inputSummary: "312 normalized experimental records and Materials Project descriptors.",
    outputSummary: "Graph currently contains 418 nodes and 924 verified edges.",
    errorMessage: null,
    position: { x: 610, y: 60 },
  },
  {
    id: "agt-gap-04",
    projectId: "prj-001",
    name: "Research Gap & Hypothesis Agent",
    role: "Hypothesis Formulation",
    responsibility: "Identify under-explored stoichiometry regions and propose testable hypotheses.",
    currentTask: "Evaluating Li6.4La3Zr1.4Ta0.6O12 + 0.15 mol% Al2O3 sintering aid window.",
    status: "running",
    dependencies: ["agt-kg-03"],
    startedAt: "2026-12-07T03:01:00Z",
    completedAt: null,
    durationMs: null,
    inputSummary: "Knowledge graph subgraph + sintering constraint (<= 1150 C).",
    outputSummary: "Drafted 4 candidate hypotheses; awaiting critic review.",
    errorMessage: null,
    position: { x: 610, y: 240 },
  },
  {
    id: "agt-sim-05",
    projectId: "prj-001",
    name: "Simulation & Validation Agent",
    role: "Computational Screening",
    responsibility: "Execute bond-valence and NEB migration barrier checks on candidate lattices.",
    currentTask: "Waiting for finalized hypothesis parameter bounds.",
    status: "waiting",
    dependencies: ["agt-gap-04"],
    startedAt: null,
    completedAt: null,
    durationMs: null,
    inputSummary: "Pending hypothesis parameter set.",
    outputSummary: "Not yet executed.",
    errorMessage: null,
    position: { x: 900, y: 140 },
  },
  {
    id: "agt-critic-06",
    projectId: "prj-001",
    name: "Scientific Critic Agent",
    role: "Evidence & Methodology Audit",
    responsibility: "Audit statistical rigor, reproducibility, and contradiction resolution.",
    currentTask: "Flagged conflicting grain-boundary impedance values in 2 source papers.",
    status: "requires_human_review",
    dependencies: ["agt-parse-02"],
    startedAt: "2026-12-07T02:53:00Z",
    completedAt: null,
    durationMs: null,
    inputSummary: "Extracted impedance spectroscopy records from 38 papers.",
    outputSummary: "2 papers report 2-order-of-magnitude discrepancy at 298 K; human confirmation requested.",
    errorMessage: null,
    position: { x: 320, y: 240 },
  },
  {
    id: "agt-rep-07",
    projectId: "prj-001",
    name: "Report Synthesis Agent",
    role: "Manuscript & Citation Assembly",
    responsibility: "Compile validated findings, figures, and BibTeX references into formal reports.",
    currentTask: "Idle until simulation and critic review complete.",
    status: "idle",
    dependencies: ["agt-sim-05", "agt-critic-06"],
    startedAt: null,
    completedAt: null,
    durationMs: null,
    inputSummary: "Awaiting upstream outputs.",
    outputSummary: "—",
    errorMessage: null,
    position: { x: 1180, y: 140 },
  },
];

export const MOCK_AGENT_EDGES: AgentWorkflowEdge[] = [
  { id: "e-1-2", source: "agt-lit-01", target: "agt-parse-02", label: "38 PDFs" },
  { id: "e-2-3", source: "agt-parse-02", target: "agt-kg-03", label: "312 records" },
  { id: "e-2-6", source: "agt-parse-02", target: "agt-critic-06", label: "Audit" },
  { id: "e-3-4", source: "agt-kg-03", target: "agt-gap-04", label: "Subgraph" },
  { id: "e-4-5", source: "agt-gap-04", target: "agt-sim-05", label: "Candidates" },
  { id: "e-5-7", source: "agt-sim-05", target: "agt-rep-07", label: "Metrics" },
  { id: "e-6-7", source: "agt-critic-06", target: "agt-rep-07", label: "Audit sign-off" },
];

export const MOCK_DOCUMENTS: ResearchDocument[] = [
  {
    id: "doc-001",
    projectId: "prj-001",
    fileName: "llzo_ta_doping_impedance_2025.pdf",
    fileType: "application/pdf",
    fileSizeBytes: 3842100,
    status: "processed" as DocumentStatus,
    uploadedAt: "2026-12-05T10:12:00Z",
    uploadedBy: "Dr. Elena Vance",
    pageCount: 18,
    errorMessage: null,
  },
  {
    id: "doc-002",
    projectId: "prj-001",
    fileName: "garnet_conductivity_benchmarks.csv",
    fileType: "text/csv",
    fileSizeBytes: 482300,
    status: "processed" as DocumentStatus,
    uploadedAt: "2026-12-05T10:14:00Z",
    uploadedBy: "Dr. Elena Vance",
    errorMessage: null,
  },
  {
    id: "doc-003",
    projectId: "prj-002",
    fileName: "primary_tcell_guideseq_cohort.csv",
    fileType: "text/csv",
    fileSizeBytes: 1294000,
    status: "processing" as DocumentStatus,
    uploadedAt: "2026-12-07T02:55:00Z",
    uploadedBy: "Dr. Elena Vance",
    errorMessage: null,
  },
  {
    id: "doc-004",
    projectId: "prj-003",
    fileName: "cu_n4_corrupted_scan.pdf",
    fileType: "application/pdf",
    fileSizeBytes: 912000,
    status: "failed" as DocumentStatus,
    uploadedAt: "2026-12-06T15:30:00Z",
    uploadedBy: "Dr. Elena Vance",
    errorMessage: "PDF text stream could not be decoded (encrypted or malformed XRef table).",
  },
];

export const MOCK_REPORTS: ResearchReport[] = [
  {
    id: "rep-001",
    projectId: "prj-002",
    projectTitle: "CRISPR-Cas9 Off-Target Cleavage Modeling in Primary T-Cells",
    title: "Epigenetic Determinants of Cas9 Off-Target Specificity in Primary Human T-Cells",
    summary:
      "Comprehensive synthesis of 24 GUIDE-seq and CHANGE-seq cohorts demonstrating that ATAC-seq open chromatin regions account for 61% of variance in unpredicted off-target cleavage.",
    contentMarkdown: `# Epigenetic Determinants of Cas9 Off-Target Specificity in Primary Human T-Cells

## 1. Executive Summary
This report synthesizes 24 peer-reviewed primary human T-cell editing datasets (hg38) evaluated by the GENESIS multi-agent pipeline.

## 2. Key Validated Findings
- **Chromatin Accessibility**: Open chromatin peaks (ATAC-seq) increase off-target cleavage probability by 3.4x at 3-mismatch loci.
- **CpG Methylation**: Hypermethylated promoter flanks show reduced Cas9 residence time in resting CD4+ T-cells.
- **Model Calibration**: Integrating chromatin state reduced false-positive off-target predictions by 28% compared to sequence-only scoring.

## 3. Limitations & Next Steps
Experimental validation in activated CD8+ subsets remains required before clinical sgRNA ranking deployment.`,
    references: [
      "Tsai et al. (2015) GUIDE-seq enables genome-wide profiling of off-target cleavage by CRISPR-Cas nucleases. Nature Biotechnology.",
      "Lazzarotto et al. (2020) CHANGE-seq reveals genetic and epigenetic effects on CRISPR-Cas9 genome-wide activity. Nature Biotechnology.",
      "ENCODE Project Consortium (2024) Primary T-cell chromatin accessibility atlas.",
    ],
    status: "ready",
    validationStatus: "validated",
    supportedExports: ["pdf", "docx"],
    createdAt: "2026-12-04T18:45:00Z",
  },
  {
    id: "rep-002",
    projectId: "prj-001",
    projectTitle: "Solid-State Lithium-Ion Electrolyte Conductivity Screening",
    title: "Interim Literature & Descriptor Synthesis: Ta/Ga Co-Doped LLZO Electrolytes",
    summary:
      "Interim synthesis covering 142 publications on cubic-phase stabilization and grain-boundary resistance suppression below 1150 C.",
    contentMarkdown: `# Interim Synthesis: Ta/Ga Co-Doped LLZO Electrolytes

## 1. Scope
Preliminary structured extraction across 38 full-text papers and 2 benchmark CSV tables.

## 2. Preliminary Observations
- Cubic phase stabilization is consistently achieved at Ta >= 0.45 mol per formula unit.
- Two source records exhibit unresolved impedance discrepancies and are flagged for human review.`,
    references: [
      "Murugan et al. (2007) Fast lithium ion conduction in garnet-type Li7La3Zr2O12. Angewandte Chemie.",
      "Wang et al. (2025) Low-temperature sintering of Ga/Ta co-doped LLZO. Journal of Power Sources.",
    ],
    status: "ready",
    validationStatus: "peer_review",
    supportedExports: ["pdf", "docx"],
    createdAt: "2026-12-07T03:05:00Z",
  },
];

export const MOCK_ACTIVITY: ActivityItem[] = [
  {
    id: "act-001",
    projectId: "prj-001",
    projectTitle: "Solid-State Lithium-Ion Electrolyte Conductivity Screening",
    actor: "Scientific Critic Agent",
    action: "Flagged impedance discrepancy in 2 source papers for human review",
    timestamp: "2026-12-07T03:08:00Z",
    severity: "warning",
  },
  {
    id: "act-002",
    projectId: "prj-001",
    projectTitle: "Solid-State Lithium-Ion Electrolyte Conductivity Screening",
    actor: "Knowledge Graph Builder",
    action: "Indexed 418 entities and 924 dopant-property relationships",
    timestamp: "2026-12-07T02:58:00Z",
    severity: "info",
  },
  {
    id: "act-003",
    projectId: "prj-002",
    projectTitle: "CRISPR-Cas9 Off-Target Cleavage Modeling in Primary T-Cells",
    actor: "Report Synthesis Agent",
    action: "Validated final research report and exported PDF/DOCX artifacts",
    timestamp: "2026-12-04T18:45:00Z",
    severity: "success",
  },
  {
    id: "act-004",
    projectId: "prj-003",
    projectTitle: "Photocatalytic CO2 Reduction Over Cu-Single-Atom Catalysts",
    actor: "Document Ingestion Pipeline",
    action: "Failed to parse cu_n4_corrupted_scan.pdf (malformed XRef table)",
    timestamp: "2026-12-06T15:31:00Z",
    severity: "error",
  },
];

export const MOCK_ANALYTICS: WorkflowAnalyticsPoint[] = [
  { date: "Dec 01", completedTasks: 14, failedTasks: 1, activeWorkflows: 2 },
  { date: "Dec 02", completedTasks: 19, failedTasks: 0, activeWorkflows: 2 },
  { date: "Dec 03", completedTasks: 23, failedTasks: 2, activeWorkflows: 3 },
  { date: "Dec 04", completedTasks: 31, failedTasks: 1, activeWorkflows: 3 },
  { date: "Dec 05", completedTasks: 27, failedTasks: 0, activeWorkflows: 2 },
  { date: "Dec 06", completedTasks: 34, failedTasks: 1, activeWorkflows: 3 },
  { date: "Dec 07", completedTasks: 29, failedTasks: 0, activeWorkflows: 2 },
];

export const MOCK_KNOWLEDGE_NODES: KnowledgeNode[] = [
  {
    id: "kn-1",
    label: "Li7La3Zr2O12 (LLZO)",
    entityType: "compound",
    summary: "Garnet-type lithium-ion solid electrolyte host lattice.",
    paperReferences: ["Murugan et al. (2007)", "Wang et al. (2025)"],
    position: { x: 80, y: 150 },
  },
  {
    id: "kn-2",
    label: "Ta5+ Substitution (Zr site)",
    entityType: "method",
    summary: "Stabilizes high-conductivity cubic Ia-3d phase at room temperature.",
    paperReferences: ["Wang et al. (2025)"],
    position: { x: 380, y: 60 },
  },
  {
    id: "kn-3",
    label: "Room-Temp Ionic Conductivity",
    entityType: "metric",
    summary: "Target >= 1.0 mS/cm at 298 K for viable solid-state cell cycling.",
    paperReferences: ["Murugan et al. (2007)", "Wang et al. (2025)"],
    position: { x: 680, y: 150 },
  },
  {
    id: "kn-4",
    label: "Grain-Boundary Resistance",
    entityType: "concept",
    summary: "Intergranular impedance reduced via controlled Al2O3/Li3BO3 sintering aids.",
    paperReferences: ["Wang et al. (2025)"],
    position: { x: 380, y: 240 },
  },
];

export const MOCK_KNOWLEDGE_EDGES: KnowledgeEdge[] = [
  { id: "ke-1", source: "kn-1", target: "kn-2", relationship: "doped_with", confidence: 0.94 },
  { id: "ke-2", source: "kn-2", target: "kn-3", relationship: "increases", confidence: 0.91 },
  { id: "ke-3", source: "kn-4", target: "kn-3", relationship: "limits", confidence: 0.88 },
  { id: "ke-4", source: "kn-1", target: "kn-4", relationship: "exhibits", confidence: 0.85 },
];

export const MOCK_HYPOTHESES: HypothesisRecord[] = [
  {
    id: "hyp-001",
    projectId: "prj-001",
    title: "Ta/Ga Co-Doping Synergy at 1100 C Sintering",
    statement:
      "Co-doping LLZO with 0.45 Ta and 0.15 Ga per formula unit with 0.15 mol% Li3BO3 lowers optimal sintering temperature to 1100 C while preserving cubic conductivity above 1.1 mS/cm.",
    variables: ["Ta stoichiometry (0.3-0.6)", "Ga stoichiometry (0.05-0.25)", "Sintering temperature (1050-1150 C)"],
    proposedMethodology:
      "Sol-gel synthesis followed by spark plasma sintering and electrochemical impedance spectroscopy (EIS) from 250 K to 350 K.",
    supportingEvidence: [
      "Ga3+ occupies tetrahedral Li1 sites, accelerating 3D Li+ hopping pathways.",
      "Ta5+ suppresses tetragonal distortion without excessive Li vacancy depletion.",
    ],
    relatedPapers: ["Wang et al. (2025)", "Murugan et al. (2007)"],
    validationStatus: "under_review",
    criticFeedback:
      "Verify Ga volatilization loss at 1100 C; include ICP-OES elemental confirmation in experiment protocol.",
    createdAt: "2026-12-07T03:02:00Z",
  },
];

export const MOCK_EXPERIMENTS: ExperimentRecord[] = [
  {
    id: "exp-001",
    projectId: "prj-001",
    name: "BVSE Migration Barrier Sweep (Ta/Ga-LLZO)",
    configuration: {
      forceField: "BVSE-2024",
      temperatureK: 298,
      gridResolutionAngstrom: 0.1,
      supercell: "2x2x2",
    },
    datasetName: "garnet_conductivity_benchmarks.csv",
    status: "completed",
    logs: [
      "[02:54:01] Loaded 18 relaxed garnet CIF structures from Materials Project.",
      "[02:54:19] Computed bond-valence site energy landscape (0.1 A grid).",
      "[02:55:04] Minimum percolation barrier: 0.27 eV for Li6.4La3Zr1.4Ta0.6O12.",
    ],
    metrics: [
      { label: "Ta=0.2", value: 0.42 },
      { label: "Ta=0.4", value: 0.89 },
      { label: "Ta=0.5", value: 1.14 },
      { label: "Ta=0.6", value: 1.08 },
    ],
    reproducibilityHash: "sha256:9f84b2c1e7a04d2f81b3c90e4421a77e",
    createdAt: "2026-12-07T02:54:00Z",
  },
];

export const MOCK_NOTIFICATIONS: NotificationItem[] = [
  {
    id: "not-001",
    title: "Human Review Requested",
    message: "Scientific Critic Agent flagged 2 conflicting impedance records in prj-001.",
    read: false,
    createdAt: "2026-12-07T03:08:00Z",
    href: "/agents",
  },
  {
    id: "not-002",
    title: "Report Validated",
    message: "Epigenetic Determinants of Cas9 Off-Target Specificity is ready for export.",
    read: true,
    createdAt: "2026-12-04T18:45:00Z",
    href: "/reports",
  },
];

export const MOCK_NOTIFICATION_PREFS: NotificationPreferences = {
  emailAlerts: true,
  workflowCompletion: true,
  agentFailureAlerts: true,
  humanReviewRequired: true,
};
