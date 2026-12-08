import React from 'react';
import { Bar, BarChart, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import type { ExecutiveSummaryData } from '../../types/analysis';

interface ExecutiveSummaryProps {
  summary: ExecutiveSummaryData | null;
  hasRunAnalysis: boolean;
}

export const ExecutiveSummary: React.FC<ExecutiveSummaryProps> = ({
  summary,
  hasRunAnalysis,
}) => {
  const formatCount = (value: number | null | undefined) => {
    if (typeof value === 'number') return String(value);
    return hasRunAnalysis ? 'Not available' : '—';
  };

  const chartData =
    summary &&
    typeof summary.critical_issues === 'number' &&
    typeof summary.high_issues === 'number' &&
    typeof summary.medium_issues === 'number' &&
    typeof summary.low_issues === 'number'
      ? [
          { name: 'Critical', count: summary.critical_issues, color: '#991b1b' },
          { name: 'High', count: summary.high_issues, color: '#dc2626' },
          { name: 'Medium', count: summary.medium_issues, color: '#d97706' },
          { name: 'Low', count: summary.low_issues, color: '#0f766e' },
        ]
      : null;

  const cards = [
    {
      label: 'Overall Usability Score',
      value:
        summary && typeof summary.overall_score === 'number'
          ? `${summary.overall_score} / 100${summary.classification ? ` (${summary.classification})` : ''}`
          : hasRunAnalysis
            ? 'Not available'
            : '—',
      accent: 'text-teal-800 bg-teal-50/70 border-teal-200',
    },
    {
      label: 'Total Issues Detected',
      value: formatCount(summary?.total_issues),
      accent: 'text-slate-900 bg-slate-50 border-slate-200',
    },
    {
      label: 'Critical Issues',
      value: formatCount(summary?.critical_issues),
      accent: 'text-rose-800 bg-rose-50/70 border-rose-200',
    },
    {
      label: 'High-Priority Issues',
      value: formatCount(summary?.high_issues),
      accent: 'text-red-800 bg-red-50/70 border-red-200',
    },
    {
      label: 'Medium-Priority Issues',
      value: formatCount(summary?.medium_issues),
      accent: 'text-amber-800 bg-amber-50/70 border-amber-200',
    },
    {
      label: 'Low-Priority Issues',
      value: formatCount(summary?.low_issues),
      accent: 'text-emerald-800 bg-emerald-50/70 border-emerald-200',
    },
  ];

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-semibold uppercase tracking-wider text-slate-500">
          1. Executive Summary
        </h3>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
        {cards.map((card) => (
          <div
            key={card.label}
            className={`rounded-xl border p-3.5 ${card.accent}`}
          >
            <p className="text-[11px] font-medium opacity-80">{card.label}</p>
            <p className="mt-1.5 text-lg font-bold tracking-tight">
              {card.value}
            </p>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="lg:col-span-2 rounded-xl border border-slate-200 bg-slate-50/60 p-4">
          <p className="text-xs font-semibold text-slate-700 uppercase tracking-wide">
            General Evaluation
          </p>
          <p className="mt-2 text-sm text-slate-700 leading-relaxed">
            {summary?.general_evaluation
              ? summary.general_evaluation
              : hasRunAnalysis
                ? 'Not available'
                : 'No executive evaluation available yet. Upload a screenshot and click GO to run an evaluation.'}
          </p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-slate-50/60 p-4">
          <p className="text-xs font-semibold text-slate-700 uppercase tracking-wide mb-2">
            Severity Distribution
          </p>
          {chartData ? (
            <div className="h-32 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData} margin={{ top: 4, right: 8, left: -24, bottom: 0 }}>
                  <XAxis dataKey="name" tick={{ fontSize: 11, fill: '#475569' }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: '#475569' }} />
                  <Tooltip />
                  <Bar dataKey="count" radius={[6, 6, 0, 0]}>
                    {chartData.map((entry) => (
                      <Cell key={entry.name} fill={entry.color} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="h-32 flex items-center justify-center text-xs text-slate-500">
              {hasRunAnalysis ? 'Not available' : 'Awaiting backend results'}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
