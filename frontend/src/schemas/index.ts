import { z } from "zod";
import { SCIENTIFIC_DOMAINS } from "@/types";

export const loginSchema = z.object({
  email: z.string().email("Enter a valid institutional or personal email address."),
  password: z.string().min(8, "Password must be at least 8 characters."),
});

export const registerSchema = z
  .object({
    fullName: z.string().min(2, "Full name must be at least 2 characters."),
    email: z.string().email("Enter a valid email address."),
    institution: z.string().optional(),
    password: z
      .string()
      .min(8, "Password must be at least 8 characters.")
      .regex(/[A-Z]/, "Include at least one uppercase letter.")
      .regex(/[0-9]/, "Include at least one number."),
    confirmPassword: z.string(),
  })
  .refine((data) => data.password === data.confirmPassword, {
    message: "Passwords do not match.",
    path: ["confirmPassword"],
  });

export const forgotPasswordSchema = z.object({
  email: z.string().email("Enter a valid email address."),
});

export const resetPasswordSchema = z
  .object({
    token: z.string().min(6, "Enter the password reset token."),
    newPassword: z
      .string()
      .min(8, "Password must be at least 8 characters.")
      .regex(/[A-Z]/, "Include at least one uppercase letter.")
      .regex(/[0-9]/, "Include at least one number."),
    confirmPassword: z.string(),
  })
  .refine((data) => data.newPassword === data.confirmPassword, {
    message: "Passwords do not match.",
    path: ["confirmPassword"],
  });

export const createResearchProjectSchema = z.object({
  title: z
    .string()
    .min(5, "Project title must be at least 5 characters.")
    .max(160, "Project title must be under 160 characters."),
  researchQuestion: z
    .string()
    .min(15, "Provide a clear scientific research question (at least 15 characters).")
    .max(600, "Research question must be under 600 characters."),
  domain: z.enum(SCIENTIFIC_DOMAINS as [string, ...string[]]),
  objectivesText: z
    .string()
    .min(10, "List at least one research objective (one per line)."),
  description: z
    .string()
    .min(20, "Provide a project description (at least 20 characters).")
    .max(3000, "Description must be under 3000 characters."),
  keywordsText: z.string().optional(),
  constraints: z.string().max(1000).optional(),
  preferredDatasetsText: z.string().optional(),
  additionalInstructions: z.string().max(1500).optional(),
  startImmediately: z.boolean().default(true),
});

export const profileSettingsSchema = z.object({
  fullName: z.string().min(2, "Full name must be at least 2 characters."),
  institution: z.string().optional(),
});

export const ALLOWED_DOCUMENT_EXTENSIONS = [".pdf", ".csv", ".json", ".txt", ".bib"] as const;
export const MAX_DOCUMENT_SIZE_BYTES = 25 * 1024 * 1024; // 25 MB

export function validateResearchFile(file: File): { valid: boolean; error?: string } {
  const lowerName = file.name.toLowerCase();
  const hasAllowedExt = ALLOWED_DOCUMENT_EXTENSIONS.some((ext) =>
    lowerName.endsWith(ext)
  );
  if (!hasAllowedExt) {
    return {
      valid: false,
      error: `Unsupported file type. Allowed formats: ${ALLOWED_DOCUMENT_EXTENSIONS.join(", ")}.`,
    };
  }
  if (file.size <= 0) {
    return { valid: false, error: "File is empty (0 bytes)." };
  }
  if (file.size > MAX_DOCUMENT_SIZE_BYTES) {
    return {
      valid: false,
      error: "File exceeds the 25 MB maximum upload size.",
    };
  }
  return { valid: true };
}

export type LoginFormValues = z.infer<typeof loginSchema>;
export type RegisterFormValues = z.infer<typeof registerSchema>;
export type ForgotPasswordFormValues = z.infer<typeof forgotPasswordSchema>;
export type ResetPasswordFormValues = z.infer<typeof resetPasswordSchema>;
export type CreateResearchProjectFormValues = z.infer<typeof createResearchProjectSchema>;
export type ProfileSettingsFormValues = z.infer<typeof profileSettingsSchema>;
