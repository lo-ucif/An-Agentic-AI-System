import axios, { AxiosError, AxiosInstance } from 'axios';
import type {
  AnalysisResponsePayload,
  AnalysisStageItem,
  BackendImageMetadata,
  BackendOCRResult,
  ExecutiveSummaryData,
  ScoreClassification,
  StageStatus,
  UsabilityFinding,
} from '../types/analysis';

/**
 * NOTE ON BACKEND INTEGRATION:
 * Inspection of the Python backend confirmed that Phases 01-04 implement modular
 * Python services (services/image_service.py, services/ocr_service.py,
 * services/annotation_service.py, reports/ocr_report.py) and Pydantic schemas,
 * while `app.py` does not yet expose an HTTP web server or analysis endpoint.
 *
 * This service is strictly decoupled from mock data:
 * - It reads VITE_API_URL (default: http://localhost:8000) and optional
 *   VITE_ANALYZE_ENDPOINT.
 * - If no HTTP endpoint is configured or reachable, it throws a structured
 *   AnalysisApiError so the UI reports the true backend state honestly.
 */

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

export function getAnalyzeEndpointPath(): string | null {
  const configured = (import.meta.env.VITE_ANALYZE_ENDPOINT as string | undefined)?.trim();
  return configured ? configured : null;
}

function createApiClient(): AxiosInstance {
  return axios.create({
    baseURL: getApiBaseUrl(),
    timeout: 120_000,
  });
}

export function classifyUsabilityScore(score: number | null | undefined): ScoreClassification | null {
  if (typeof score !== 'number' || Number.isNaN(score)) {
    return null;
  }
  if (score >= 90) return 'Excellent';
  if (score >= 75) return 'Good';
  if (score >= 50) return 'Medium';
  return 'Poor';
}

export function mergeStageStatuses(
  baseStages: readonly AnalysisStageItem[],
  backendStages: AnalysisResponsePayload['stages'],
): AnalysisStageItem[] {
  if (!backendStages) {
    return baseStages.map((stage) => ({ ...stage }));
  }

  if (Array.isArray(backendStages)) {
    const byId = new Map<string, Partial<AnalysisStageItem>>();
    for (const item of backendStages) {
      if (item?.id) {
        byId.set(item.id, item);
      }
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
  if (payload.executive_summary) {
    return payload.executive_summary;
  }

  const score = payload.usability_score?.overall_score ?? null;
  const classification =
    payload.usability_score?.classification ?? classifyUsabilityScore(score);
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

/**
 * Normalizes a backend response (including partial Phase 03/04 OCR JSON reports or
 * full multi-agent evaluation responses) without fabricating missing scores or findings.
 */
export function normalizeAnalysisPayload(raw: unknown): AnalysisResponsePayload {
  if (!raw || typeof raw !== 'object') {
    throw new AnalysisApiError(
      'Received an empty or non-JSON response from the backend.',
      'INVALID_RESPONSE',
    );
  }

  const data = raw as Record<string, unknown>;

  // Support Phase 04 reports/ocr_report.py shape if returned directly: { image: {...}, ocr: {...} }
  let normalizedOcr = (data.ocr as BackendOCRResult | undefined) ?? null;
  let normalizedMeta = (data.image_metadata as BackendImageMetadata | undefined) ?? null;

  if (
    !normalizedMeta &&
    data.image &&
    typeof data.image === 'object' &&
    'filename' in data.image &&
    'width' in data.image &&
    'height' in data.image
  ) {
    const imgObj = data.image as Record<string, unknown>;
    normalizedMeta = {
      filename: String(imgObj.filename),
      format: String(imgObj.format ?? 'PNG'),
      width: Number(imgObj.width),
      height: Number(imgObj.height),
      channels: Number(imgObj.channels ?? 3),
      file_size: Number(imgObj.file_size ?? 0),
    };
  }

  if (
    normalizedOcr &&
    typeof normalizedOcr === 'object' &&
    !('original_width' in normalizedOcr) &&
    normalizedMeta
  ) {
    const ocrObj = data.ocr as Record<string, unknown>;
    const elements = Array.isArray(ocrObj.elements) ? (ocrObj.elements as BackendOCRResult['elements']) : [];
    normalizedOcr = {
      image_filename: normalizedMeta.filename,
      image_path: String((data.image as Record<string, unknown>)?.path ?? normalizedMeta.filename),
      original_width: normalizedMeta.width,
      original_height: normalizedMeta.height,
      extracted_text: String(ocrObj.extracted_text ?? ''),
      elements,
      confidence_scores: elements.map((e) => e.confidence),
      bounding_boxes: elements.map((e) => e.bounding_box),
      status: (ocrObj.status as BackendOCRResult['status']) ?? 'success',
      language: String(ocrObj.language ?? 'eng'),
      preprocessing_strategy: String(ocrObj.preprocessing_strategy ?? 'original'),
      processed_image_path: (ocrObj.processed_image_path as string | null) ?? null,
    };
  }

  return {
    analysis_id: typeof data.analysis_id === 'string' ? data.analysis_id : undefined,
    analyzed_at: typeof data.analyzed_at === 'string' ? data.analyzed_at : undefined,
    image_metadata: normalizedMeta,
    image_processing: (data.image_processing as AnalysisResponsePayload['image_processing']) ?? null,
    ocr: normalizedOcr,
    annotated_image_url: typeof data.annotated_image_url === 'string' ? data.annotated_image_url : null,
    annotated_image_base64:
      typeof data.annotated_image_base64 === 'string' ? data.annotated_image_base64 : null,
    usability_score: (data.usability_score as AnalysisResponsePayload['usability_score']) ?? null,
    stages: (data.stages as AnalysisResponsePayload['stages']) ?? null,
    executive_summary: (data.executive_summary as AnalysisResponsePayload['executive_summary']) ?? null,
    issues: Array.isArray(data.issues) ? (data.issues as UsabilityFinding[]) : null,
    recommendations: Array.isArray(data.recommendations)
      ? (data.recommendations as AnalysisResponsePayload['recommendations'])
      : null,
    agent_results: Array.isArray(data.agent_results)
      ? (data.agent_results as AnalysisResponsePayload['agent_results'])
      : null,
    final_conclusion: typeof data.final_conclusion === 'string' ? data.final_conclusion : null,
    pdf_report_url: typeof data.pdf_report_url === 'string' ? data.pdf_report_url : null,
    raw_response: raw,
  };
}

export async function analyzeScreenshot(
  file: File,
  options?: {
    onUploadProgress?: (percent: number) => void;
    signal?: AbortSignal;
  },
): Promise<AnalysisResponsePayload> {
  const endpointPath = getAnalyzeEndpointPath();
  if (!endpointPath) {
    throw new AnalysisApiError(
      'Backend HTTP analysis endpoint is not configured yet. The Python backend (Phases 01-04) currently exposes local Python services without an HTTP server.',
      'ENDPOINT_NOT_CONFIGURED',
      null,
      `Set VITE_ANALYZE_ENDPOINT in frontend/.env once the Python API server exposes an upload route on ${getApiBaseUrl()}.`,
    );
  }

  const formData = new FormData();
  formData.append('file', file);

  const client = createApiClient();
  try {
    const response = await client.post<unknown>(endpointPath, formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
      signal: options?.signal,
      onUploadProgress: (event) => {
        if (options?.onUploadProgress && event.total && event.total > 0) {
          const percent = Math.min(100, Math.round((event.loaded / event.total) * 100));
          options.onUploadProgress(percent);
        }
      },
    });

    return normalizeAnalysisPayload(response.data);
  } catch (err) {
    if (err instanceof AnalysisApiError) {
      throw err;
    }
    if (axios.isAxiosError(err)) {
      const axiosErr = err as AxiosError<{ detail?: string; message?: string }>;
      if (!axiosErr.response) {
        throw new AnalysisApiError(
          `Unable to reach the Python backend at ${getApiBaseUrl()}.`,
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
      throw new AnalysisApiError(
        `Backend returned HTTP ${status} from ${endpointPath}: ${serverMsg}`,
        'HTTP_ERROR',
        status,
        serverMsg,
      );
    }
    throw new AnalysisApiError(
      err instanceof Error ? err.message : 'Unexpected analysis request error.',
      'NETWORK_ERROR',
    );
  }
}

export async function checkBackendHealth(): Promise<{
  reachable: boolean;
  apiUrl: string;
  endpointConfigured: boolean;
  message: string;
}> {
  const apiUrl = getApiBaseUrl();
  const endpointPath = getAnalyzeEndpointPath();

  if (!endpointPath) {
    return {
      reachable: false,
      apiUrl,
      endpointConfigured: false,
      message: 'No HTTP analysis endpoint configured (Python backend Phases 01-04 are local modules).',
    };
  }

  try {
    const client = createApiClient();
    await client.get('/', { timeout: 3000 });
    return {
      reachable: true,
      apiUrl,
      endpointConfigured: true,
      message: `Connected to ${apiUrl}`,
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
