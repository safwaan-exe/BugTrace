export type Evidence = {
  path: string;
  start: number;
  end: number;
  source?: string;
  symbol?: string;
  method?: string;
  score?: number;
};
export type Outcome = {
  valid: boolean;
  exit_code: number;
  log: string;
  duration: number;
  report?: { collected: number; passed: number; failed: number };
};
export type Run = {
  id: string;
  status: string;
  category?: string;
  message?: string;
  commit?: string;
  duration?: number;
  created_at: string;
  approved: boolean;
  config: Record<string, string | number>;
  retrieval: Evidence[];
  hypotheses: {
    title: string;
    explanation: string;
    evidence: Evidence[];
    missing_evidence: string;
    alternatives: string[];
  }[];
  patch?: string;
  events?: Event[];
  baseline?: Outcome;
  verification?: Outcome;
  regression?: Outcome;
  attempts?: {
    number: number;
    patch?: string;
    outcome?: string;
    error?: string;
  }[];
  model_calls?: { input_tokens?: number; output_tokens?: number }[];
  model_usage_recorded?: boolean;
};
export type Event = {
  id: number;
  timestamp: string;
  stage: string;
  status: string;
  duration?: number;
  category?: string;
};
let token = "";
export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await fetch("http://127.0.0.1:8000/api/v1" + path, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      "X-BugTrace-Token": token,
      ...init.headers,
    },
    signal: init.signal ?? AbortSignal.timeout(10000),
  });
  if (!response.ok) throw new Error((await response.text()).slice(0, 500));
  return response.json();
}
export async function connect() {
  const health = await api<{
    status: string;
    version: string;
    protocol: number;
    token: string;
  }>("/health");
  if (health.protocol !== 1)
    throw new Error("Engine protocol mismatch. Update the local engine.");
  token = health.token;
  return health;
}
export function disconnect() {
  token = "";
}
export async function streamEvents(
  id: string,
  onEvent: (e: Event) => void,
  signal: AbortSignal,
) {
  const response = await fetch(
    `http://127.0.0.1:8000/api/v1/runs/${encodeURIComponent(id)}/events`,
    { headers: { "X-BugTrace-Token": token }, signal },
  );
  if (!response.ok || !response.body)
    throw new Error("Event stream unavailable");
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let end;
    while ((end = buffer.indexOf("\n\n")) >= 0) {
      const part = buffer.slice(0, end);
      buffer = buffer.slice(end + 2);
      const data = part.split("\n").find((l) => l.startsWith("data: "));
      if (data) onEvent(JSON.parse(data.slice(6)));
    }
  }
}
export function download(name: string, value: string) {
  const url = URL.createObjectURL(new Blob([value], { type: "text/plain" }));
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  URL.revokeObjectURL(url);
}
