const BASE = "/api";

export type Strategy = {
  key: string;
  name: string;
  family: string;
  description: string;
  params: Record<string, unknown>;
};

export type BacktestResponse = {
  provider: string;
  fallback_errors: string[];
  metrics: Record<string, number | string | null>;
  diagnostics: Record<string, unknown>;
  trades_preview: Array<Record<string, unknown>>;
};

async function get<T>(path: string): Promise<T> {
  const res = await fetch(`${BASE}${path}`);
  if (!res.ok) throw new Error(await res.text());
  return res.json() as Promise<T>;
}

async function post<T>(path: string, body: unknown): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json() as Promise<T>;
}

export const api = {
  health: () => get<{ status: string }>("/health"),
  strategies: () => get<Strategy[]>("/strategies"),
  providers: () => get<Record<string, unknown>>("/providers"),
  backtest: (payload: Record<string, unknown>) => post<BacktestResponse>("/backtest", payload),
  approval: (payload: Record<string, unknown>) => post<Record<string, unknown>>("/approval/evaluate", payload),
};
