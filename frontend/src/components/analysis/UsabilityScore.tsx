import React from 'react';
import { Gauge } from 'lucide-react';
import { classifyUsabilityScore } from '../../services/analysisService';
import type { ScoreClassification, UsabilityScoreSummary } from '../../types/analysis';

interface UsabilityScoreProps {
  scoreSummary: UsabilityScoreSummary | null | undefined;
  hasRunAnalysis: boolean;
}

function getScorePalette(classification: ScoreClassification | null) {
  switch (classification) {
    case 'Excellent':
      return {
        stroke: '#0f766e',
        badge: 'bg-emerald-50 text-emerald-700 border-emerald-200',
        text: 'text-teal-700',
      };
    case 'Good':
      return {
        stroke: '#0d9488',
        badge: 'bg-teal-50 text-teal-800 border-teal-200',
        text: 'text-teal-700',
      };
    case 'Medium':
      return {
        stroke: '#d97706',
        badge: 'bg-amber-50 text-amber-800 border-amber-200',
        text: 'text-amber-700',
      };
    case 'Poor':
      return {
        stroke: '#dc2626',
        badge: 'bg-red-50 text-red-700 border-red-200',
        text: 'text-red-700',
      };
    default:
      return {
        stroke: '#cbd5e1',
        badge: 'bg-slate-100 text-slate-600 border-slate-200',
        text: 'text-slate-400',
      };
  }
}

export const UsabilityScore: React.FC<UsabilityScoreProps> = ({
  scoreSummary,
  hasRunAnalysis,
}) => {
  const rawScore = scoreSummary?.overall_score ?? null;
  const validScore =
    typeof rawScore === 'number' && !Number.isNaN(rawScore)
      ? Math.max(0, Math.min(100, Math.round(rawScore)))
      : null;

  const classification =
    validScore !== null
      ? (scoreSummary?.classification ?? classifyUsabilityScore(validScore))
      : null;

  const palette = getScorePalette(classification);
  const radius = 54;
  const circumference = 2 * Math.PI * radius;
  const progressOffset =
    validScore !== null
      ? circumference - (validScore / 100) * circumference
      : circumference;

  return (
    <section className="rounded-2xl bg-white border border-slate-200 shadow-xs p-5 sm:p-6 flex flex-col justify-between">
      <div className="flex items-center justify-between gap-2">
        <div>
          <h2 className="text-base font-semibold text-slate-900">
            AI Usability Score
          </h2>
          <p className="text-xs text-slate-500 mt-0.5">
            Overall interface score (0–100)
          </p>
        </div>
        <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-teal-50 text-teal-700">
          <Gauge className="h-4 w-4" />
        </div>
      </div>

      <div className="my-5 flex flex-col items-center justify-center">
        <div className="relative h-36 w-36 flex items-center justify-center">
          <svg className="h-36 w-36 -rotate-90" viewBox="0 0 128 128">
            <circle
              cx="64"
              cy="64"
              r={radius}
              fill="none"
              stroke="#e2e8f0"
              strokeWidth="10"
            />
            <circle
              cx="64"
              cy="64"
              r={radius}
              fill="none"
              stroke={palette.stroke}
              strokeWidth="10"
              strokeLinecap="round"
              strokeDasharray={circumference}
              strokeDashoffset={progressOffset}
              className="transition-all duration-500"
            />
          </svg>
          <div className="absolute inset-0 flex flex-col items-center justify-center">
            <span className={`text-3xl font-bold tracking-tight ${palette.text}`}>
              {validScore !== null ? validScore : '--'}
            </span>
            <span className="text-xs font-medium text-slate-400">/ 100</span>
          </div>
        </div>

        <div className="mt-3 text-center">
          {validScore !== null && classification ? (
            <span
              className={`inline-flex items-center rounded-full border px-3 py-1 text-xs font-semibold ${palette.badge}`}
            >
              {classification}
            </span>
          ) : hasRunAnalysis ? (
            <span className="inline-flex items-center rounded-full border border-slate-200 bg-slate-100 px-3 py-1 text-xs font-medium text-slate-600">
              Not available
            </span>
          ) : (
            <span className="inline-flex items-center rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs font-medium text-slate-500">
              Awaiting analysis
            </span>
          )}
        </div>
      </div>

      <p className="text-xs text-center text-slate-500 border-t border-slate-100 pt-3">
        {validScore !== null
          ? scoreSummary?.general_evaluation || 'Score reported by backend evaluator.'
          : hasRunAnalysis
            ? 'No overall score was returned by the backend for this run.'
            : 'Upload a screenshot and click GO to receive a backend usability score.'}
      </p>
    </section>
  );
};
