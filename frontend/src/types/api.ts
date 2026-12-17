// Shared API response types for the PolicyGraph frontend.

export interface HealthResponse {
  status: "ok";
  app: string;
  version: string;
  environment: string;
}

export interface ProviderStatus {
  llm_provider: string;
  llm_configured: boolean;
  llm_model: string | null;
  embedding_provider: string;
  embedding_model: string;
  embedding_dimension: number;
}

export interface StatusResponse {
  status: "ok";
  version: string;
  environment: string;
  synthetic_data_only: boolean;
  document_count: number;
  chunk_count: number;
  vector_count: number;
  entity_count: number;
  relationship_count: number;
  providers: ProviderStatus;
  data_notice: string;
}

export interface ApiErrorBody {
  error: {
    code: string;
    message: string;
    request_id: string;
  };
}
