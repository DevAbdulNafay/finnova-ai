import { API_URL } from "./api";

/**
 * Consume the API's Server-Sent Events generation stream. The endpoint is POSTed
 * (multipart for create, empty for regenerate), so EventSource — which is GET
 * only — cannot be used; we read the response body stream and parse `data:` lines.
 */

export interface StepEvent {
  type: "step";
  step: "reading" | "computing" | "finding" | "writing" | "verifying";
  count?: number;
  attempts?: number;
}

export interface DoneEvent {
  type: "done";
  workspace_id?: string;
  accountant_token?: string;
  final_pass: boolean;
  dropped_claim_ids: string[];
}

export interface HeartbeatEvent {
  type: "heartbeat";
}

export interface ErrorEvent {
  type: "error";
  message: string;
}

export type SseEvent = StepEvent | DoneEvent | HeartbeatEvent | ErrorEvent;

function parseDataLines(chunk: string): SseEvent[] {
  const events: SseEvent[] = [];
  for (const block of chunk.split("\n\n")) {
    const line = block.trim();
    if (!line.startsWith("data:")) continue;
    const payload = line.slice("data:".length).trim();
    if (!payload) continue;
    try {
      events.push(JSON.parse(payload) as SseEvent);
    } catch {
      /* ignore a partial/garbled frame; the next read completes it */
    }
  }
  return events;
}

/**
 * POST to `path` and yield each parsed SSE event. If the server answers with a
 * non-stream error (for example a 400 with a validation report on upload), a
 * single synthetic `error` event is yielded instead.
 */
export async function* streamGeneration(
  path: string,
  init: { body?: BodyInit; headers?: Record<string, string> } = {},
): AsyncGenerator<SseEvent> {
  const response = await fetch(`${API_URL}${path}`, {
    method: "POST",
    body: init.body,
    headers: init.headers,
  });

  const contentType = response.headers.get("content-type") ?? "";
  if (response.status === 413) {
    yield { type: "error", message: "The upload is too large. Reduce the combined file size and try again." };
    return;
  }
  if (!response.ok || !contentType.includes("text/event-stream")) {
    let message = `Generation failed (${response.status})`;
    try {
      const body = (await response.json()) as { detail?: unknown };
      if (typeof body?.detail === "string") message = body.detail;
    } catch {
      /* keep the generic message */
    }
    yield { type: "error", message };
    return;
  }

  if (!response.body) {
    yield { type: "error", message: "No response stream." };
    return;
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const splitAt = buffer.lastIndexOf("\n\n");
    if (splitAt === -1) continue;
    const ready = buffer.slice(0, splitAt + 2);
    buffer = buffer.slice(splitAt + 2);
    for (const event of parseDataLines(ready)) {
      yield event;
    }
  }
  for (const event of parseDataLines(buffer)) {
    yield event;
  }
}
