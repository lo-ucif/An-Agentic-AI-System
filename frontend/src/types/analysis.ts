/**
 * TypeScript interfaces aligned with the Python FastAPI & Pydantic backend:
 * - schemas/image.py, schemas/ocr.py, schemas/validation.py, schemas/report.py, schemas/research.py
 */

export type SeverityLevel = 'Critical' | 'High' | 'Medium' | 'Low';
export type ConfidenceLevel = 'High' | 'Medium' | 'Low';
export type VerificationStatus = 'Verified' | 'Possible Issue' | 'Unverified' | 'Rejected';
export type ScoreClassification = 'Excellent' | 'Good' | 'Medium' | 'Poor';
export type StageStatus = 'Pending' | 'Running' | 'Completed' | 'Failed';
export type ImageOrientation = 'Landscape' | 'Portrait' | 'Square';
export type NavSection = 'dashboard' | 'research' | 'history' | 'reports' | 'settings';
export type EvaluationMode =
  | 'screenshot_analysis'
  | 'website_interaction'
  | 'complete_evaluation';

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

export interface BackendImageMetadata {
  filename: string;
  format: string;
  width: number;
  height: number;
  channels: number;
  file_size: number;
}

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

export interface BoundingBox {
  x: number;
  y: number;
  width: number;
  height: number;
}

export interface OCRTextElement {
  text: string;
  confidence: number;
  bounding_box: BoundingBox;
  block_number: number;
  paragraph_number: number;
  line_number: number;
}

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

export interface JsonEvaluationReportPayload {
  evaluation_id: string;
  mode: string;
  target_url?: string | null;
  screenshot_info: Record<string, unknown>;
  evaluation_date: string;
  overall_score: number | null;
  classification?: ScoreClassification | null;
  individual_agent_results: Record<
    string,
    {
      agent_name: string;
      status: string;
      score?: number | null;
      summary?: string | null;
      findings_count: number;
      issues: Array<{
        issue_id: string;
        title: string;
        description: string;
        evidence: string;
        severity: string;
        recommendation: string;
        confidence: string;
        verification_status: string;
        category?: string | null;
        affected_element?: string | null;
      }>;
      errors: string[];
    }
  >;
  detected_ui_components: Record<string, unknown>;
  usability_issues: UsabilityFinding[];
  accessibility_issues: UsabilityFinding[];
  consistency_issues: UsabilityFinding[];
  heuristic_findings: UsabilityFinding[];
  interaction_findings: UsabilityFinding[];
  severity_levels: Record<string, number>;
  recommendations: RecommendationItem[];
  validation_status: 'valid' | 'partial' | 'invalid';
  validation_errors: Array<{
    code: string;
    agent_name?: string | null;
    field?: string | null;
    message: string;
    severity: string;
  }>;
  executive_summary: string;
  final_conclusion: string;
}

export interface EvaluationV1Record {
  evaluation_id: string;
  mode: EvaluationMode;
  status: 'queued' | 'running' | 'completed' | 'partial' | 'failed';
  created_at: string;
  updated_at: string;
  target_url?: string | null;
  screenshot_info: Record<string, unknown>;
  agent_statuses: Record<string, string>;
  overall_score: number | null;
  classification?: ScoreClassification | null;
  validation_status?: string | null;
  json_report?: JsonEvaluationReportPayload | null;
  ocr_result?: BackendOCRResult | null;
  annotated_image_base64?: string | null;
  error_message?: string | null;
}

export interface EvaluationStatusResponse {
  evaluation_id: string;
  mode: EvaluationMode;
  status: 'queued' | 'running' | 'completed' | 'partial' | 'failed';
  updated_at: string;
  agent_statuses: Record<string, string>;
  validation_status?: string | null;
  overall_score: number | null;
  error_message?: string | null;
}

export interface EvaluationListSummary {
  total_evaluations: number;
  average_usability_score: number | null;
  critical_issues: number;
  evaluations: Array<{
    evaluation_id: string;
    mode: EvaluationMode;
    status: string;
    created_at: string;
    target_url?: string | null;
    screenshot_filename?: string | null;
    overall_score: number | null;
    classification?: string | null;
    validation_status?: string | null;
    total_issues: number;
    critical_issues: number;
  }>;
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

export interface ResearchComparisonResult {
  experiment_status: 'completed' | 'pending';
  evaluated_screenshots: number;
  screenshots_with_both_ai_and_human: number;
  num_human_experts: number;
  classification_metrics?: {
    true_positives: number;
    false_positives: number;
    false_negatives: number;
    precision: number;
    recall: number;
    f1_score: number;
  } | null;
  ai_average_score?: number | null;
  human_average_score?: number | null;
  mae?: number | null;
  score_differences: Array<{
    screenshot_id: string;
    ai_score: number;
    human_average_score: number;
    difference: number;
    absolute_error: number;
  }>;
  severity_confusion_matrix?: {
    labels: string[];
    matrix: Record<string, Record<string, number>>;
    matched_count: number;
    exact_agreement_rate: number;
  } | null;
  expert_agreement: {
    cohens_kappa?: number | null;
    fleiss_kappa?: number | null;
    num_experts: number;
    notes: string;
  };
  limitations: string[];
  summary: string;
}
