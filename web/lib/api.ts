import type { components } from "./api-types";

/**
 * Typed client for the Client Translator API. The web app renders exactly what
 * these calls return: it never formats a figure, verifies a number, or decides
 * whether a memo is approved. Figures are the API's `display` strings; approval
 * and violation state come from the API.
 */

type Schemas = components["schemas"];

export type WorkspaceView = Schemas["WorkspaceView"];
export type MemoView = Schemas["MemoView"];
export type ClaimView = Schemas["ClaimView"];
export type MetricView = Schemas["MetricView"];
export type SpanView = Schemas["SpanView"];
export type DemoInfo = Schemas["DemoInfo"];
export type ValidateResponse = Schemas["ValidateResponse"];
export type PreviewRow = Schemas["PreviewRow"];
export type ClientView = Schemas["ClientView"];
export type ChatAnswerView = Schemas["ChatAnswerView"];
export type ChatHistoryView = Schemas["ChatHistoryView"];
export type LabInjectResponse = Schemas["LabInjectResponse"];
export type LabRecoverResponse = Schemas["LabRecoverResponse"];
export type LabClaimView = Schemas["LabClaimView"];

export interface Health {
  status: string;
  narration_model: string;
  chat_model: string;
  number_mode: string;
  prompt_versions: { narrate: string; chat: string };
}

/** Product copy is a free-form nested object (keys from config/copy_en.yaml). */
export type Copy = Record<string, unknown>;

/** One verifier violation (shape from docs/LLM_CONTRACT.md / schema.Violation). */
export interface Violation {
  code: string;
  claim_id: string;
  token: string;
  excerpt: string;
}

export const API_URL = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/+$/, "");

const ACCOUNTANT_HEADER = "X-Accountant-Token";
const CLIENT_HEADER = "X-Client-Token";

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
    readonly body?: unknown,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

/** A 404 for any reason: unknown id, wrong token, expired, or deleted. */
export class NotFoundError extends ApiError {
  constructor(body?: unknown) {
    super(404, "not found", body);
    this.name = "NotFoundError";
  }
}

function authHeaders(token: string | null): Record<string, string> {
  return token ? { [ACCOUNTANT_HEADER]: token } : {};
}

async function readJson(response: Response): Promise<unknown> {
  try {
    return await response.json();
  } catch {
    return undefined;
  }
}

async function getJson<T>(path: string, token: string | null = null): Promise<T> {
  const response = await fetch(`${API_URL}${path}`, {
    cache: "no-store",
    headers: authHeaders(token),
  });
  if (response.status === 404) {
    throw new NotFoundError(await readJson(response));
  }
  if (!response.ok) {
    throw new ApiError(response.status, `API returned ${response.status}`, await readJson(response));
  }
  return (await readJson(response)) as T;
}

export async function getHealth(): Promise<Health> {
  return getJson<Health>("/api/health");
}

export async function getCopy(): Promise<Copy> {
  return getJson<Copy>("/api/copy");
}

export async function getDemos(): Promise<DemoInfo[]> {
  return getJson<DemoInfo[]>("/api/demos");
}

export function templateUrl(): string {
  return `${API_URL}/api/template`;
}

export async function validateUpload(form: FormData): Promise<ValidateResponse> {
  const response = await fetch(`${API_URL}/api/validate`, {
    method: "POST",
    body: form,
  });
  if (!response.ok) {
    throw new ApiError(response.status, `Validation failed (${response.status})`, await readJson(response));
  }
  return (await readJson(response)) as ValidateResponse;
}

export async function getWorkspace(id: string, token: string | null): Promise<WorkspaceView> {
  return getJson<WorkspaceView>(`/api/workspaces/${id}`, token);
}

export async function verifyClaim(
  id: string,
  claimId: string,
  token: string | null,
  text: string,
): Promise<{ ok: boolean; violations: Violation[]; spans: SpanView[] }> {
  const response = await fetch(`${API_URL}/api/workspaces/${id}/claims/${claimId}/verify`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...authHeaders(token) },
    body: JSON.stringify({ text }),
  });
  if (response.status === 404) {
    throw new NotFoundError(await readJson(response));
  }
  if (!response.ok) {
    throw new ApiError(response.status, `Verify failed (${response.status})`, await readJson(response));
  }
  const body = (await readJson(response)) as {
    ok: boolean;
    violations: Violation[];
    spans: SpanView[];
  };
  return body;
}

export type EditResult =
  | {
      ok: true;
      id: string;
      text: string;
      status: string;
      spans: SpanView[];
      approval_cleared: boolean;
    }
  | { ok: false; violations: Violation[]; spans: SpanView[] };

export async function editClaim(
  id: string,
  claimId: string,
  token: string | null,
  payload: { text: string; override_note?: string },
): Promise<EditResult> {
  const response = await fetch(`${API_URL}/api/workspaces/${id}/claims/${claimId}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json", ...authHeaders(token) },
    body: JSON.stringify(payload),
  });
  if (response.status === 404) {
    throw new NotFoundError(await readJson(response));
  }
  if (response.status === 422) {
    const body = (await readJson(response)) as { violations: Violation[]; spans: SpanView[] };
    return { ok: false, violations: body.violations ?? [], spans: body.spans ?? [] };
  }
  if (!response.ok) {
    throw new ApiError(response.status, `Edit failed (${response.status})`, await readJson(response));
  }
  const body = (await readJson(response)) as {
    id: string;
    text: string;
    status: string;
    spans: SpanView[];
    approval_cleared: boolean;
  };
  return { ok: true, ...body };
}

export type ApproveResult =
  | { ok: true; client_token: string }
  | { ok: false; reason: string; claims: string[] };

export async function approveMemo(
  id: string,
  token: string | null,
  payload: { approved_by: string; confirmed: boolean },
): Promise<ApproveResult> {
  const response = await fetch(`${API_URL}/api/workspaces/${id}/approve`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...authHeaders(token) },
    body: JSON.stringify(payload),
  });
  if (response.status === 404) {
    throw new NotFoundError(await readJson(response));
  }
  if (response.status === 409) {
    const body = (await readJson(response)) as {
      detail?: { reason?: string; claims?: string[] };
    };
    return {
      ok: false,
      reason: body.detail?.reason ?? "unresolved_violations",
      claims: body.detail?.claims ?? [],
    };
  }
  if (!response.ok) {
    throw new ApiError(response.status, `Approve failed (${response.status})`, await readJson(response));
  }
  const body = (await readJson(response)) as { status: string; client_token: string };
  return { ok: true, client_token: body.client_token };
}

export async function deleteWorkspace(id: string, token: string | null): Promise<void> {
  const response = await fetch(`${API_URL}/api/workspaces/${id}`, {
    method: "DELETE",
    headers: authHeaders(token),
  });
  if (response.status === 404) {
    throw new NotFoundError();
  }
  if (!response.ok && response.status !== 204) {
    throw new ApiError(response.status, `Delete failed (${response.status})`);
  }
}

// --- public status, metric catalog -------------------------------------------

export async function getPublicStatus(id: string): Promise<{ approved: boolean }> {
  return getJson<{ approved: boolean }>(`/api/public/${id}/status`);
}

export interface CatalogRow {
  id: string;
  key: string;
  family: string;
  unit: string;
  kind: string;
}

export async function getMetricsCatalog(): Promise<CatalogRow[]> {
  return getJson<CatalogRow[]>("/api/metrics/catalog");
}

// --- accountant lab ----------------------------------------------------------

export async function injectFault(
  id: string,
  token: string | null,
  fault: string,
): Promise<LabInjectResponse> {
  const response = await fetch(`${API_URL}/api/workspaces/${id}/lab/inject`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...authHeaders(token) },
    body: JSON.stringify({ fault }),
  });
  if (response.status === 404) throw new NotFoundError(await readJson(response));
  if (!response.ok) {
    throw new ApiError(response.status, `Inject failed (${response.status})`, await readJson(response));
  }
  return (await readJson(response)) as LabInjectResponse;
}

export async function recoverFault(
  id: string,
  token: string | null,
  fault: string,
): Promise<LabRecoverResponse> {
  const response = await fetch(`${API_URL}/api/workspaces/${id}/lab/recover`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...authHeaders(token) },
    body: JSON.stringify({ fault }),
  });
  if (response.status === 404) throw new NotFoundError(await readJson(response));
  if (!response.ok) {
    throw new ApiError(response.status, `Recover failed (${response.status})`, await readJson(response));
  }
  return (await readJson(response)) as LabRecoverResponse;
}

// --- client view, chat, export -----------------------------------------------

function clientHeaders(token: string | null): Record<string, string> {
  return token ? { [CLIENT_HEADER]: token } : {};
}

export async function getClientView(id: string, token: string | null): Promise<ClientView> {
  const response = await fetch(`${API_URL}/api/client/${id}`, {
    cache: "no-store",
    headers: clientHeaders(token),
  });
  if (response.status === 404) throw new NotFoundError(await readJson(response));
  if (!response.ok) {
    throw new ApiError(response.status, `API returned ${response.status}`, await readJson(response));
  }
  return (await readJson(response)) as ClientView;
}

export type ChatResult =
  | { ok: true; answer: ChatAnswerView }
  | { ok: false; status: number; exhausted: boolean; retryAfter?: number };

export async function getChatHistory(
  id: string,
  token: string | null,
): Promise<ChatHistoryView> {
  const response = await fetch(`${API_URL}/api/client/${id}/chat`, {
    cache: "no-store",
    headers: clientHeaders(token),
  });
  if (response.status === 404) throw new NotFoundError(await readJson(response));
  if (!response.ok) {
    throw new ApiError(response.status, `API returned ${response.status}`, await readJson(response));
  }
  return (await readJson(response)) as ChatHistoryView;
}

export async function postChat(
  id: string,
  token: string | null,
  question: string,
): Promise<ChatResult> {
  const response = await fetch(`${API_URL}/api/client/${id}/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...clientHeaders(token) },
    body: JSON.stringify({ question }),
  });
  if (response.ok) {
    return { ok: true, answer: (await readJson(response)) as ChatAnswerView };
  }
  if (response.status === 404) throw new NotFoundError(await readJson(response));
  const body = (await readJson(response)) as { detail?: { code?: string; retry_after?: number } } | undefined;
  return {
    ok: false,
    status: response.status,
    exhausted: response.status === 429 && body?.detail?.code === "questions_exhausted",
    retryAfter: body?.detail?.retry_after,
  };
}

/** Fetch the HTML export with the client token and trigger a browser download. */
export async function downloadClientExport(id: string, token: string | null): Promise<void> {
  const response = await fetch(`${API_URL}/api/client/${id}/export.html`, {
    headers: clientHeaders(token),
  });
  if (!response.ok) {
    throw new ApiError(response.status, `Export failed (${response.status})`);
  }
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = "memo.html";
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(url);
}
