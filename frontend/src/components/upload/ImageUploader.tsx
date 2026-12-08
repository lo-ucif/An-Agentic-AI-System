import React, { useRef, useState } from 'react';
import {
  AlertCircle,
  FileImage,
  Globe,
  Layers,
  Loader2,
  Play,
  RefreshCw,
  Trash2,
  UploadCloud,
} from 'lucide-react';
import type { EvaluationMode, LocalImageFileInfo } from '../../types/analysis';

interface ImageUploaderProps {
  selectedImage: LocalImageFileInfo | null;
  evaluationMode: EvaluationMode;
  targetUrl: string;
  validationError: string | null;
  isAnalyzing: boolean;
  uploadProgress: number;
  onModeChange: (mode: EvaluationMode) => void;
  onTargetUrlChange: (url: string) => void;
  onSelectFile: (file: File) => void;
  onRemoveImage: () => void;
  onAnalyze: () => void;
}

export function formatFileSize(bytes: number): string {
  if (bytes <= 0) return '0 B';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

const MODES: { id: EvaluationMode; label: string; hint: string }[] = [
  {
    id: 'screenshot_analysis',
    label: 'Screenshot Analysis',
    hint: 'Static UI evaluation from uploaded screenshot',
  },
  {
    id: 'website_interaction',
    label: 'Website Interaction Analysis',
    hint: 'Playwright browser simulation + visual evaluation from live URL',
  },
  {
    id: 'complete_evaluation',
    label: 'Complete Evaluation',
    hint: 'Combined screenshot + live Playwright website evaluation',
  },
];

export const ImageUploader: React.FC<ImageUploaderProps> = ({
  selectedImage,
  evaluationMode,
  targetUrl,
  validationError,
  isAnalyzing,
  uploadProgress,
  onModeChange,
  onTargetUrlChange,
  onSelectFile,
  onRemoveImage,
  onAnalyze,
}) => {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [isDragging, setIsDragging] = useState(false);

  const needsUrl =
    evaluationMode === 'website_interaction' ||
    evaluationMode === 'complete_evaluation';
  const needsScreenshot =
    evaluationMode === 'screenshot_analysis' ||
    evaluationMode === 'complete_evaluation';

  const canSubmit =
    !isAnalyzing &&
    (!needsScreenshot || Boolean(selectedImage)) &&
    (!needsUrl || targetUrl.trim().length > 0);

  const handleFiles = (files: FileList | null) => {
    if (!files || files.length === 0) return;
    onSelectFile(files[0]);
  };

  const handleDrop = (event: React.DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setIsDragging(false);
    if (isAnalyzing) return;
    handleFiles(event.dataTransfer.files);
  };

  return (
    <section className="rounded-2xl bg-white border border-slate-200 shadow-xs p-5 sm:p-6 space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-base font-semibold text-slate-900">
            New Usability Evaluation
          </h2>
          <p className="text-xs text-slate-500 mt-0.5">
            Select evaluation mode, provide a UI screenshot and/or website URL.
          </p>
        </div>
        {selectedImage && (
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => inputRef.current?.click()}
              disabled={isAnalyzing}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              Replace
            </button>
            <button
              type="button"
              onClick={onRemoveImage}
              disabled={isAnalyzing}
              className="inline-flex items-center gap-1.5 rounded-lg border border-red-200 bg-red-50/60 px-2.5 py-1.5 text-xs font-medium text-red-700 hover:bg-red-100/70 disabled:opacity-50"
            >
              <Trash2 className="h-3.5 w-3.5" />
              Remove
            </button>
          </div>
        )}
      </div>

      {/* Evaluation Mode Selector */}
      <div>
        <label className="flex items-center gap-1.5 text-xs font-semibold text-slate-700 mb-2">
          <Layers className="h-3.5 w-3.5 text-teal-700" />
          Evaluation Mode
        </label>
        <div
          role="radiogroup"
          aria-label="Evaluation Mode"
          className="grid grid-cols-1 sm:grid-cols-3 gap-2.5"
        >
          {MODES.map((m) => {
            const active = evaluationMode === m.id;
            return (
              <button
                key={m.id}
                type="button"
                role="radio"
                aria-checked={active}
                disabled={isAnalyzing}
                onClick={() => onModeChange(m.id)}
                className={`text-left rounded-xl border p-3 transition ${
                  active
                    ? 'border-teal-600 bg-teal-50/60 ring-1 ring-teal-600/30'
                    : 'border-slate-200 bg-white hover:bg-slate-50'
                } disabled:opacity-60`}
              >
                <p
                  className={`text-xs font-semibold ${
                    active ? 'text-teal-900' : 'text-slate-800'
                  }`}
                >
                  {m.label}
                </p>
                <p className="text-[11px] text-slate-500 mt-0.5 leading-snug">
                  {m.hint}
                </p>
              </button>
            );
          })}
        </div>
      </div>

      {/* Website URL Input */}
      <div>
        <label
          htmlFor="target-url-input"
          className="flex items-center gap-1.5 text-xs font-semibold text-slate-700 mb-1.5"
        >
          <Globe className="h-3.5 w-3.5 text-teal-700" />
          Website URL {needsUrl ? '(Required)' : '(Optional)'}
        </label>
        <input
          id="target-url-input"
          type="url"
          value={targetUrl}
          onChange={(e) => onTargetUrlChange(e.target.value)}
          disabled={isAnalyzing}
          placeholder="https://example.com"
          className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-teal-600 focus:bg-white focus:outline-none disabled:opacity-60"
        />
      </div>

      {/* Screenshot Upload Area */}
      <input
        ref={inputRef}
        type="file"
        accept=".png,.jpg,.jpeg,.webp,image/png,image/jpeg,image/webp"
        onChange={(e) => {
          handleFiles(e.target.files);
          e.target.value = '';
        }}
        className="hidden"
        aria-label="Browse screenshot file"
      />

      {!selectedImage ? (
        <div
          onDragOver={(e) => {
            e.preventDefault();
            if (!isAnalyzing) setIsDragging(true);
          }}
          onDragLeave={() => setIsDragging(false)}
          onDrop={handleDrop}
          className={`rounded-xl border-2 border-dashed p-6 text-center transition-colors ${
            isDragging
              ? 'border-teal-600 bg-teal-50/70'
              : 'border-slate-200 bg-slate-50/60 hover:border-teal-400 hover:bg-teal-50/30'
          }`}
        >
          <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-full bg-teal-50 text-teal-700 border border-teal-100">
            <UploadCloud className="h-5 w-5" />
          </div>
          <p className="mt-2.5 text-sm font-medium text-slate-800">
            Drag and drop UI screenshot {needsScreenshot ? '(Required)' : '(Optional)'}
          </p>
          <p className="mt-1 text-xs text-slate-500">
            Supports PNG, JPG, JPEG, and WEBP
          </p>
          <button
            type="button"
            onClick={() => inputRef.current?.click()}
            disabled={isAnalyzing}
            className="mt-3.5 inline-flex items-center gap-2 rounded-xl border border-slate-300 bg-white px-4 py-2 text-xs font-medium text-slate-700 shadow-xs hover:bg-slate-50 transition"
          >
            Browse Image
          </button>
        </div>
      ) : (
        <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-3.5 flex items-center gap-4">
          <div className="h-16 w-20 shrink-0 overflow-hidden rounded-lg border border-slate-200 bg-white flex items-center justify-center">
            <img
              src={selectedImage.previewUrl}
              alt={selectedImage.filename}
              className="h-full w-full object-contain"
            />
          </div>
          <div className="min-w-0 flex-1">
            <div className="flex items-center gap-2">
              <FileImage className="h-4 w-4 text-teal-700 shrink-0" />
              <p className="text-sm font-medium text-slate-900 truncate">
                {selectedImage.filename}
              </p>
            </div>
            <p className="mt-1 text-xs text-slate-500">
              {formatFileSize(selectedImage.fileSize)} • {selectedImage.width} ×{' '}
              {selectedImage.height} px • {selectedImage.format}
            </p>
          </div>
        </div>
      )}

      {validationError && (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs text-red-800"
        >
          <AlertCircle className="h-4 w-4 shrink-0 text-red-600 mt-0.5" />
          <span>{validationError}</span>
        </div>
      )}

      <div>
        <button
          type="button"
          onClick={onAnalyze}
          disabled={!canSubmit}
          className="w-full inline-flex items-center justify-center gap-2.5 rounded-xl bg-teal-700 px-5 py-3 text-sm font-semibold text-white shadow-sm transition hover:bg-teal-800 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500"
        >
          {isAnalyzing ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" />
              <span>
                Running Evaluation...
                {uploadProgress > 0 && uploadProgress < 100
                  ? ` (${uploadProgress}%)`
                  : ''}
              </span>
            </>
          ) : (
            <>
              <Play className="h-4 w-4 fill-current" />
              <span>Start Evaluation</span>
            </>
          )}
        </button>
      </div>
    </section>
  );
};
