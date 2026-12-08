import React, { useRef, useState } from 'react';
import {
  AlertCircle,
  FileImage,
  Loader2,
  Play,
  RefreshCw,
  Trash2,
  UploadCloud,
} from 'lucide-react';
import type { LocalImageFileInfo } from '../../types/analysis';

interface ImageUploaderProps {
  selectedImage: LocalImageFileInfo | null;
  validationError: string | null;
  isAnalyzing: boolean;
  uploadProgress: number;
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

export const ImageUploader: React.FC<ImageUploaderProps> = ({
  selectedImage,
  validationError,
  isAnalyzing,
  uploadProgress,
  onSelectFile,
  onRemoveImage,
  onAnalyze,
}) => {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [isDragging, setIsDragging] = useState(false);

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
    <section className="rounded-2xl bg-white border border-slate-200 shadow-xs p-5 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
        <div>
          <h2 className="text-base font-semibold text-slate-900">
            Upload Screenshot
          </h2>
          <p className="text-xs text-slate-500 mt-0.5">
            Upload a GUI screenshot (PNG, JPG, JPEG, WEBP) to start evaluation.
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
          className={`rounded-xl border-2 border-dashed p-6 sm:p-8 text-center transition-colors ${
            isDragging
              ? 'border-teal-600 bg-teal-50/70'
              : 'border-slate-200 bg-slate-50/60 hover:border-teal-400 hover:bg-teal-50/30'
          }`}
        >
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-teal-50 text-teal-700 border border-teal-100">
            <UploadCloud className="h-6 w-6" />
          </div>
          <p className="mt-3 text-sm font-medium text-slate-800">
            Drag and drop your interface screenshot here
          </p>
          <p className="mt-1 text-xs text-slate-500">
            Supports PNG, JPG, JPEG, and WEBP
          </p>
          <button
            type="button"
            onClick={() => inputRef.current?.click()}
            disabled={isAnalyzing}
            className="mt-4 inline-flex items-center gap-2 rounded-xl border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 shadow-xs hover:bg-slate-50 transition"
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
          className="mt-4 flex items-start gap-2.5 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs text-red-800"
        >
          <AlertCircle className="h-4 w-4 shrink-0 text-red-600 mt-0.5" />
          <span>{validationError}</span>
        </div>
      )}

      <div className="mt-5">
        <button
          type="button"
          onClick={onAnalyze}
          disabled={!selectedImage || isAnalyzing}
          className="w-full inline-flex items-center justify-center gap-2.5 rounded-xl bg-teal-700 px-5 py-3 text-sm font-semibold text-white shadow-sm transition hover:bg-teal-800 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500"
        >
          {isAnalyzing ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" />
              <span>
                Analyzing Screenshot...
                {uploadProgress > 0 && uploadProgress < 100
                  ? ` (${uploadProgress}%)`
                  : ''}
              </span>
            </>
          ) : (
            <>
              <Play className="h-4 w-4 fill-current" />
              <span>GO — Analyze Screenshot</span>
            </>
          )}
        </button>
      </div>
    </section>
  );
};
