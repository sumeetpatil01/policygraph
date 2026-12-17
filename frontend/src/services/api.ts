// Thin fetch wrapper around the PolicyGraph API.
import type { ApiErrorBody, HealthResponse, StatusResponse } from "../types/api";

const BASE_URL = "/api/v1";

export class ApiError extends Error {
  readonly code: string;
  readonly requestId: string;
  readonly status: number;

  constructor(status: number, code: string, message: string, requestId: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.requestId = requestId;
  }
}

async function request<T>(path: string): Promise<T> {
  const response = await fetch(`${BASE_URL}${path}`, {
    headers: { Accept: "application/json" },
  });

  if (!response.ok) {
    let code = "http_error";
    let message = `Request failed with status ${response.status}.`;
    let requestId = "";
    try {
      const body = (await response.json()) as ApiErrorBody;
      if (body?.error) {
        code = body.error.code;
        message = body.error.message;
        requestId = body.error.request_id;
      }
    } catch {
      // Non-JSON error body: keep the generic message (no raw stack trace shown).
    }
    throw new ApiError(response.status, code, message, requestId);
  }

  return (await response.json()) as T;
}

export const api = {
  health: () => request<HealthResponse>("/health"),
  status: () => request<StatusResponse>("/status"),
};
