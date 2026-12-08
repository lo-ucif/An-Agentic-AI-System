import { useCallback, useEffect, useState } from 'react';
import {
  AnalysisApiError,
  analyzeScreenshot,
  DEFAULT_ANALYSIS_STAGES,
  deriveExecutiveSummary,
  mergeStageStatuses,
} from '../services/analysisService';
import type {
  AnalysisHistoryEntry,
  AnalysisResponsePayload,
  AnalysisStageItem,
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
    img.onload = () => {
      resolve({
        width: img.naturalWidth,
        height: img.naturalHeight,
        previewUrl,
      });
    };
    img.onerror = () => {
      URL.revokeObjectURL(previewUrl);
      reject(new Error('Could not read image dimensions. The file may be corrupted.'));
    };
    img.src = previewUrl;
  });
}

export function useAnalysis() {
  const [selectedImage, setSelectedImage] = useState<LocalImageFileInfo | null>(null);
  const [validationError, setValidationError] = useState<string | null>(null);
  const [apiError, setApiError] = useState<{
    message: string;
    details?: string;
    code?: string;
  } | null>(null);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [uploadProgress, setUploadProgress] = useState<number>(0);
  const [stages, setStages] = useState<AnalysisStageItem[]>(() =>
    DEFAULT_ANALYSIS_STAGES.map((s) => ({ ...s })),
  );
  const [analysisResult, setAnalysisResult] = useState<AnalysisResponsePayload | null>(null);
  const [history, setHistory] = useState<AnalysisHistoryEntry[]>([]);

  useEffect(() => {
    return () => {
      if (selectedImage?.previewUrl) {
        URL.revokeObjectURL(selectedImage.previewUrl);
      }
    };
  }, [selectedImage?.previewUrl]);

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
        if (prev?.previewUrl) {
          URL.revokeObjectURL(prev.previewUrl);
        }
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
      setUploadProgress(0);
      setStages(DEFAULT_ANALYSIS_STAGES.map((s) => ({ ...s })));
    } catch (err) {
      setValidationError(err instanceof Error ? err.message : 'Invalid image file.');
    }
  }, []);

  const clearAnalysis = useCallback(() => {
    setSelectedImage((prev) => {
      if (prev?.previewUrl) {
        URL.revokeObjectURL(prev.previewUrl);
      }
      return null;
    });
    setValidationError(null);
    setApiError(null);
    setIsAnalyzing(false);
    setUploadProgress(0);
    setAnalysisResult(null);
    setStages(DEFAULT_ANALYSIS_STAGES.map((s) => ({ ...s })));
  }, []);

  const runAnalysis = useCallback(async () => {
    if (!selectedImage || isAnalyzing) {
      return;
    }

    setValidationError(null);
    setApiError(null);
    setIsAnalyzing(true);
    setUploadProgress(0);
    setAnalysisResult(null);

    // Mark only Image Loading as Running while the upload request is actively in flight.
    // All other stages remain Pending until confirmed by the backend response.
    setStages(
      DEFAULT_ANALYSIS_STAGES.map((stage) =>
        stage.id === 'image_loading'
          ? { ...stage, status: 'Running', error_message: null }
          : { ...stage, status: 'Pending', error_message: null },
      ),
    );

    try {
      const result = await analyzeScreenshot(selectedImage.file, {
        onUploadProgress: (percent) => setUploadProgress(percent),
      });

      setAnalysisResult(result);
      // Update only stages explicitly confirmed by the backend; never fabricate Completed status.
      setStages(mergeStageStatuses(DEFAULT_ANALYSIS_STAGES, result.stages));

      const summary = deriveExecutiveSummary(result);
      setHistory((prev) => [
        {
          id: result.analysis_id ?? `run-${Date.now()}`,
          timestamp: result.analyzed_at ?? new Date().toISOString(),
          filename: selectedImage.filename,
          dimensions: `${selectedImage.width} × ${selectedImage.height} px`,
          score: summary.overall_score,
          classification: summary.classification,
          totalIssues: summary.total_issues,
          status: 'Completed',
          result,
        },
        ...prev,
      ]);
    } catch (err) {
      const apiErr = err instanceof AnalysisApiError ? err : null;
      const message =
        apiErr?.message ??
        (err instanceof Error ? err.message : 'Failed to analyze screenshot.');

      setApiError({
        message,
        details: apiErr?.details,
        code: apiErr?.code,
      });

      setStages(
        DEFAULT_ANALYSIS_STAGES.map((stage) =>
          stage.id === 'image_loading'
            ? { ...stage, status: 'Failed', error_message: message }
            : { ...stage, status: 'Pending', error_message: null },
        ),
      );

      setHistory((prev) => [
        {
          id: `err-${Date.now()}`,
          timestamp: new Date().toISOString(),
          filename: selectedImage.filename,
          dimensions: `${selectedImage.width} × ${selectedImage.height} px`,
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
  }, [selectedImage, isAnalyzing]);

  return {
    selectedImage,
    validationError,
    apiError,
    isAnalyzing,
    uploadProgress,
    stages,
    analysisResult,
    history,
    selectImage,
    clearAnalysis,
    runAnalysis,
  };
}
