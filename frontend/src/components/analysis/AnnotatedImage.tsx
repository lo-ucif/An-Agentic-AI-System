import React, { useState } from 'react';
import {
  Download,
  Image as ImageIcon,
  Maximize2,
  RotateCcw,
  X,
  ZoomIn,
  ZoomOut,
} from 'lucide-react';

interface AnnotatedImageProps {
  originalImageUrl: string | null;
  annotatedImageUrl: string | null | undefined;
  annotatedImageBase64: string | null | undefined;
  filename: string | null;
  hasRunAnalysis: boolean;
}

export const AnnotatedImage: React.FC<AnnotatedImageProps> = ({
  originalImageUrl,
  annotatedImageUrl,
  annotatedImageBase64,
  filename,
  hasRunAnalysis,
}) => {
  const [viewMode, setViewMode] = useState<'annotated' | 'original'>('annotated');
  const [zoom, setZoom] = useState(1);
  const [fullscreenOpen, setFullscreenOpen] = useState(false);

  const resolvedAnnotatedSrc = annotatedImageUrl
    ? annotatedImageUrl
    : annotatedImageBase64
      ? annotatedImageBase64.startsWith('data:')
        ? annotatedImageBase64
        : `data:image/png;base64,${annotatedImageBase64}`
      : null;

  const activeSrc =
    viewMode === 'annotated' ? resolvedAnnotatedSrc : originalImageUrl;

  const handleDownload = () => {
    if (!resolvedAnnotatedSrc) return;
    const link = document.createElement('a');
    link.href = resolvedAnnotatedSrc;
    const baseName = filename ? filename.replace(/\.[^/.]+$/, '') : 'screenshot';
    link.download = `${baseName}_annotated.png`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  };

  return (
    <>
      <section className="rounded-2xl bg-white border border-slate-200 shadow-xs p-5 sm:p-6 flex flex-col">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
          <div>
            <h2 className="text-base font-semibold text-slate-900">
              Annotated Screenshot
            </h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Detected text regions and bounding boxes overlay
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="inline-flex rounded-lg border border-slate-200 bg-slate-50 p-0.5 text-xs">
              <button
                type="button"
                onClick={() => setViewMode('annotated')}
                disabled={!resolvedAnnotatedSrc}
                className={`rounded-md px-2.5 py-1 font-medium transition ${
                  viewMode === 'annotated'
                    ? 'bg-white text-teal-800 shadow-xs'
                    : 'text-slate-600 hover:text-slate-900'
                } disabled:opacity-40`}
              >
                Annotated
              </button>
              <button
                type="button"
                onClick={() => setViewMode('original')}
                disabled={!originalImageUrl}
                className={`rounded-md px-2.5 py-1 font-medium transition ${
                  viewMode === 'original'
                    ? 'bg-white text-teal-800 shadow-xs'
                    : 'text-slate-600 hover:text-slate-900'
                } disabled:opacity-40`}
              >
                Original
              </button>
            </div>

            <div className="inline-flex items-center rounded-lg border border-slate-200 bg-white">
              <button
                type="button"
                onClick={() => setZoom((z) => Math.max(0.5, Number((z - 0.25).toFixed(2))))}
                disabled={!activeSrc}
                className="p-1.5 text-slate-600 hover:bg-slate-50 disabled:opacity-40"
                aria-label="Zoom out"
                title="Zoom out"
              >
                <ZoomOut className="h-3.5 w-3.5" />
              </button>
              <span className="px-2 text-xs font-medium text-slate-600 tabular-nums">
                {Math.round(zoom * 100)}%
              </span>
              <button
                type="button"
                onClick={() => setZoom((z) => Math.min(2.5, Number((z + 0.25).toFixed(2))))}
                disabled={!activeSrc}
                className="p-1.5 text-slate-600 hover:bg-slate-50 disabled:opacity-40"
                aria-label="Zoom in"
                title="Zoom in"
              >
                <ZoomIn className="h-3.5 w-3.5" />
              </button>
              <button
                type="button"
                onClick={() => setZoom(1)}
                disabled={!activeSrc}
                className="p-1.5 text-slate-600 hover:bg-slate-50 border-l border-slate-200 disabled:opacity-40"
                aria-label="Reset zoom"
                title="Reset zoom"
              >
                <RotateCcw className="h-3.5 w-3.5" />
              </button>
            </div>

            <button
              type="button"
              onClick={() => setFullscreenOpen(true)}
              disabled={!activeSrc}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-40"
              aria-label="Fullscreen annotated image"
            >
              <Maximize2 className="h-3.5 w-3.5" />
            </button>

            <button
              type="button"
              onClick={handleDownload}
              disabled={!resolvedAnnotatedSrc}
              className="inline-flex items-center gap-1.5 rounded-lg bg-teal-700 px-3 py-1.5 text-xs font-medium text-white hover:bg-teal-800 disabled:bg-slate-200 disabled:text-slate-500"
            >
              <Download className="h-3.5 w-3.5" />
              Download
            </button>
          </div>
        </div>

        <div className="flex-1 min-h-[260px] rounded-xl border border-slate-200 bg-slate-50 overflow-auto flex items-center justify-center p-4">
          {activeSrc ? (
            <img
              src={activeSrc}
              alt={
                viewMode === 'annotated'
                  ? 'Annotated screenshot with bounding boxes'
                  : 'Original uploaded screenshot'
              }
              style={{
                transform: `scale(${zoom})`,
                transformOrigin: 'center center',
              }}
              className="max-h-[340px] w-auto max-w-full object-contain rounded-lg transition-transform duration-150"
            />
          ) : (
            <div className="text-center p-6">
              <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-full bg-white border border-slate-200 text-slate-400">
                <ImageIcon className="h-5 w-5" />
              </div>
              <p className="mt-3 text-sm font-medium text-slate-700">
                {hasRunAnalysis ? 'Not available' : 'No annotated screenshot yet'}
              </p>
              <p className="mt-1 text-xs text-slate-500 max-w-sm">
                {hasRunAnalysis
                  ? 'The backend response did not include an annotated screenshot.'
                  : 'Once the backend returns annotated.png, toggle between Original and Annotated views here.'}
              </p>
            </div>
          )}
        </div>
      </section>

      {fullscreenOpen && activeSrc && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 p-4 backdrop-blur-xs"
          role="dialog"
          aria-modal="true"
          aria-label="Fullscreen annotated image"
        >
          <div className="relative max-w-6xl w-full max-h-[92vh] rounded-2xl bg-white p-4 shadow-2xl flex flex-col">
            <div className="flex items-center justify-between pb-3 border-b border-slate-200">
              <p className="text-sm font-semibold text-slate-900">
                {viewMode === 'annotated' ? 'Annotated Screenshot' : 'Original Screenshot'}
              </p>
              <button
                type="button"
                onClick={() => setFullscreenOpen(false)}
                className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-900"
                aria-label="Close fullscreen view"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="flex-1 overflow-auto flex items-center justify-center bg-slate-50 rounded-xl mt-3 p-4">
              <img
                src={activeSrc}
                alt="Fullscreen view"
                className="max-h-[78vh] w-auto max-w-full object-contain"
              />
            </div>
          </div>
        </div>
      )}
    </>
  );
};
