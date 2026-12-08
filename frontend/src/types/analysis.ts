/**
 * TypeScript interfaces aligned with the existing Python Pydantic schemas:
 * - schemas/image.py (ImageMetadata, ImageProcessingResult)
 * - schemas/ocr.py (BoundingBox, OCRTextElement, OCRResult)
 * - services/schemas.py (UsabilityFinding)
 *
 * Plus the documented contract for the future HTTP analysis endpoint.
 */

export type SeverityLevel = 'Critical' | 'High' | 'Medium' | 'Low';
export type ConfidenceLevel = 'High' | 'Medium' | 'Low';
export type VerificationStatus = 'Verified' | 'Possible Issue' | 'Unverified' | 'Rejected';
export type ScoreClassification = 'Excellent' | 'Good' | 'Medium' | 'Poor';
export type StageStatus = 'Pending' | 'Running' | 'Completed' | 'Failed';
export type ImageOrientation = 'Landscape' | 'Portrait' | 'Square';
export type NavSection = 'dashboard' | 'history' | 'reports' | 'settings';

export type AnalysisStageId =
  | 'image_loading'
  | 'image_processing'
  | 'color_analysis'
  | 'ocr_text_extraction'
  | 'bounding_boxes_detection'
  | 'accessibility_analysis'
  | 'layout_analysis'
  | 'usability_heuristics'
  | 'final_validation';

export interface AnalysisStageItem {
  id: AnalysisStageId;
  name: string;
  status: StageStatus;
  execution_time_ms?: number | null;
  description: string;
  error_message?: string | null;
}

/** Matches Python schemas/image.py -> ImageMetadata */
export interface BackendImageMetadata {
  filename: string;
  format: string;
  width: number;
  height: number;
  channels: number;
  file_size: number;
}

/** Matches Python schemas/image.py -> ImageProcessingResult */
export interface BackendImageProcessingResult {
  original_image_path: string;
  width: number;
  height: number;
  image_format: string;
  channels: number;
  processed_image_path?: string | null;
  processing_status: 'success' | 'failed' | 'pending';
  metadata?: BackendImageMetadata | null;
  operations_applied: string[];
  scale_factor: number;
  error_message?: string | null;
}

/** Matches Python schemas/ocr.py -> BoundingBox */
export interface BoundingBox {
  x: number;
  y: number;
  width: number;
  height: number;
}

/** Matches Python schemas/ocr.py -> OCRTextElement */
export interface OCRTextElement {
  text: string;
  confidence: number;
  bounding_box: BoundingBox;
  block_number: number;
  paragraph_number: number;
  line_number: number;
}

/** Matches Python schemas/ocr.py -> OCRResult */
export interface BackendOCRResult {
  image_filename: string;
  image_path: string;
  original_width: number;
  original_height: number;
  extracted_text: string;
  elements: OCRTextElement[];
  confidence_scores: number[];
  bounding_boxes: BoundingBox[];
  status: 'success' | 'no_text_detected' | 'failed';
  language: string;
  preprocessing_strategy: string;
  processed_image_path?: string | null;
  error_message?: string | null;
}

/** Matches Python services/schemas.py -> UsabilityFinding (+ optional report extensions) */
export interface UsabilityFinding {
  issue_id: string;
  title: string;
  description: string;
  evidence: string;
  severity: SeverityLevel;
  recommendation: string;
  confidence: ConfidenceLevel;
  verification_status: VerificationStatus;
  category?: string | null;
  affected_element?: string | null;
}

export interface UsabilityScoreSummary {
  overall_score: number | null;
  classification: ScoreClassification | null;
  general_evaluation?: string | null;
}

export interface RecommendationItem {
  id: string;
  title: string;
  priority: SeverityLevel;
  description: string;
  related_issue_ids: string[];
  expected_impact?: string | null;
}

export interface AgentExecutionResult {
  agent_name: string;
  status: StageStatus;
  execution_time_ms?: number | null;
  summary?: string | null;
  findings: UsabilityFinding[];
  raw_output?: unknown;
}

export interface ExecutiveSummaryData {
  overall_score: number | null;
  classification: ScoreClassification | null;
  general_evaluation: string | null;
  total_issues: number | null;
  critical_issues: number | null;
  high_issues: number | null;
  medium_issues: number | null;
  low_issues: number | null;
}

export interface AnalysisResponsePayload {
  analysis_id?: string;
  analyzed_at?: string;
  image_metadata?: BackendImageMetadata | null;
  image_processing?: BackendImageProcessingResult | null;
  ocr?: BackendOCRResult | null;
  annotated_image_url?: string | null;
  annotated_image_base64?: string | null;
  usability_score?: UsabilityScoreSummary | null;
  stages?: Partial<Record<AnalysisStageId, Partial<AnalysisStageItem>>> | AnalysisStageItem[] | null;
  executive_summary?: ExecutiveSummaryData | null;
  issues?: UsabilityFinding[] | null;
  recommendations?: RecommendationItem[] | null;
  agent_results?: AgentExecutionResult[] | null;
  final_conclusion?: string | null;
  pdf_report_url?: string | null;
  raw_response?: unknown;
}

export interface LocalImageFileInfo {
  file: File;
  previewUrl: string;
  filename: string;
  fileType: string;
  format: string;
  fileSize: number;
  width: number;
  height: number;
  orientation: ImageOrientation;
}

export interface AnalysisHistoryEntry {
  id: string;
  timestamp: string;
  filename: string;
  dimensions: string;
  score: number | null;
  classification: ScoreClassification | null;
  totalIssues: number | null;
  status: 'Completed' | 'Failed';
  errorMessage?: string | null;
  result?: AnalysisResponsePayload;
}
