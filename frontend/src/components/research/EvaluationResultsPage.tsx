import React, { useEffect, useState } from 'react';
import {
  AlertCircle,
  BarChart3,
  Download,
  ExternalLink,
  FlaskConical,
  Loader2,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  fetchResearchComparison,
  getResearchReportHtmlUrl,
  getResearchReportJsonUrl,
} from '../../services/analysisService';
import type { ResearchComparisonResult } from '../../types/analysis';

export const EvaluationResultsPage: React.FC = () => {
  const [data, setData] = useState<ResearchComparisonResult | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    fetchResearchComparison()
      .then((res) => {
        if (active) {
          setData(res);
          setError(null);
        }
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof Error ? err.message : 'Failed to load evaluation metrics.');
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  if (loading) {
    return (
      <section className="rounded-2xl bg-white border border-slate-200 p-10 flex items-center justify-center gap-3 text-sm text-slate-600">
        <Loader2 className="h-5 w-5 animate-spin text-teal-700" />
        Loading experimental AI vs Human Expert metrics...
      </section>
    );
  }

  if (error || !data) {
    return (
      <section
        role="alert"
        className="rounded-2xl border border-red-200 bg-red-50 p-6 flex items-start gap-3"
      >
        <AlertCircle className="h-5 w-5 text-red-600 shrink-0 mt-0.5" />
        <div>
          <h2 className="text-sm font-semibold text-red-900">
            Could not load Phase 14 Evaluation Metrics
          </h2>
          <p className="text-xs text-red-800 mt-1">{error ?? 'Unavailable'}</p>
        </div>
      </section>
    );
  }

  const cm = data.classification_metrics;
  const confMatrix = data.severity_confusion_matrix;

  const kpis = [
    { label: 'Evaluated Screenshots', value: String(data.evaluated_screenshots) },
    { label: 'Human Experts', value: String(data.num_human_experts) },
    {
      label: 'Precision',
      value: cm ? cm.precision.toFixed(3) : 'Pending',
    },
    {
      label: 'Recall',
      value: cm ? cm.recall.toFixed(3) : 'Pending',
    },
    {
      label: 'F1-Score',
      value: cm ? cm.f1_score.toFixed(3) : 'Pending',
    },
    {
      label: 'Score MAE',
      value: typeof data.mae === 'number' ? data.mae.toFixed(2) : 'Pending',
    },
    {
      label: 'Severity Agreement',
      value: confMatrix
        ? `${(confMatrix.exact_agreement_rate * 100).toFixed(1)}%`
        : 'Pending',
    },
  ];

  return (
    <div className="space-y-6">
      <section className="rounded-2xl bg-white border border-slate-200 shadow-xs p-5 sm:p-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-teal-50 text-teal-700 border border-teal-200">
              <FlaskConical className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-lg font-semibold text-slate-900">
                AI vs Human Expert Evaluation Results
              </h2>
              <p className="text-xs text-slate-500">
                Experimental comparison framework (Phase 14)
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <a
              href={getResearchReportJsonUrl()}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              <Download className="h-3.5 w-3.5" />
              Research JSON
            </a>
            <a
              href={getResearchReportHtmlUrl()}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1.5 rounded-xl bg-teal-700 px-3.5 py-2 text-xs font-medium text-white hover:bg-teal-800"
            >
              <ExternalLink className="h-3.5 w-3.5" />
              Research HTML
            </a>
          </div>
        </div>

        <div
          className={`mt-4 rounded-xl border px-4 py-3 text-xs ${
            data.experiment_status === 'completed'
              ? 'border-emerald-200 bg-emerald-50 text-emerald-900'
              : 'border-amber-200 bg-amber-50 text-amber-900'
          }`}
        >
          <strong>Status: {data.experiment_status.toUpperCase()}</strong> — {data.summary}
        </div>

        <div className="mt-5 grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-3">
          {kpis.map((item) => (
            <div
              key={item.label}
              className="rounded-xl border border-slate-200 bg-slate-50/70 p-3.5"
            >
              <p className="text-[11px] font-medium text-slate-500">{item.label}</p>
              <p className="mt-1 text-lg font-bold text-slate-900">{item.value}</p>
            </div>
          ))}
        </div>
      </section>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Confusion Matrix */}
        <section className="rounded-2xl bg-white border border-slate-200 shadow-xs p-5 sm:p-6">
          <h3 className="text-base font-semibold text-slate-900 mb-1">
            Severity Confusion Matrix
          </h3>
          <p className="text-xs text-slate-500 mb-4">
            Rows: Human Expert Ground Truth • Columns: AI Severity Prediction
          </p>

          {!confMatrix ? (
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-8 text-center text-xs text-slate-500">
              Pending independent human expert annotations.
            </div>
          ) : (
            <div className="overflow-x-auto rounded-xl border border-slate-200">
              <table className="min-w-full divide-y divide-slate-200 text-xs text-center">
                <thead className="bg-slate-50">
                  <tr>
                    <th className="px-3 py-2 text-left font-semibold text-slate-600">
                      Human \ AI
                    </th>
                    {confMatrix.labels.map((lbl) => (
                      <th key={lbl} className="px-3 py-2 font-semibold uppercase text-slate-600">
                        {lbl}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {confMatrix.labels.map((rowLbl) => (
                    <tr key={rowLbl}>
                      <td className="px-3 py-2 text-left font-semibold uppercase text-slate-700 bg-slate-50/60">
                        {rowLbl}
                      </td>
                      {confMatrix.labels.map((colLbl) => (
                        <td
                          key={colLbl}
                          className={`px-3 py-2 font-mono ${
                            rowLbl === colLbl
                              ? 'bg-teal-50 font-bold text-teal-900'
                              : 'text-slate-700'
                          }`}
                        >
                          {confMatrix.matrix[rowLbl]?.[colLbl] ?? 0}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>

        {/* AI vs Human Score Comparison */}
        <section className="rounded-2xl bg-white border border-slate-200 shadow-xs p-5 sm:p-6">
          <div className="flex items-center gap-2 mb-1">
            <BarChart3 className="h-4 w-4 text-teal-700" />
            <h3 className="text-base font-semibold text-slate-900">
              AI vs Human Score Comparison
            </h3>
          </div>
          <p className="text-xs text-slate-500 mb-4">
            Per-screenshot usability scores (0–100)
          </p>

          {data.score_differences.length === 0 ? (
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-8 text-center text-xs text-slate-500">
              No paired AI and human scores available yet.
            </div>
          ) : (
            <div className="h-56 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.score_differences}>
                  <XAxis dataKey="screenshot_id" tick={{ fontSize: 11 }} />
                  <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend />
                  <Bar dataKey="ai_score" name="AI Score" fill="#0f766e" radius={[4, 4, 0, 0]} />
                  <Bar
                    dataKey="human_average_score"
                    name="Human Avg Score"
                    fill="#64748b"
                    radius={[4, 4, 0, 0]}
                  />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </section>
      </div>
    </div>
  );
};
