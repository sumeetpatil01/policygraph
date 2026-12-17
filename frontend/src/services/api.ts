// Thin fetch wrapper around the PolicyGraph API.
import type {
  AnswerResponse,
  DeleteResponse,
  Chunk,
  DocumentDetail,
  DocumentListResponse,
  EvalRunDetail,
  EvalRunListResponse,
  EvalRunSummary,
  GraphEntityResponse,
  GraphExportResponse,
  GraphNeighborsResponse,
  GraphSearchResponse,
  HealthResponse,
  IngestionResult,
  QueryBody,
  SearchResponse,
  StatusResponse,
} from "../types/api";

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

interface ApiErrorBody {
  error?: { code?: string; message?: string; request_id?: string };
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${BASE_URL}${path}`, {
    headers: { Accept: "application/json", ...(init?.headers ?? {}) },
    ...init,
  });

  if (!response.ok) {
    let code = "http_error";
    let message = `Request failed with status ${response.status}.`;
    let requestId = "";
    try {
      const body = (await response.json()) as ApiErrorBody;
      if (body?.error) {
        code = body.error.code ?? code;
        message = body.error.message ?? message;
        requestId = body.error.request_id ?? "";
      }
    } catch {
      // Non-JSON error body: keep the generic message (no raw stack trace shown).
    }
    throw new ApiError(response.status, code, message, requestId);
  }

  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

function jsonInit(body: unknown): RequestInit {
  return {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  };
}

export const api = {
  health: () => request<HealthResponse>("/health"),
  status: () => request<StatusResponse>("/status"),

  // Documents
  listDocuments: (limit = 50, offset = 0) =>
    request<DocumentListResponse>(`/documents?limit=${limit}&offset=${offset}`),
  getDocument: (documentId: string) => request<DocumentDetail>(`/documents/${documentId}`),
  getChunks: (documentId: string) => request<Chunk[]>(`/documents/${documentId}/chunks`),
  uploadDocument: (form: FormData) =>
    request<IngestionResult>("/documents/upload", { method: "POST", body: form }),
  deleteDocument: (documentId: string) =>
    request<DeleteResponse>(`/documents/${documentId}?confirm=true`, { method: "DELETE" }),

  // Search + Ask
  search: (body: { query: string; top_k?: number }) => request<SearchResponse>("/search", jsonInit(body)),
  query: (body: QueryBody) => request<AnswerResponse>("/query", jsonInit(body)),

  // Graph
  graphEntity: (entityId: string) => request<GraphEntityResponse>(`/graph/entities/${entityId}`),
  graphSearch: (q: string) =>
    request<GraphSearchResponse>(`/graph/search?q=${encodeURIComponent(q)}`),
  graphNeighbors: (entityId: string, hops = 2) =>
    request<GraphNeighborsResponse>(`/graph/neighbors/${entityId}?hops=${hops}`),
  graphExport: () => request<GraphExportResponse>("/graph/export"),

  // Evaluation
  runEvaluation: (body: { top_k?: number } = {}) =>
    request<EvalRunSummary>("/evaluation/run", jsonInit(body)),
  listEvaluationRuns: () => request<EvalRunListResponse>("/evaluation/runs"),
  getEvaluationRun: (runId: string) => request<EvalRunDetail>(`/evaluation/runs/${runId}`),
};

