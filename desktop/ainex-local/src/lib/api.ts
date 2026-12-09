import { invoke } from '@tauri-apps/api/core';

type BackendResponse = { status: number; body: string };

async function request<T>(
  path: string,
  init?: RequestInit,
): Promise<T> {
  const response = await invoke<BackendResponse>('backend_request', {
    request: {
      method: init?.method ?? 'GET',
      path,
      body: typeof init?.body === 'string' ? init.body : null,
    },
  });
  if (response.status < 200 || response.status >= 300) {
    throw new Error(`API ${response.status}${response.body ? ": " + response.body : ""}`);
  }
  if (response.status === 204 || !response.body) return undefined as T;
  return JSON.parse(response.body) as T;
}

export const memoryApi = {
  list: (params?: {
    category?: string;
    state?: string;
    scope?: string;
    limit?: number;
    offset?: number;
  }) => {
    const qs = new URLSearchParams();
    if (params?.category) qs.set("category", params.category);
    if (params?.state) qs.set("state", params.state);
    if (params?.scope) qs.set("scope", params.scope);
    if (params?.limit !== undefined) qs.set("limit", String(params.limit));
    if (params?.offset !== undefined) qs.set("offset", String(params.offset));
    return request<MemoryRecord[]>(`/memories?${qs}`);
  },
  create: (body: {
    category: string;
    scope?: string;
    content: string;
    source?: string;
    confidence?: number;
    relevance?: number;
    state?: string;
  }) => request<MemoryRecord>("/memories", { method: "POST", body: JSON.stringify(body) }),
  get: (id: string) => request<MemoryRecord>(`/memories/${encodeURIComponent(id)}`),
  update: (id: string, body: Partial<{
    category: string;
    scope: string;
    content: string;
    source: string;
    confidence: number;
    relevance: number;
    state: string;
  }>) =>
    request<MemoryRecord>(`/memories/${encodeURIComponent(id)}`, {
      method: "PUT",
      body: JSON.stringify(body),
    }),
  remove: (id: string) =>
    request<void>(`/memories/${encodeURIComponent(id)}`, { method: "DELETE" }),
  search: (body: {
    query: string;
    category?: string;
    state?: string;
    scope?: string;
    limit?: number;
  }) =>
    request<MemorySearchResult[]>(
      "/memories/search",
      { method: "POST", body: JSON.stringify(body) },
    ),
  stats: () => request<MemoryStats>("/memories/stats"),
  backup: (destination: string) =>
    request<{ status: string; destination: string }>(
      `/memories/backup?destination=${encodeURIComponent(destination)}`,
      { method: "POST" },
    ),
  restore: (source: string) =>
    request<{ status: string; source: string }>(
      `/memories/restore?source=${encodeURIComponent(source)}`,
      { method: "POST" },
    ),
};

export const chatApi = {
  text: (body: {
    text: string;
    tts?: boolean;
    voice?: string;
  }) =>
    request<{
      text: string;
      audio_base64?: string | null;
      language: string;
      llm_ms?: number;
      tts_ms?: number | null;
      total_ms?: number;
      tools_called?: string[] | null;
    }>("/chat/text", {
      method: "POST",
      body: JSON.stringify(body),
    }),
};

export const approvalsApi = {
  listPending: () =>
    request<{
      id: string;
      execution_id: string;
      requester: string;
      capability_id: string;
      resource: string;
      operation: string;
      scope: string;
      parameters: Record<string, unknown>;
      created_at: string;
      expires_at: string;
    }[]>("/approvals/pending", { method: "GET" }),
  decide: (approval_id: string, body: { approved: boolean; decided_by: string }) =>
    request<{
      id: string;
      status: string;
      decided_at: string | null;
      decided_by: string | null;
    }>(`/approvals/${encodeURIComponent(approval_id)}/decide`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
};

export const capabilitiesApi = {
  list: () =>
    request<{
      id: string;
      name: string;
      description: string;
      category: string;
      resources: string[];
      operations: string[];
      risk: string;
      requires_approval: boolean;
      timeout_seconds: number;
      enabled: boolean;
    }[]>("/capabilities", { method: "GET" }),
};

export const permissionsApi = {
  list: () =>
    request<{
      id: string;
      subject: string;
      capability_id: string;
      resource: string;
      operation: string;
      scope: string;
      level: string;
      enabled: boolean;
      expires_at: string | null;
      created_at: string;
      revoked_at: string | null;
    }[]>("/permissions", { method: "GET" }),
  grant: (body: {
    subject: string;
    capability_id: string;
    resource: string;
    operation: string;
    scope?: string;
    level?: string;
    expires_at?: string | null;
  }) =>
    request<{
      id: string;
      subject: string;
      capability_id: string;
      resource: string;
      operation: string;
      scope: string;
      level: string;
      enabled: boolean;
      created_at: string;
    }>("/permissions/grant", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  revoke: (body: { grant_id: string }) =>
    request<{ revoked: boolean; grant_id: string }>("/permissions/revoke", {
      method: "POST",
      body: JSON.stringify(body),
    }),
};

export const healthApi = {
  check: () => request<HealthStatus>("/health"),
};

export type MemoryRecord = {
  id: string;
  category: string;
  scope: string;
  content: string;
  source: string;
  confidence: number;
  relevance: number;
  state: string;
  created_at: string;
  updated_at: string;
};

export type MemorySearchResult = {
  record: MemoryRecord;
  score: number | null;
};

export type MemoryStats = {
  total: number;
  by_category: Record<string, number>;
  by_state: Record<string, number>;
};

export type HealthStatus = {
  status: string;
  language?: string;
  asr?: string;
  llm?: string;
  tts?: string;
  voice?: string;
  transport?: string;
  provider_configured?: boolean;
  detail?: string;
};
