import React from 'react';
import {
  CheckCircle2,
  Clock,
  Loader2,
  XCircle,
} from 'lucide-react';
import type { AnalysisStageItem, StageStatus } from '../../types/analysis';

interface AnalysisChecksProps {
  stages: AnalysisStageItem[];
}

function getStatusStyles(status: StageStatus) {
  switch (status) {
    case 'Completed':
      return {
        badge: 'bg-emerald-50 text-emerald-700 border-emerald-200',
        dot: 'bg-emerald-500',
        Icon: CheckCircle2,
        iconColor: 'text-emerald-600',
      };
    case 'Running':
      return {
        badge: 'bg-amber-50 text-amber-800 border-amber-200',
        dot: 'bg-amber-500',
        Icon: Loader2,
        iconColor: 'text-amber-600 animate-spin',
      };
    case 'Failed':
      return {
        badge: 'bg-red-50 text-red-700 border-red-200',
        dot: 'bg-red-500',
        Icon: XCircle,
        iconColor: 'text-red-600',
      };
    default:
      return {
        badge: 'bg-slate-100 text-slate-600 border-slate-200',
        dot: 'bg-slate-400',
        Icon: Clock,
        iconColor: 'text-slate-400',
      };
  }
}

function formatDuration(ms?: number | null): string | null {
  if (typeof ms !== 'number' || Number.isNaN(ms) || ms < 0) return null;
  if (ms < 1000) return `${Math.round(ms)} ms`;
  return `${(ms / 1000).toFixed(2)} s`;
}

export const AnalysisChecks: React.FC<AnalysisChecksProps> = ({ stages }) => {
  const completedCount = stages.filter((s) => s.status === 'Completed').length;

  return (
    <section className="rounded-2xl bg-white border border-slate-200 shadow-xs p-5 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
        <div>
          <h2 className="text-base font-semibold text-slate-900">
            Analysis Checks
          </h2>
          <p className="text-xs text-slate-500 mt-0.5">
            Pipeline stages update only upon backend confirmation
          </p>
        </div>
        <span className="inline-flex items-center rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs font-medium text-slate-700">
          {completedCount} / {stages.length} Completed
        </span>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-3">
        {stages.map((stage, idx) => {
          const { badge, Icon, iconColor } = getStatusStyles(stage.status);
          const duration = formatDuration(stage.execution_time_ms);

          return (
            <div
              key={stage.id}
              className="rounded-xl border border-slate-200 bg-slate-50/50 p-3.5 flex flex-col justify-between gap-2.5"
            >
              <div className="flex items-start justify-between gap-2">
                <div className="flex items-start gap-2.5 min-w-0">
                  <Icon className={`h-4 w-4 shrink-0 mt-0.5 ${iconColor}`} />
                  <div className="min-w-0">
                    <p className="text-sm font-medium text-slate-900 truncate">
                      {idx + 1}. {stage.name}
                    </p>
                    <p className="text-xs text-slate-500 mt-0.5 line-clamp-2">
                      {stage.description}
                    </p>
                  </div>
                </div>
              </div>

              <div className="flex items-center justify-between gap-2 pt-1 border-t border-slate-100">
                <span
                  className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${badge}`}
                >
                  {stage.status}
                </span>
                <span className="text-[11px] font-medium text-slate-500">
                  {duration ?? '—'}
                </span>
              </div>

              {stage.error_message && (
                <p className="text-[11px] text-red-700 bg-red-50 border border-red-100 rounded-lg px-2 py-1">
                  {stage.error_message}
                </p>
              )}
            </div>
          );
        })}
      </div>
    </section>
  );
};
