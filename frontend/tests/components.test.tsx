import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("@/config/env", () => ({
  env: {
    apiBaseUrl: "http://localhost:8000/api/v1",
    wsBaseUrl: "ws://localhost:8000/api/v1",
    enableMockMode: true,
    appName: "PROJECT GENESIS",
    appEnv: "test",
  },
}));

vi.mock("@xyflow/react", () => ({
  ReactFlow: ({ children }: { children?: React.ReactNode }) => (
    <div data-testid="react-flow-canvas">{children}</div>
  ),
  Background: () => null,
  Controls: () => null,
  MiniMap: () => null,
  Handle: () => null,
  Position: { Left: "left", Right: "right" },
  MarkerType: { ArrowClosed: "arrowclosed" },
}));

import LoginPage from "@/app/(auth)/login/page";
import AgentMonitorPage from "@/app/(dashboard)/agents/page";
import DocumentsPage from "@/app/(dashboard)/documents/page";
import ReportsPage from "@/app/(dashboard)/reports/page";

function renderWithQuery(ui: React.ReactElement) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(<QueryClientProvider client={client}>{ui}</QueryClientProvider>);
}

describe("Module 01 UI Components", () => {
  it("renders Login page with accessible form controls", () => {
    renderWithQuery(<LoginPage />);
    expect(screen.getByLabelText(/email address/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/password/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /^sign in$/i })).toBeInTheDocument();
  });

  it("renders Agent Monitor with React Flow canvas and agent roster", async () => {
    renderWithQuery(<AgentMonitorPage />);
    await waitFor(() => {
      expect(screen.getByText(/multi-agent workflow monitor/i)).toBeInTheDocument();
    });
    expect(screen.getByTestId("react-flow-canvas")).toBeInTheDocument();
    expect(screen.getByText(/literature retriever/i)).toBeInTheDocument();
  });

  it("renders Document Manager and displays uploaded/failed states", async () => {
    renderWithQuery(<DocumentsPage />);
    await waitFor(() => {
      expect(screen.getByText(/research document manager/i)).toBeInTheDocument();
    });
    expect(screen.getByText(/llzo_ta_doping_impedance_2025.pdf/i)).toBeInTheDocument();
    expect(screen.getByText(/cu_n4_corrupted_scan.pdf/i)).toBeInTheDocument();
  });

  it("renders Research Reports library with export buttons", async () => {
    renderWithQuery(<ReportsPage />);
    await waitFor(() => {
      expect(screen.getByText(/research reports library/i)).toBeInTheDocument();
    });
    expect(
      screen.getByText(/epigenetic determinants of cas9 off-target specificity/i)
    ).toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: /pdf/i }).length).toBeGreaterThan(0);
  });
});
