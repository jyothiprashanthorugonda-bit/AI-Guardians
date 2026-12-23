export interface ApiErrorBody {
  code: string;
  message: string;
  details: Record<string, unknown>;
}

export interface ApiErrorEnvelope {
  error: ApiErrorBody;
}

export interface User {
  id: string;
  name: string;
  email: string;
  created_at: string;
}

export type ProviderStatus = "configured" | "not_configured";

export interface HealthResponse {
  status: string;
  database: string;
  providers: {
    llm: ProviderStatus;
    search: ProviderStatus;
    reverse_image: ProviderStatus;
  };
}

export type ReportStatus = "PENDING" | "PROCESSING" | "COMPLETED" | "FAILED";
export type PipelineStage =
  | "metadata"
  | "claims"
  | "visual"
  | "evidence"
  | "verdict";
export type Verdict =
  | "TRUE"
  | "MISLEADING"
  | "FALSE"
  | "INSUFFICIENT_EVIDENCE";
export type DiscrepancyType =
  | "TEMPORAL"
  | "GEOSPATIAL"
  | "CONTEXTUAL"
  | "SOURCE";
export type Severity = "LOW" | "MEDIUM" | "HIGH";
export type EvidenceStrength = "NONE" | "WEAK" | "MODERATE" | "STRONG";
export type FindingStatus =
  | "CONSISTENT"
  | "INCONSISTENT"
  | "UNKNOWN"
  | "NOT_APPLICABLE";
export type EvidenceStance = "SUPPORTS" | "CONTRADICTS" | "NEUTRAL";
export type SourceTier = "OFFICIAL" | "TRUSTED_NEWS" | "OTHER";

export interface Discrepancy {
  type: DiscrepancyType;
  severity: Severity;
  detail: string;
}

export interface EarlierAppearance {
  url: string;
  title: string;
  date: string | null;
}

export interface VisionResult {
  objects: string[];
  landmarks: string[];
  ocr_text: string;
  scene: string;
  earlier_appearances: EarlierAppearance[];
}

export interface Finding {
  status: FindingStatus;
  detail: string;
}

export interface MetadataSummary {
  available: boolean;
  fields: Record<string, unknown>;
}

export interface Claim {
  text: string;
  event: string | null;
  location: string | null;
  date_text: string | null;
  resolved_date: string | null;
  entities: string[];
}

export interface Evidence {
  title: string;
  url: string;
  publisher: string;
  published_at: string | null;
  snippet: string;
  relevance: string;
  stance: EvidenceStance;
  source_tier: SourceTier;
  content_fetched: boolean;
}

export interface Report {
  id: string;
  image_id: string;
  caption: string;
  source_url: string | null;
  created_at: string;
  completed_at: string | null;
  status: ReportStatus;
  stage: PipelineStage | null;
  verdict: Verdict | null;
  confidence: number | null;
  discrepancies: Discrepancy[];
  vision: VisionResult;
  evidence_strength: EvidenceStrength | null;
  mode: "LIVE" | "DEVELOPMENT";
  summary: string;
  explanation: string;
  findings: {
    visual: Finding;
    metadata: Finding;
    temporal: Finding;
    geographical: Finding;
    contextual: Finding;
  };
  metadata: MetadataSummary;
  claims: Claim[];
  supporting_evidence: Evidence[];
  contradicting_evidence: Evidence[];
  other_evidence: Evidence[];
  limitations: string[];
  error: null | { code: string; message: string };
}

export interface UploadResponse {
  image_id: string;
  width: number;
  height: number;
  format: string;
  size_bytes: number;
}

export interface GeolocationResult {
  matched: boolean;
  city: string | null;
  country: string | null;
  distance_km: number | null;
  label: string;
  source: string;
}

export interface ImageMetadataInspection {
  available: boolean;
  status: string;
  fields: Record<string, unknown>;
  geolocation: GeolocationResult | null;
  software_hint: string | null;
  note: string;
}

export interface ImageVisionInspection {
  available: boolean;
  mode: "LIVE" | "DEVELOPMENT";
  provider: string | null;
  objects: string[];
  landmarks: string[];
  ocr_text: string;
  scene: string;
  manipulation_hints: string[];
  earlier_appearances: EarlierAppearance[];
  observation_note: string;
}

export interface ImageInspectionResponse {
  image_id: string;
  width: number;
  height: number;
  format: string;
  size_bytes: number;
  metadata: ImageMetadataInspection;
  vision: ImageVisionInspection;
  limitations: string[];
}

export interface AnalyzeResponse {
  report_id: string;
  status: ReportStatus;
}

export interface HistoryResponse {
  items: Report[];
  total: number;
  page: number;
  page_size: number;
}

export interface DashboardStats {
  total: number;
  by_verdict: Record<Verdict, number>;
  failed: number;
  recent: Report[];
  daily_counts: Array<{ date: string; count: number }>;
}

export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
}

export interface ChatResponse {
  reply: string;
  mode: "LIVE" | "DEVELOPMENT" | "LOCAL";
  model: string | null;
  limitations: string[];
}
