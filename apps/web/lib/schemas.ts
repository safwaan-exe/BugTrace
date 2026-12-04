import { z } from "zod";
export const repositorySchema = z
  .string()
  .regex(
    /^https:\/\/github\.com\/[A-Za-z0-9][A-Za-z0-9_.-]*\/[A-Za-z0-9][A-Za-z0-9_.-]*\/?$/,
    "Enter a public GitHub repository URL.",
  );
