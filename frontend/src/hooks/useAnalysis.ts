import { useCallback, useEffect, useState } from 'react';
import {
  AnalysisApiError,
  createEvaluation,
  DEFAULT_ANALYSIS_STAGES,
  deriveExecutiveSummary,
  getEvaluation,
  getEvaluationStatus,
  listEvaluations,
  mapV1RecordToAnalysisPayload,
  mergeStageStatuses,
  SEVEN_AGENTS_ORDER,
} from '../services/analysisService';
import type {
  AnalysisHistoryEntry,
  AnalysisResponsePayload,
  AnalysisStageItem,
  EvaluationListSummary,
  EvaluationMode,
  ImageOrientation,
  LocalImageFileInfo,
} from '../types/analysis';

const ALLOWED_EXTENSIONS = ['.png', '.jpg', '.jpeg', '.webp'];
const ALLOWED_MIME_TYPES = new Set(['image/png', 'image/jpeg', 'image/webp']);

function detectOrientation(width: number, height: number): ImageOrientation {
  if (width > height) return 'Landscape';
  if (height > width) return 'Portrait';
  return 'Square';
}

function formatFromFile(file: File): string {
  const ext = file.name.split('.').pop()?.toUpperCase();
  if (ext === 'JPG') return 'JPEG';
  if (ext && ['PNG', 'JPEG', 'WEBP'].includes(ext)) return ext;
  if (file.type === 'image/png') return 'PNG';
  if (file.type === 'image/jpeg') return 'JPEG';
  if (file.type === 'image/webp') return 'WEBP';
  return 'Unknown';
}

export function validateScreenshotFile(file: File): string | null {
  const lowerName = file.name.toLowerCase();
  const hasAllowedExt = ALLOWED_EXTENSIONS.some((ext) => lowerName.endsWith(ext));
  const hasAllowedMime = !file.type || ALLOWED_MIME_TYPES.has(file.type.toLowerCase());
  if (!hasAllowedExt || !hasAllowedMime) {
    return 'Unsupported file format. Please select a PNG, JPG, JPEG, or WEBP screenshot.';
  }
  if (file.size <= 0) {
    return 'Selected file is empty (0 bytes). Please choose a valid screenshot.';
  }
  return null;
}

function readImageDimensions(file: File): Promise<{ width: number; height: number; previewUrl: string }> {
  return new Promise((resolve, reject) => {
    const previewUrl = URL.createObjectURL(file);
    const img = new Image();
    img.onload = () => resolve({ width: img.naturalWidth, height: img.naturalHeight, previewUrl });
    img.onerror = () => {
      URL.revokeObjectURL(previewUrl);
      reject(new Error('Could not read image dimensions. The file may be corrupted.'));
    };
    img.src = previewUrl;
  });
}

function initialAgentStatuses(): Record<string, string> {
  const statuses: Record<string, string> = {};
  for (const ag of SEVEN_AGENTS_ORDER) {
    statuses[ag.key] = 'Pending';
  }
  return statuses;
}

export function useAnalysis() {
  const [selectedImage, setSelectedImage] = useState<LocalImageFileInfo | null>(null);
  const [evaluationMode, setEvaluationMode] = useState<EvaluationMode>('screenshot_analysis');
  const [targetUrl, setTargetUrl] = useState<string>('');
  const [validationError, setValidationError] = useState<string | null>(null);
  const [apiError, setApiError] = useState<{ message: string; details?: string; code?: string } | null>(null);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [uploadProgress, setUploadProgress] = useState<number>(0);
  const [activeEvaluationId, setActiveEvaluationId] = useState<string | null>(null);
  const [agentStatuses, setAgentStatuses] = useState<Record<string, string>>(initialAgentStatuses);
  const [stages, setStages] = useState<AnalysisStageItem[]>(() =>
    DEFAULT_ANALYSIS_STAGES.map((s) => ({ ...s })),
  );
  const [analysisResult, setAnalysisResult] = useState<AnalysisResponsePayload | null>(null);
  const [history, setHistory] = useState<AnalysisHistoryEntry[]>([]);
  const [dashboardStats, setDashboardStats] = useState<EvaluationListSummary | null>(null);

  useEffect(() => {
    return () => {
      if (selectedImage?.previewUrl) URL.revokeObjectURL(selectedImage.previewUrl);
    };
  }, [selectedImage?.previewUrl]);

  const refreshDashboardSummary = useCallback(async () => {
    try {
      const summary = await listEvaluations();
      setDashboardStats(summary);
    } catch {
      // Backend might be offline initially; leave dashboardStats untouched.
    }
  }, []);

  useEffect(() => {
    refreshDashboardSummary();
  }, [refreshDashboardSummary]);

  const selectImage = useCallback(async (file: File) => {
    setValidationError(null);
    setApiError(null);
    const fileErr = validateScreenshotFile(file);
    if (fileErr) {
      setValidationError(fileErr);
      return;
    }
    try {
      const { width, height, previewUrl } = await readImageDimensions(file);
      setSelectedImage((prev) => {
        if (prev?.previewUrl) URL.revokeObjectURL(prev.previewUrl);
        return {
          file,
          previewUrl,
          filename: file.name,
          fileType: file.type || `image/${formatFromFile(file).toLowerCase()}`,
          format: formatFromFile(file),
          fileSize: file.size,
          width,
          height,
          orientation: detectOrientation(width, height),
        };
      });
      setAnalysisResult(null);
      setActiveEvaluationId(null);
      setUploadProgress(0);
      setAgentStatuses(initialAgentStatuses());
      setStages(DEFAULT_ANALYSIS_STAGES.map((s) => ({ ...s })));
    } catch (err) {
      setValidationError(err instanceof Error ? err.message : 'Invalid image file.');
    }
  }, []);

  const clearAnalysis = useCallback(() => {
    setSelectedImage((prev) => {
      if (prev?.previewUrl) URL.revokeObjectURL(prev.previewUrl);
      return null;
    });
    setValidationError(null);
    setApiError(null);
    setIsAnalyzing(false);
    setUploadProgress(0);
    setActiveEvaluationId(null);
    setAgentStatuses(initialAgentStatuses());
    setAnalysisResult(null);
    setStages(DEFAULT_ANALYSIS_STAGES.map((s) => ({ ...s })));
  }, []);

  const runAnalysis = useCallback(async () => {
    if (isAnalyzing) return;

    const cleanedUrl = targetUrl.trim();
    if (evaluationMode === 'screenshot_analysis' && !selectedImage) {
      setValidationError('Please upload a UI screenshot for Screenshot Analysis.');
      return;
    }
    if (evaluationMode === 'website_interaction' && !cleanedUrl) {
      setValidationError('Please enter a website URL (http:// or https://) for Website Interaction Analysis.');
      return;
    }
    if (evaluationMode === 'complete_evaluation' && (!selectedImage || !cleanedUrl)) {
      setValidationError('Complete Evaluation requires both a screenshot and a target website URL.');
      return;
    }
    if (cleanedUrl && !/^https?:\/\/.+/i.test(cleanedUrl)) {
      setValidationError('Website URL must start with http:// or https://');
      return;
    }

    setValidationError(null);
    setApiError(null);
    setIsAnalyzing(true);
    setUploadProgress(0);
    setAnalysisResult(null);
    setAgentStatuses(initialAgentStatuses());
    setStages(
      DEFAULT_ANALYSIS_STAGES.map((s) =>
        s.id === 'image_loading' ? { ...s, status: 'Running' } : { ...s, status: 'Pending' },
      ),
    );

    try {
      const created = await createEvaluation({
        mode: evaluationMode,
        file: selectedImage?.file ?? null,
        targetUrl: cleanedUrl || null,
        onUploadProgress: (pct) => setUploadProgress(pct),
      });

      setActiveEvaluationId(created.evaluation_id);
      setAgentStatuses(created.agent_statuses);

      let currentStatus = created.status;
      let attempts = 0;
      while ((currentStatus === 'queued' || currentStatus === 'running') && attempts < 60) {
        await new Promise((res) => setTimeout(res, 600));
        const statusResp = await getEvaluationStatus(created.evaluation_id);
        setAgentStatuses(statusResp.agent_statuses);
        currentStatus = statusResp.status;
        attempts += 1;
      }

      const fullRecord = await getEvaluation(created.evaluation_id);
      setAgentStatuses(fullRecord.agent_statuses);
      const mapped = mapV1RecordToAnalysisPayload(fullRecord);
      setAnalysisResult(mapped);
      setStages(mergeStageStatuses(DEFAULT_ANALYSIS_STAGES, mapped.stages));

      if (fullRecord.error_message && fullRecord.status === 'failed') {
        setApiError({
          message: fullRecord.error_message,
          code: 'HTTP_ERROR',
        });
      }

      const summary = deriveExecutiveSummary(mapped);
      setHistory((prev) => [
        {
          id: fullRecord.evaluation_id,
          timestamp: fullRecord.updated_at,
          filename: selectedImage?.filename ?? cleanedUrl ?? fullRecord.evaluation_id,
          dimensions: selectedImage
            ? `${selectedImage.width} × ${selectedImage.height} px`
            : 'Live URL',
          score: summary.overall_score,
          classification: summary.classification,
          totalIssues: summary.total_issues,
          status: fullRecord.status === 'failed' ? 'Failed' : 'Completed',
          errorMessage: fullRecord.error_message,
          result: mapped,
        },
        ...prev,
      ]);

      await refreshDashboardSummary();
    } catch (err) {
      const apiErr = err instanceof AnalysisApiError ? err : null;
      const message =
        apiErr?.message ?? (err instanceof Error ? err.message : 'Failed to start evaluation.');
      setApiError({ message, details: apiErr?.details, code: apiErr?.code });
      setStages(
        DEFAULT_ANALYSIS_STAGES.map((s) =>
          s.id === 'image_loading' ? { ...s, status: 'Failed', error_message: message } : { ...s },
        ),
      );
      setHistory((prev) => [
        {
          id: `err-${Date.now()}`,
          timestamp: new Date().toISOString(),
          filename: selectedImage?.filename ?? cleanedUrl ?? 'Evaluation',
          dimensions: selectedImage ? `${selectedImage.width} × ${selectedImage.height} px` : 'URL',
          score: null,
          classification: null,
          totalIssues: null,
          status: 'Failed',
          errorMessage: message,
        },
        ...prev,
      ]);
    } finally {
      setIsAnalyzing(false);
    }
  }, [isAnalyzing, targetUrl, evaluationMode, selectedImage, refreshDashboardSummary]);

  return {
    selectedImage,
    evaluationMode,
    setEvaluationMode,
    targetUrl,
    setTargetUrl,
    validationError,
    apiError,
    isAnalyzing,
    uploadProgress,
    activeEvaluationId,
    agentStatuses,
    stages,
    analysisResult,
    history,
    dashboardStats,
    selectImage,
    clearAnalysis,
    runAnalysis,
    refreshDashboardSummary,
  };
}
