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

// --- Documents ---
export interface IngestionResult {
  document_id: string;
  filename: string;
  status: "ingested" | "duplicate" | "no_text" | "rejected";
  doc_type: string;
  page_count: number;
  chunk_count: number;
  vector_count: number;
  entity_count: number;
  relationship_count: number;
  content_hash: string;
  duplicate_of: string | null;
  warnings: string[];
}

export interface DocumentDetail {
  document_id: string;
  doc_type: string;
  filename: string;
  source_name: string;
  policy_id: string | null;
  customer_id: string | null;
  effective_date: string | null;
  expiry_date: string | null;
  page_count: number;
  source_path: string | null;
  content_hash: string;
  status: string;
  warning: string | null;
  ingested_at: string;
  chunk_count: number;
}

export interface DocumentListResponse {
  total: number;
  limit: number;
  offset: number;
  documents: DocumentDetail[];
}

export interface Chunk {
  chunk_id: string;
  document_id: string;
  page_number: number | null;
  chunk_index: number;
  text: string;
  source_name: string;
  section_heading: string | null;
  char_count: number;
}

export interface DeleteResponse {
  document_id: string;
  deleted: boolean;
  chunks_deleted: number;
}

// --- Search ---
export interface SearchHit {
  chunk_id: string;
  document_id: string;
  page_number: number | null;
  chunk_index: number;
  source_name: string;
  doc_type: string | null;
  policy_id: string | null;
  score: number;
  text_preview: string;
}

export interface SearchResponse {
  query: string;
  top_k: number;
  count: number;
  hits: SearchHit[];
  embedding_provider: string;
  embedding_dimension: number;
  notice: string;
}

// --- Ask ---
export interface Citation {
  document_id: string;
  filename: string;
  page_number: number | null;
  chunk_id: string;
  quoted_support: string | null;
}

export interface EvidenceItem {
  chunk_id: string;
  document_id: string;
  filename: string;
  page_number: number | null;
  doc_type: string | null;
  policy_id: string | null;
  score: number;
  origin: string;
  text_preview: string;
}

export interface GraphFact {
  fact: string;
  relationship_type: string | null;
  source_document_id: string | null;
}

export interface AnswerResponse {
  answer: string;
  status: "answered" | "insufficient_evidence" | "needs_clarification";
  citations: Citation[];
  graph_facts_used: string[];
  graph_fact_details: GraphFact[];
  limitations: string[];
  request_id: string;
  evidence: EvidenceItem[];
  provider_configured: boolean;
}

export interface QueryBody {
  question: string;
  top_k?: number;
  filters?: { document_type: string | null; policy_id: string | null };
}

// --- Graph ---
export interface GraphNode {
  entity_id: string;
  entity_type: string;
  canonical_name: string;
  attributes: Record<string, unknown>;
}

export interface GraphEdge {
  relationship_id: string;
  source_entity_id: string;
  relationship_type: string;
  target_entity_id: string;
  source_document_id: string | null;
  source_chunk_id: string | null;
  source_page: number | null;
  attributes: Record<string, unknown>;
}

export interface GraphEntityResponse {
  entity: GraphNode;
  edges: GraphEdge[];
}

export interface GraphSearchResponse {
  query: string;
  count: number;
  entities: GraphNode[];
}

export interface GraphNeighborsResponse {
  entity_id: string;
  hops: number;
  nodes: GraphNode[];
  edges: GraphEdge[];
}

export interface GraphExportResponse {
  node_count: number;
  edge_count: number;
  nodes: GraphNode[];
  edges: GraphEdge[];
}

// --- Evaluation ---
export interface EvalMetrics {
  case_count: number;
  answered_cases: number;
  abstention_cases: number;
  answer_point_coverage: number | null;
  citation_precision: number | null;
  citation_coverage: number | null;
  retrieval_recall_at_k: number | null;
  retrieval_precision_at_k: number | null;
  abstention_accuracy: number;
  entity_f1: number | null;
  relationship_f1: number | null;
  latency_mean_ms: number | null;
  latency_p50_ms: number | null;
  latency_p95_ms: number | null;
  latency_samples: number;
  k: number;
}

export interface EvalCaseResult {
  case_id: string;
  question: string;
  tags: string[];
  expected_status: string;
  predicted_status: string;
  answer: string;
  answer_point_coverage: number | null;
  retrieval_recall: number | null;
  retrieval_precision: number | null;
  citation_count: number;
  citation_precision: number | null;
  citation_coverage: number | null;
  abstained: boolean;
  abstention_correct: boolean;
  latency_ms: number;
  error: string | null;
}

export interface EvalRunSummary {
  run_id: string;
  dataset_version: string;
  provider: string;
  embedding_provider: string;
  embedding_model: string;
  model: string | null;
  k: number;
  sample_count: number;
  created_at: string;
  commit: string | null;
  metrics: EvalMetrics;
  notes: string[];
}

export interface EvalRunDetail extends EvalRunSummary {
  cases: EvalCaseResult[];
}

export interface EvalRunListResponse {
  total: number;
  runs: EvalRunSummary[];
}


