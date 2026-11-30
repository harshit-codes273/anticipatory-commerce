import type { BackendFilters, FunnelStage, Product } from "./catalogue";

export type AlternativeItem = {
  product: Product;
  diffs: string[];
};

export type FinalResult = {
  status: "exact match" | "several matches" | "no exact match" | "not understood" | string;
  decided_when: string;
  reason: string;
  follow_up: string;
  unknown_words: string[];
  typo_fixes: [string, string][];
  selected_product: Product | null;
  alternatives: AlternativeItem[];
};

export type StepResponse = {
  session_id?: string;
  step: number;
  word?: string;
  words_so_far: string[];
  filters: BackendFilters;
  candidates?: string[];
  corrected_fields?: string[];
  changes?: string[];
  confidence?: number;
  action?: string;
  commit_id?: string | null;
  committed_product?: Product | null;
  commit_reasons?: string[];
  searches: number;
  typo_fixes?: [string, string][];
  unknown_words?: string[];
  total_count?: number;
  funnel?: FunnelStage[];
  matching_count?: number;
  matches?: Product[];
  gate_status?: string;
  no_match_reason?: string;
  alternatives?: AlternativeItem[];
  is_done: boolean;
  final: FinalResult | null;
  error?: string;
};

export type StartResponse = {
  session_id: string;
  words: string[];
  total_words: number;
  total_count?: number;
};

async function postJson<T>(url: string, body: unknown, signal?: AbortSignal): Promise<T> {
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  });
  const data = (await res.json()) as T & { error?: string };
  if (!res.ok) {
    const err = new Error(data.error || `Request failed (${res.status})`) as Error & { status?: number };
    err.status = res.status;
    throw err;
  }
  return data;
}

export function startSession(text = "", signal?: AbortSignal): Promise<StartResponse> {
  return postJson<StartResponse>("/api/start", { text }, signal);
}

export function stepWord(
  sessionId: string,
  word: string,
  isLast = false,
  signal?: AbortSignal
): Promise<StepResponse> {
  return postJson<StepResponse>(
    "/api/step",
    { session_id: sessionId, word, is_last: isLast },
    signal
  );
}

export function finishQuery(
  sessionId: string | null,
  text: string,
  signal?: AbortSignal
): Promise<StepResponse> {
  return postJson<StepResponse>(
    "/api/finish",
    { session_id: sessionId, text },
    signal
  );
}

export async function resetSession(sessionId: string): Promise<void> {
  try {
    await postJson<{ ok: boolean }>("/api/reset", { session_id: sessionId });
  } catch {
    // Ignore reset errors on expired sessions
  }
}
