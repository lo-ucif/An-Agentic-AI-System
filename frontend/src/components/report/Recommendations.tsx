import React from 'react';
import { Lightbulb } from 'lucide-react';
import type { RecommendationItem, SeverityLevel } from '../../types/analysis';

interface RecommendationsProps {
  recommendations: RecommendationItem[] | null | undefined;
  hasRunAnalysis: boolean;
}

const PRIORITY_ORDER: SeverityLevel[] = ['Critical', 'High', 'Medium', 'Low'];

function priorityStyles(priority: SeverityLevel): string {
  switch (priority) {
    case 'Critical':
      return 'border-rose-200 bg-rose-50/60 text-rose-900';
    case 'High':
      return 'border-red-200 bg-red-50/50 text-red-900';
    case 'Medium':
      return 'border-amber-200 bg-amber-50/50 text-amber-900';
    case 'Low':
      return 'border-teal-200 bg-teal-50/50 text-teal-900';
  }
}

export const Recommendations: React.FC<RecommendationsProps> = ({
  recommendations,
  hasRunAnalysis,
}) => {
  return (
    <div className="space-y-4">
      <h3 className="text-sm font-semibold uppercase tracking-wider text-slate-500">
        3. Recommendations
      </h3>

      {!recommendations ? (
        <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-6 text-center text-sm text-slate-500">
          {hasRunAnalysis
            ? 'Not available'
            : 'Prioritized recommendations will appear here once returned by the Recommendation Agent.'}
        </div>
      ) : recommendations.length === 0 ? (
        <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-5 text-sm text-slate-600">
          No recommendations returned by the backend.
        </div>
      ) : (
        <div className="space-y-4">
          {PRIORITY_ORDER.map((priority) => {
            const group = recommendations.filter((r) => r.priority === priority);
            if (group.length === 0) return null;

            return (
              <div key={priority} className="space-y-2.5">
                <div className="flex items-center gap-2">
                  <span
                    className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold ${priorityStyles(
                      priority,
                    )}`}
                  >
                    {priority} Priority ({group.length})
                  </span>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  {group.map((rec) => (
                    <div
                      key={rec.id}
                      className="rounded-xl border border-slate-200 bg-white p-4 space-y-2"
                    >
                      <div className="flex items-start gap-2">
                        <Lightbulb className="h-4 w-4 text-teal-700 shrink-0 mt-0.5" />
                        <div>
                          <p className="text-sm font-semibold text-slate-900">
                            {rec.title}
                          </p>
                          <p className="text-xs text-slate-600 mt-1 leading-relaxed">
                            {rec.description}
                          </p>
                        </div>
                      </div>
                      {rec.related_issue_ids.length > 0 && (
                        <p className="text-[11px] text-slate-500">
                          Addresses: {rec.related_issue_ids.join(', ')}
                        </p>
                      )}
                      {rec.expected_impact && (
                        <p className="text-[11px] text-teal-800 bg-teal-50 rounded-lg px-2.5 py-1.5">
                          Expected impact: {rec.expected_impact}
                        </p>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};
