import React, { useRef, useState } from 'react';
import { Image as ImageIcon, Maximize2, RefreshCw, X } from 'lucide-react';
import type { LocalImageFileInfo } from '../../types/analysis';

interface ImagePreviewProps {
  selectedImage: LocalImageFileInfo | null;
  onReplaceFile: (file: File) => void;
  isAnalyzing: boolean;
}

export const ImagePreview: React.FC<ImagePreviewProps> = ({
  selectedImage,
  onReplaceFile,
  isAnalyzing,
}) => {
  const [fullscreenOpen, setFullscreenOpen] = useState(false);
  const replaceInputRef = useRef<HTMLInputElement | null>(null);

  return (
    <>
      <section className="rounded-2xl bg-white border border-slate-200 shadow-xs p-5 sm:p-6 flex flex-col">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
          <div className="min-w-0 max-w-full">
            <h2 className="text-base font-semibold text-slate-900">
              Screenshot Preview
            </h2>
            {selectedImage ? (
              <p className="text-xs text-slate-500 mt-0.5 truncate">
                {selectedImage.filename} — {selectedImage.width} ×{' '}
                {selectedImage.height} px
              </p>
            ) : (
              <p className="text-xs text-slate-500 mt-0.5">
                Original uploaded interface capture
              </p>
            )}
          </div>

          {selectedImage && (
            <div className="flex items-center gap-2">
              <input
                ref={replaceInputRef}
                type="file"
                accept=".png,.jpg,.jpeg,.webp,image/png,image/jpeg,image/webp"
                onChange={(e) => {
                  const file = e.target.files?.[0];
                  if (file) onReplaceFile(file);
                  e.target.value = '';
                }}
                className="hidden"
                aria-label="Replace screenshot"
              />
              <button
                type="button"
                onClick={() => replaceInputRef.current?.click()}
                disabled={isAnalyzing}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
              >
                <RefreshCw className="h-3.5 w-3.5" />
                Replace
              </button>
              <button
                type="button"
                onClick={() => setFullscreenOpen(true)}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                aria-label="Open screenshot fullscreen"
              >
                <Maximize2 className="h-3.5 w-3.5" />
                Fullscreen
              </button>
            </div>
          )}
        </div>

        <div className="flex-1 min-h-[280px] sm:min-h-[340px] rounded-xl border border-slate-200 bg-slate-50 flex items-center justify-center overflow-hidden p-3">
          {selectedImage ? (
            <img
              src={selectedImage.previewUrl}
              alt={`Preview of ${selectedImage.filename}`}
              className="max-h-[440px] w-auto max-w-full object-contain rounded-lg shadow-xs"
            />
          ) : (
            <div className="text-center px-4 py-10">
              <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-white border border-slate-200 text-slate-400">
                <ImageIcon className="h-6 w-6" />
              </div>
              <p className="mt-3 text-sm font-medium text-slate-700">
                No screenshot selected
              </p>
              <p className="mt-1 text-xs text-slate-500">
                Upload a GUI screenshot in the upload panel to preview it here.
              </p>
            </div>
          )}
        </div>
      </section>

      {fullscreenOpen && selectedImage && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 p-4 backdrop-blur-xs"
          role="dialog"
          aria-modal="true"
          aria-label="Fullscreen screenshot preview"
        >
          <div className="relative max-w-6xl w-full max-h-[92vh] rounded-2xl bg-white p-4 shadow-2xl flex flex-col">
            <div className="flex items-center justify-between pb-3 border-b border-slate-200">
              <div className="min-w-0">
                <p className="text-sm font-semibold text-slate-900 truncate">
                  {selectedImage.filename}
                </p>
                <p className="text-xs text-slate-500">
                  {selectedImage.width} × {selectedImage.height} px
                </p>
              </div>
              <button
                type="button"
                onClick={() => setFullscreenOpen(false)}
                className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-900"
                aria-label="Close fullscreen preview"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="flex-1 overflow-auto flex items-center justify-center bg-slate-50 rounded-xl mt-3 p-4">
              <img
                src={selectedImage.previewUrl}
                alt={`Fullscreen ${selectedImage.filename}`}
                className="max-h-[78vh] w-auto max-w-full object-contain"
              />
            </div>
          </div>
        </div>
      )}
    </>
  );
};
