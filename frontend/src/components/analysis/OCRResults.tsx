import React, { useMemo, useState } from 'react';
import { ScanText, Search } from 'lucide-react';
import type { BackendOCRResult } from '../../types/analysis';

interface OCRResultsProps {
  ocrResult: BackendOCRResult | null | undefined;
  hasRunAnalysis: boolean;
}

export const OCRResults: React.FC<OCRResultsProps> = ({
  ocrResult,
  hasRunAnalysis,
}) => {
  const [query, setQuery] = useState('');

  const filteredElements = useMemo(() => {
    if (!ocrResult?.elements) return [];
    const trimmed = query.trim().toLowerCase();
    if (!trimmed) return ocrResult.elements;
    return ocrResult.elements.filter((el) =>
      el.text.toLowerCase().includes(trimmed),
    );
  }, [ocrResult, query]);

  return (
    <section className="rounded-2xl bg-white border border-slate-200 shadow-xs p-5 sm:p-6 flex flex-col">
      <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
        <div>
          <h2 className="text-base font-semibold text-slate-900">
            OCR Results
          </h2>
          <p className="text-xs text-slate-500 mt-0.5">
            {ocrResult
              ? `${ocrResult.elements.length} detected text elements (${ocrResult.language.toUpperCase()})`
              : 'Extracted interface text, confidence scores, and coordinates'}
          </p>
        </div>

        <div className="relative w-full sm:w-64">
          <Search className="h-4 w-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            disabled={!ocrResult || ocrResult.elements.length === 0}
            placeholder="Search detected text..."
            className="w-full rounded-xl border border-slate-200 bg-slate-50 pl-9 pr-3 py-1.5 text-xs text-slate-800 placeholder:text-slate-400 focus:border-teal-600 focus:bg-white focus:outline-none disabled:opacity-50"
          />
        </div>
      </div>

      {!ocrResult ? (
        <div className="flex-1 min-h-[260px] rounded-xl border border-slate-200 bg-slate-50/70 flex flex-col items-center justify-center p-6 text-center">
          <div className="flex h-11 w-11 items-center justify-center rounded-full bg-white border border-slate-200 text-slate-400">
            <ScanText className="h-5 w-5" />
          </div>
          <p className="mt-3 text-sm font-medium text-slate-700">
            {hasRunAnalysis ? 'Not available' : 'No OCR data yet'}
          </p>
          <p className="mt-1 text-xs text-slate-500 max-w-sm">
            {hasRunAnalysis
              ? 'The backend response did not include OCR extraction results.'
              : 'Run an analysis to view Tesseract OCR text detections, confidence scores, and bounding boxes.'}
          </p>
        </div>
      ) : (
        <div className="space-y-3 flex-1 flex flex-col">
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span className="rounded-full bg-teal-50 border border-teal-200 px-2.5 py-0.5 font-semibold text-teal-800">
              Elements: {ocrResult.elements.length}
            </span>
            <span className="rounded-full bg-slate-100 border border-slate-200 px-2.5 py-0.5 font-medium text-slate-700">
              Status: {ocrResult.status}
            </span>
            <span className="rounded-full bg-slate-100 border border-slate-200 px-2.5 py-0.5 font-medium text-slate-700">
              Strategy: {ocrResult.preprocessing_strategy}
            </span>
          </div>

          <div className="rounded-xl border border-slate-200 overflow-hidden">
            <div className="max-h-72 overflow-y-auto overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
                <thead className="bg-slate-50 sticky top-0 z-10">
                  <tr>
                    <th className="px-3.5 py-2.5 font-semibold text-slate-600">
                      Detected Text
                    </th>
                    <th className="px-3.5 py-2.5 font-semibold text-slate-600">
                      Confidence
                    </th>
                    <th className="px-3.5 py-2.5 font-semibold text-slate-600">
                      Bounding Box (x, y, w × h)
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 bg-white">
                  {filteredElements.length === 0 ? (
                    <tr>
                      <td
                        colSpan={3}
                        className="px-4 py-8 text-center text-slate-500"
                      >
                        {ocrResult.elements.length === 0
                          ? 'No text elements detected.'
                          : 'No matching text elements found.'}
                      </td>
                    </tr>
                  ) : (
                    filteredElements.map((el, idx) => (
                      <tr
                        key={`${el.text}-${el.bounding_box.x}-${el.bounding_box.y}-${idx}`}
                        className="hover:bg-slate-50/80"
                      >
                        <td className="px-3.5 py-2 font-medium text-slate-900 break-words max-w-[220px]">
                          {el.text}
                        </td>
                        <td className="px-3.5 py-2 whitespace-nowrap">
                          <span
                            className={`inline-flex items-center rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                              el.confidence >= 85
                                ? 'bg-emerald-50 text-emerald-700'
                                : el.confidence >= 60
                                  ? 'bg-amber-50 text-amber-800'
                                  : 'bg-slate-100 text-slate-700'
                            }`}
                          >
                            {el.confidence.toFixed(1)}%
                          </span>
                        </td>
                        <td className="px-3.5 py-2 font-mono text-[11px] text-slate-600 whitespace-nowrap">
                          ({el.bounding_box.x}, {el.bounding_box.y}) •{' '}
                          {el.bounding_box.width} × {el.bounding_box.height}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </section>
  );
};
