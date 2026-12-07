import { describe, expect, it } from "vitest";
import {
  createResearchProjectSchema,
  loginSchema,
  registerSchema,
  validateResearchFile,
} from "@/schemas";

describe("Validation Schemas", () => {
  it("validates login credentials", () => {
    expect(
      loginSchema.safeParse({
        email: "researcher@genesis.edu",
        password: "Password1",
      }).success
    ).toBe(true);

    expect(
      loginSchema.safeParse({
        email: "invalid-email",
        password: "short",
      }).success
    ).toBe(false);
  });

  it("enforces password complexity and matching confirmation on registration", () => {
    const mismatch = registerSchema.safeParse({
      fullName: "Dr. Elena Vance",
      email: "elena@genesis.edu",
      password: "Password1",
      confirmPassword: "Password2",
    });
    expect(mismatch.success).toBe(false);

    const valid = registerSchema.safeParse({
      fullName: "Dr. Elena Vance",
      email: "elena@genesis.edu",
      institution: "COE Lab",
      password: "Password1",
      confirmPassword: "Password1",
    });
    expect(valid.success).toBe(true);
  });

  it("validates research project creation fields", () => {
    const valid = createResearchProjectSchema.safeParse({
      title: "Solid-State Electrolyte Screening",
      researchQuestion: "Which garnet compositions maximize Li-ion conductivity at 298 K?",
      domain: "Materials Science",
      objectivesText: "Survey literature\nBuild knowledge graph",
      description: "Comprehensive computational screening of doped LLZO lattices.",
      startImmediately: true,
    });
    expect(valid.success).toBe(true);

    const invalid = createResearchProjectSchema.safeParse({
      title: "Too",
      researchQuestion: "Short",
      domain: "Materials Science",
      objectivesText: "One",
      description: "Too short",
    });
    expect(invalid.success).toBe(false);
  });

  it("validates uploaded document type and size", () => {
    const validPdf = new File(["%PDF-1.4 content"], "paper.pdf", {
      type: "application/pdf",
    });
    expect(validateResearchFile(validPdf).valid).toBe(true);

    const invalidExt = new File(["binary"], "malware.exe", {
      type: "application/octet-stream",
    });
    const resExt = validateResearchFile(invalidExt);
    expect(resExt.valid).toBe(false);
    expect(resExt.error).toContain("Unsupported file type");

    const emptyFile = new File([], "empty.csv", { type: "text/csv" });
    expect(validateResearchFile(emptyFile).valid).toBe(false);
  });
});
