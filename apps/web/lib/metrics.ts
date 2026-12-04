import type { Run } from "./api-client";
type Measured = Run & { ground_truth?: { path: string; line: number } };
export function localization(rows: Measured[]) {
  const known = rows.filter((r) => r.ground_truth);
  const ranks = known.map(
    (r) =>
      r.retrieval.findIndex(
        (c) =>
          c.path === r.ground_truth!.path &&
          c.start <= r.ground_truth!.line &&
          c.end >= r.ground_truth!.line,
      ) + 1,
  );
  const mean = (f: (n: number) => number) =>
    ranks.length ? ranks.reduce((a, r) => a + f(r), 0) / ranks.length : null;
  return {
    cases: known.length,
    recall5: mean((r) => (r > 0 && r <= 5 ? 1 : 0)),
    recall10: mean((r) => (r > 0 && r <= 10 ? 1 : 0)),
    mrr: mean((r) => (r ? 1 / r : 0)),
    top1: mean((r) => (r === 1 ? 1 : 0)),
  };
}

export function modelUsage(rows: Run[]) {
  const calls = rows.flatMap((r) => r.model_calls || []);
  const callsComplete = rows.every(
    (r) =>
      r.model_usage_recorded ||
      !["MODEL_OUTPUT_INVALID", "MODEL_TIMEOUT"].includes(r.category || ""),
  );
  return {
    calls: calls.length,
    callsComplete,
    tokens: calls.reduce(
      (n, c) => n + (c.input_tokens || 0) + (c.output_tokens || 0),
      0,
    ),
    tokensComplete:
      callsComplete &&
      calls.every((c) => c.input_tokens != null && c.output_tokens != null),
  };
}
