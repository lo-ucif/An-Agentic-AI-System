import axios, { AxiosError, AxiosInstance } from 'axios';
import type {
  AgentExecutionResult,
  AnalysisResponsePayload,
  AnalysisStageItem,
  BackendImageMetadata,
  BackendOCRResult,
  EvaluationListSummary,
  EvaluationMode,
  EvaluationStatusResponse,
  EvaluationV1Record,
  ExecutiveSummaryData,
  ResearchComparisonResult,
  ScoreClassification,
  StageStatus,
  UsabilityFinding,
} from '../types/analysis';

export const DEFAULT_API_URL = 'http://localhost:8000';

export const DEFAULT_ANALYSIS_STAGES: readonly AnalysisStageItem[] = [
  {
    id: 'image_loading',
    name: 'Image Loading',
    status: 'Pending',
    description: 'Validate uploaded screenshot file format, size, and readability.',
  },
  {
    id: 'image_processing',
    name: 'Image Processing',
    status: 'Pending',
    description: 'Extract dimensions, channels, and prepare processed image buffers.',
  },
  {
    id: 'color_analysis',
    name: 'Color Analysis',
    status: 'Pending',
    description: 'Sample measured RGB foreground/background values across UI regions.',
  },
  {
    id: 'ocr_text_extraction',
    name: 'OCR Text Extraction',
    status: 'Pending',
    description: 'Run Tesseract OCR via pytesseract.image_to_data() for visible text.',
  },
  {
    id: 'bounding_boxes_detection',
    name: 'Bounding Boxes Detection',
    status: 'Pending',
    description: 'Map detected text coordinates back to original screenshot dimensions.',
  },
  {
    id: 'accessibility_analysis',
    name: 'Accessibility Analysis',
    status: 'Pending',
    description: 'Inspect readability, non-color cues, labels, and contrast evidence.',
  },
  {
    id: 'layout_analysis',
    name: 'Layout Analysis',
    status: 'Pending',
    description: 'Evaluate alignment, spacing, grouping, hierarchy, and visual comfort.',
  },
  {
    id: 'usability_heuristics',
    name: 'Usability Heuristics',
    status: 'Pending',
    description: "Evaluate interface compliance against Nielsen's 10 Heuristics.",
  },
  {
    id: 'final_validation',
    name: 'Final Validation',
    status: 'Pending',
    description: 'Audit evidence, deduplicate findings, and compile the final report.',
  },
] as const;

export const SEVEN_AGENTS_ORDER: readonly { key: string; label: string }[] = [
  { key: 'perception', label: '1. Perception Agent' },
  { key: 'usability', label: '2. Usability Agent' },
  { key: 'accessibility', label: '3. Accessibility Agent' },
  { key: 'consistency', label: '4. Consistency Agent' },
  { key: 'heuristic', label: '5. Heuristic Agent' },
  { key: 'evaluation', label: '6. Evaluation Agent' },
  { key: 'report', label: '7. Report Agent' },
] as const;

export class AnalysisApiError extends Error {
  public readonly statusCode: number | null;
  public readonly code: 'ENDPOINT_NOT_CONFIGURED' | 'NETWORK_ERROR' | 'HTTP_ERROR' | 'INVALID_RESPONSE';
  public readonly details?: string;

  constructor(
    message: string,
    code: 'ENDPOINT_NOT_CONFIGURED' | 'NETWORK_ERROR' | 'HTTP_ERROR' | 'INVALID_RESPONSE',
    statusCode: number | null = null,
    details?: string,
  ) {
    super(message);
    this.name = 'AnalysisApiError';
    this.code = code;
    this.statusCode = statusCode;
    this.details = details;
  }
}

export function getApiBaseUrl(): string {
  const configured = (import.meta.env.VITE_API_URL as string | undefined)?.trim();
  return configured || DEFAULT_API_URL;
}

export function getAnalyzeEndpointPath(): string {
  const configured = (import.meta.env.VITE_ANALYZE_ENDPOINT as string | undefined)?.trim();
  return configured || '/api/v1/evaluations';
}

function createApiClient(): AxiosInstance {
  return axios.create({
    baseURL: getApiBaseUrl(),
    timeout: 120_000,
  });
}

function wrapAxiosError(err: unknown, contextLabel: string): AnalysisApiError {
  if (err instanceof AnalysisApiError) return err;
  if (axios.isAxiosError(err)) {
    const axiosErr = err as AxiosError<{ detail?: string; message?: string }>;
    if (!axiosErr.response) {
      return new AnalysisApiError(
        `Unable to reach the FastAPI backend at ${getApiBaseUrl()}.`,
        'NETWORK_ERROR',
        null,
        axiosErr.message,
      );
    }
    const status = axiosErr.response.status;
    const serverMsg =
      axiosErr.response.data?.detail ||
      axiosErr.response.data?.message ||
      axiosErr.message;
    return new AnalysisApiError(
      `${contextLabel} (HTTP ${status}): ${serverMsg}`,
      'HTTP_ERROR',
      status,
      serverMsg,
    );
  }
  return new AnalysisApiError(
    err instanceof Error ? err.message : `${contextLabel} failed.`,
    'NETWORK_ERROR',
  );
}

export function classifyUsabilityScore(score: number | null | undefined): ScoreClassification | null {
  if (typeof score !== 'number' || Number.isNaN(score)) return null;
  if (score >= 90) return 'Excellent';
  if (score >= 75) return 'Good';
  if (score >= 50) return 'Medium';
  return 'Poor';
}

export function mergeStageStatuses(
  baseStages: readonly AnalysisStageItem[],
  backendStages: AnalysisResponsePayload['stages'],
): AnalysisStageItem[] {
  if (!backendStages) return baseStages.map((s) => ({ ...s }));
  if (Array.isArray(backendStages)) {
    const byId = new Map<string, Partial<AnalysisStageItem>>();
    for (const item of backendStages) {
      if (item?.id) byId.set(item.id, item);
    }
    return baseStages.map((stage) => {
      const update = byId.get(stage.id);
      if (!update) return { ...stage };
      return {
        ...stage,
        status: (update.status as StageStatus | undefined) ?? stage.status,
        execution_time_ms: update.execution_time_ms ?? stage.execution_time_ms ?? null,
        description: update.description ?? stage.description,
        error_message: update.error_message ?? null,
      };
    });
  }
  return baseStages.map((stage) => {
    const update = backendStages[stage.id];
    if (!update) return { ...stage };
    return {
      ...stage,
      status: (update.status as StageStatus | undefined) ?? stage.status,
      execution_time_ms: update.execution_time_ms ?? stage.execution_time_ms ?? null,
      description: update.description ?? stage.description,
      error_message: update.error_message ?? null,
    };
  });
}

export function deriveExecutiveSummary(payload: AnalysisResponsePayload): ExecutiveSummaryData {
  if (payload.executive_summary) return payload.executive_summary;
  const score = payload.usability_score?.overall_score ?? null;
  const classification = payload.usability_score?.classification ?? classifyUsabilityScore(score);
  const issues: UsabilityFinding[] | null = payload.issues ?? null;
  if (!issues) {
    return {
      overall_score: score,
      classification,
      general_evaluation: payload.usability_score?.general_evaluation ?? null,
      total_issues: null,
      critical_issues: null,
      high_issues: null,
      medium_issues: null,
      low_issues: null,
    };
  }
  return {
    overall_score: score,
    classification,
    general_evaluation: payload.usability_score?.general_evaluation ?? null,
    total_issues: issues.length,
    critical_issues: issues.filter((i) => i.severity === 'Critical').length,
    high_issues: issues.filter((i) => i.severity === 'High').length,
    medium_issues: issues.filter((i) => i.severity === 'Medium').length,
    low_issues: issues.filter((i) => i.severity === 'Low').length,
  };
}

function toStageStatus(raw: string | undefined): StageStatus {
  const lowered = (raw || '').toLowerCase();
  if (lowered === 'completed') return 'Completed';
  if (lowered === 'running') return 'Running';
  if (lowered === 'failed' || lowered === 'malformed') return 'Failed';
  return 'Pending';
}

function capitalizeSeverity(sev: string): UsabilityFinding['severity'] {
  const lowered = sev.toLowerCase();
  if (lowered === 'critical') return 'Critical';
  if (lowered === 'high') return 'High';
  if (lowered === 'medium') return 'Medium';
  return 'Low';
}

function capitalizeConfidence(conf: string): UsabilityFinding['confidence'] {
  const lowered = conf.toLowerCase();
  if (lowered === 'high') return 'High';
  if (lowered === 'low') return 'Low';
  return 'Medium';
}

export function mapV1RecordToAnalysisPayload(record: EvaluationV1Record): AnalysisResponsePayload {
  const report = record.json_report;
  const info = record.screenshot_info as Partial<BackendImageMetadata>;

  const imageMeta: BackendImageMetadata | null =
    info && typeof info.width === 'number' && typeof info.height === 'number'
      ? {
          filename: String(info.filename || 'screenshot.png'),
          format: String(info.format || 'PNG'),
          width: Number(info.width),
          height: Number(info.height),
          channels: Number(info.channels ?? 3),
          file_size: Number(info.file_size ?? 0),
        }
      : null;

  const combinedIssues: UsabilityFinding[] | null = report
    ? [
        ...report.usability_issues,
        ...report.accessibility_issues,
        ...report.consistency_issues,
        ...report.heuristic_findings,
        ...report.interaction_findings,
      ]
    : null;

  const agentResults: AgentExecutionResult[] | null = report
    ? Object.values(report.individual_agent_results).map((ag) => ({
        agent_name: ag.agent_name,
        status: toStageStatus(ag.status),
        summary: ag.summary ?? null,
        findings: ag.issues.map((i) => ({
          issue_id: i.issue_id,
          title: i.title,
          description: i.description,
          evidence: i.evidence,
          severity: capitalizeSeverity(i.severity),
          recommendation: i.recommendation,
          confidence: capitalizeConfidence(i.confidence),
          verification_status: (i.verification_status as UsabilityFinding['verification_status']) || 'Possible Issue',
          category: i.category ?? null,
          affected_element: i.affected_element ?? null,
        })),
      }))
    : null;

  const stages: Partial<Record<AnalysisStageItem['id'], Partial<AnalysisStageItem>>> = {
    image_loading: { status: imageMeta ? 'Completed' : toStageStatus(record.agent_statuses.perception) },
    image_processing: { status: imageMeta ? 'Completed' : 'Pending' },
    color_analysis: { status: imageMeta ? 'Completed' : 'Pending' },
    ocr_text_extraction: { status: record.ocr_result ? 'Completed' : 'Pending' },
    bounding_boxes_detection: { status: record.annotated_image_base64 ? 'Completed' : 'Pending' },
    accessibility_analysis: { status: toStageStatus(record.agent_statuses.accessibility) },
    layout_analysis: { status: toStageStatus(record.agent_statuses.consistency) },
    usability_heuristics: { status: toStageStatus(record.agent_statuses.heuristic) },
    final_validation: { status: toStageStatus(record.agent_statuses.evaluation) },
  };

  return {
    analysis_id: record.evaluation_id,
    analyzed_at: record.updated_at,
    image_metadata: imageMeta,
    ocr: record.ocr_result ?? null,
    annotated_image_base64: record.annotated_image_base64 ?? null,
    usability_score:
      report || record.overall_score !== null
        ? {
            overall_score: record.overall_score,
            classification: record.classification ?? classifyUsabilityScore(record.overall_score),
            general_evaluation: report?.executive_summary ?? null,
          }
        : null,
    stages,
    issues: combinedIssues,
    recommendations: report?.recommendations ?? null,
    agent_results: agentResults,
    final_conclusion: report?.final_conclusion ?? null,
    raw_response: record,
  };
}

export async function createEvaluation(params: {
  mode: EvaluationMode;
  file?: File | null;
  targetUrl?: string | null;
  onUploadProgress?: (percent: number) => void;
}): Promise<EvaluationV1Record> {
  const formData = new FormData();
  formData.append('mode', params.mode);
  if (params.targetUrl && params.targetUrl.trim()) {
    formData.append('target_url', params.targetUrl.trim());
  }
  if (params.file) {
    formData.append('file', params.file);
  }

  try {
    const client = createApiClient();
    const response = await client.post<EvaluationV1Record>('/api/v1/evaluations', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
      onUploadProgress: (evt) => {
        if (params.onUploadProgress && evt.total && evt.total > 0) {
          params.onUploadProgress(Math.min(100, Math.round((evt.loaded / evt.total) * 100)));
        }
      },
    });
    return response.data;
  } catch (err) {
    throw wrapAxiosError(err, 'Failed to start evaluation');
  }
}

export async function getEvaluationStatus(
  evaluationId: string,
): Promise<EvaluationStatusResponse> {
  try {
    const response = await createApiClient().get<EvaluationStatusResponse>(
      `/api/v1/evaluations/${evaluationId}/status`,
    );
    return response.data;
  } catch (err) {
    throw wrapAxiosError(err, 'Failed to fetch evaluation status');
  }
}

export async function getEvaluation(evaluationId: string): Promise<EvaluationV1Record> {
  try {
    const response = await createApiClient().get<EvaluationV1Record>(
      `/api/v1/evaluations/${evaluationId}`,
    );
    return response.data;
  } catch (err) {
    throw wrapAxiosError(err, 'Failed to fetch evaluation record');
  }
}

export async function listEvaluations(): Promise<EvaluationListSummary> {
  try {
    const response = await createApiClient().get<EvaluationListSummary>(
      '/api/v1/evaluations',
    );
    return response.data;
  } catch (err) {
    throw wrapAxiosError(err, 'Failed to list evaluations');
  }
}

export function getEvaluationJsonReportUrl(evaluationId: string): string {
  return `${getApiBaseUrl()}/api/v1/evaluations/${evaluationId}/report/json`;
}

export function getEvaluationHtmlReportUrl(evaluationId: string): string {
  return `${getApiBaseUrl()}/api/v1/evaluations/${evaluationId}/report/html`;
}

export async function fetchEvaluationJsonReport(evaluationId: string): Promise<unknown> {
  try {
    const response = await createApiClient().get<unknown>(
      `/api/v1/evaluations/${evaluationId}/report/json`,
    );
    return response.data;
  } catch (err) {
    throw wrapAxiosError(err, 'Failed to download JSON report');
  }
}

export async function fetchResearchComparison(): Promise<ResearchComparisonResult> {
  try {
    const response = await createApiClient().get<ResearchComparisonResult>(
      '/api/v1/research/comparison',
    );
    return response.data;
  } catch (err) {
    throw wrapAxiosError(err, 'Failed to fetch Phase 14 research comparison');
  }
}

export function getResearchReportJsonUrl(): string {
  return `${getApiBaseUrl()}/api/v1/research/report/json`;
}

export function getResearchReportHtmlUrl(): string {
  return `${getApiBaseUrl()}/api/v1/research/report/html`;
}

export async function checkBackendHealth(): Promise<{
  reachable: boolean;
  apiUrl: string;
  endpointConfigured: boolean;
  message: string;
}> {
  const apiUrl = getApiBaseUrl();
  try {
    await createApiClient().get('/', { timeout: 3000 });
    return {
      reachable: true,
      apiUrl,
      endpointConfigured: true,
      message: `Connected to FastAPI at ${apiUrl}`,
    };
  } catch (err) {
    const detail = err instanceof Error ? err.message : 'Connection failed';
    return {
      reachable: false,
      apiUrl,
      endpointConfigured: true,
      message: `Backend unreachable at ${apiUrl}: ${detail}`,
    };
  }
}

export function normalizeAnalysisPayload(raw: unknown): AnalysisResponsePayload {
  if (!raw || typeof raw !== 'object') {
    throw new AnalysisApiError('Empty response from backend.', 'INVALID_RESPONSE');
  }
  const data = raw as Record<string, unknown>;
  if ('evaluation_id' in data && 'agent_statuses' in data) {
    return mapV1RecordToAnalysisPayload(data as unknown as EvaluationV1Record);
  }
  return {
    analysis_id: typeof data.analysis_id === 'string' ? data.analysis_id : undefined,
    analyzed_at: typeof data.analyzed_at === 'string' ? data.analyzed_at : undefined,
    image_metadata: (data.image_metadata as BackendImageMetadata | undefined) ?? null,
    ocr: (data.ocr as BackendOCRResult | undefined) ?? null,
    annotated_image_base64:
      typeof data.annotated_image_base64 === 'string' ? data.annotated_image_base64 : null,
    usability_score: (data.usability_score as AnalysisResponsePayload['usability_score']) ?? null,
    stages: (data.stages as AnalysisResponsePayload['stages']) ?? null,
    issues: Array.isArray(data.issues) ? (data.issues as UsabilityFinding[]) : null,
    recommendations: Array.isArray(data.recommendations)
      ? (data.recommendations as AnalysisResponsePayload['recommendations'])
      : null,
    agent_results: Array.isArray(data.agent_results)
      ? (data.agent_results as AgentExecutionResult[])
      : null,
    final_conclusion: typeof data.final_conclusion === 'string' ? data.final_conclusion : null,
    raw_response: raw,
  };
}
