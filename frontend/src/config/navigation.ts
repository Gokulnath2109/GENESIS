export interface NavItem {
  id: string;
  label: string;
  href: string;
  icon:
    | "LayoutDashboard"
    | "FlaskConical"
    | "PlusCircle"
    | "Cpu"
    | "FileText"
    | "Network"
    | "Lightbulb"
    | "TestTubes"
    | "BookOpenCheck"
    | "Settings";
  badge?: string;
  description: string;
}

export const SIDEBAR_NAV_ITEMS: NavItem[] = [
  {
    id: "overview",
    label: "Overview",
    href: "/overview",
    icon: "LayoutDashboard",
    description: "Research intelligence summary and active workflows",
  },
  {
    id: "research",
    label: "My Research",
    href: "/research",
    icon: "FlaskConical",
    description: "Manage active and archived scientific research projects",
  },
  {
    id: "new-research",
    label: "New Research",
    href: "/research/new",
    icon: "PlusCircle",
    description: "Initiate a structured multi-agent research project",
  },
  {
    id: "agents",
    label: "Agent Monitor",
    href: "/agents",
    icon: "Cpu",
    description: "Observe multi-agent DAG execution and task states",
  },
  {
    id: "documents",
    label: "Research Documents",
    href: "/documents",
    icon: "FileText",
    description: "Upload and track papers and scientific datasets",
  },
  {
    id: "knowledge",
    label: "Knowledge Explorer",
    href: "/knowledge",
    icon: "Network",
    badge: "M02",
    description: "Scientific knowledge graph and entity relationships",
  },
  {
    id: "hypotheses",
    label: "Hypothesis Lab",
    href: "/hypotheses",
    icon: "Lightbulb",
    badge: "M03",
    description: "Generated hypotheses, variables, and critic feedback",
  },
  {
    id: "experiments",
    label: "Experiment Studio",
    href: "/experiments",
    icon: "TestTubes",
    badge: "M04",
    description: "Computational experiment configurations and logs",
  },
  {
    id: "reports",
    label: "Research Reports",
    href: "/reports",
    icon: "BookOpenCheck",
    description: "Validated scientific reports, citations, and exports",
  },
  {
    id: "settings",
    label: "Settings",
    href: "/settings",
    icon: "Settings",
    description: "Profile, theme, notifications, and API connectivity",
  },
];
