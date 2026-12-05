import { z } from "zod";

export const loginSchema = z.object({
  email: z.string().email("Enter a valid email address."),
  password: z.string().min(1, "Password is required."),
});

export const registerSchema = z.object({
  display_name: z.string().min(2, "Display name must be at least 2 characters.").max(120),
  email: z.string().email("Enter a valid email address."),
  password: z.string().min(8, "Password must be at least 8 characters."),
});

export const findingSchema = z.object({
  title: z.string().min(3, "Finding title is required."),
  status: z.enum(["Confirmed", "Hypothesis"]),
  severity: z.enum(["Critical", "High", "Medium", "Low"]),
  location: z.string().min(2, "Cite file and line number (e.g. app.py:42)."),
  root_cause: z.string().min(5, "Describe the technical root cause."),
  expected_vs_actual: z.string().default(""),
  impact: z.string().default(""),
  correction: z.string().default(""),
  prevention: z.string().default(""),
});

export const reportFormSchema = z.object({
  case_summary: z.string().min(10, "Case summary must explain the overall system behavior."),
  findings: z.array(findingSchema).min(1, "Add at least one finding before submitting."),
  finding_chains: z
    .array(
      z.object({
        chain_title: z.string().default(""),
        root_cause: z.string().default(""),
        system_impact: z.string().default(""),
      })
    )
    .default([]),
});

export type LoginFormValues = z.infer<typeof loginSchema>;
export type RegisterFormValues = z.infer<typeof registerSchema>;
export type ReportFormValues = z.infer<typeof reportFormSchema>;
