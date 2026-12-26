export type SkillName = "checking" | "questioning" | "summarize";

export type ThinkMode = "fast" | "deep";

export type PlatformName =
  | "facebook"
  | "youtube"
  | "tiktok"
  | "x"
  | "threads"
  | "web"
  | "manual";

export type VerdictLabel =
  | "verified"
  | "unverified"
  | "misleading"
  | "false"
  | "deepfake_suspected";

export interface BoundingBox {
  x: number;
  y: number;
  width: number;
  height: number;
  dpr: number;
}

export interface MediaItem {
  type: "image" | "video_frame";
  src_url: string;
  data_url: string;
  alt_text: string;
  frame_index: number;
  timestamp_sec?: number | null;
  bbox?: BoundingBox;
}

export interface ExtractedPost {
  platform: PlatformName;
  url: string;
  title: string;
  author: string;
  published_text: string;
  text: string;
  quoted_text: string;
  comments: string[];
  transcript: string;
  video_id: string;
  current_time_sec?: number | null;
  media_items: MediaItem[];
}

export interface Citation {
  index: number;
  title: string;
  url: string;
  domain: string;
  tier: number;
  published_at: string;
  snippet: string;
  engine: string;
}

export interface ClaimAssessment {
  claim: string;
  status: "supported" | "refuted" | "misleading" | "unverified";
  explanation: string;
  citation_indices: number[];
}

export interface ForensicSignal {
  name: string;
  category: "hard_evidence" | "heuristic_indicator";
  level: "low" | "medium" | "high" | "info";
  detail: string;
}

export interface MediaForensicsReport {
  media_label: string;
  original_url: string;
  ela_heatmap_url: string;
  ai_likelihood: number;
  manipulation_likelihood: number;
  risk_label: "low" | "moderate" | "elevated" | "high";
  hard_evidence: ForensicSignal[];
  heuristic_signals: ForensicSignal[];
  ocr_text: string;
  vision_summary: string;
  metadata_stripped: boolean;
  reverse_search_links: Record<string, string>;
  limitations_note: string;
}

export interface AudioAnalysisReport {
  transcript: string;
  language: string;
  duration_sec: number;
  voice_clone_risk: "low" | "moderate" | "elevated";
  voice_clone_score: number;
  spectrogram_url: string;
  signals: ForensicSignal[];
  limitations_note: string;
}

export interface CrossPlatformSighting {
  platform_or_source: string;
  title: string;
  url: string;
  date_hint: string;
  relation: "earlier_origin" | "corroborating" | "contradicting" | "viral_copy";
  note: string;
}

export interface VerdictCard {
  verification_id: string;
  verdict_label: VerdictLabel;
  trust_score: number;
  confidence_label: "high" | "medium" | "low";
  summary: string;
  modalities_checked?: string[];
  claims: ClaimAssessment[];
  media_reports: MediaForensicsReport[];
  audio_report?: AudioAnalysisReport | null;
  cross_platform: CrossPlatformSighting[];
  skeptic_notes: string;
  citations: Citation[];
  mode: ThinkMode;
  elapsed_seconds: number;
}

export interface ThinkingStep {
  step_id: string;
  title: string;
  detail: string;
  status: "running" | "done";
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  message_type: "text" | "verdict_card";
  payload?: Record<string, unknown>;
  citations?: Citation[];
  thinking?: ThinkingStep[];
  thinkingStartedAt?: number;
  thinkingDurationSec?: number;
  streaming?: boolean;
}

export interface ThreadSummary {
  id: string;
  title: string;
  platform: string;
  source_url: string;
  updated_at: string;
  message_count: number;
}

export interface HealthInfo {
  status: string;
  name: string;
  agy_enabled: boolean;
  agy_state: string;
  agy_fast_model: string;
  agy_deep_model: string;
  agy_vision_state: string;
  onnx_status: string;
  ocr_available: boolean;
  whisper_model: string;
}

export interface JarvisSettings {
  backendUrl: string;
  token: string;
  theme: "light" | "dark";
}
