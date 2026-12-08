import React from 'react';
import { AlertTriangle } from 'lucide-react';
import type { SeverityLevel, UsabilityFinding } from '../../types/analysis';

interface IssuesListProps {
  issues: UsabilityFinding[] | null | undefined;
  hasRunAnalysis: boolean;
}

function getSeverityBadge(severity: SeverityLevel): string {
  switch (severity) {
    case 'Critical':
      return 'bg-rose-50 text-rose-800 border-rose-200';
    case 'High':
      return 'bg-red-50 text-red-700 border-red-200';
    case 'Medium':
      return 'bg-amber-50 text-amber-800 border-amber-200';
    case 'Low':
      return 'bg-teal-50 text-teal-800 border-teal-200';
  }
}

export const IssuesList: React.FC<IssuesListProps> = ({
  issues,
  hasRunAnalysis,
}) => {
  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between gap-2">
        <h3 className="text-sm font-semibold uppercase tracking-wider text-slate-500">
          2. Detected Usability Problems
        </h3>
        {issues && (
          <span className="text-xs font-medium text-slate-500">
            {issues.length} {issues.length === 1 ? 'problem' : 'problems'}
          </span>
        )}
      </div>

      {!issues ? (
        <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-6 text-center text-sm text-slate-500">
          {hasRunAnalysis
            ? 'Not available'
            : 'Detected usability problems will appear here after backend analysis.'}
        </div>
      ) : issues.length === 0 ? (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50/50 p-5 text-sm text-emerald-800">
          No usability problems were reported by the backend for this screenshot.
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {issues.map((issue) => (
            <article
              key={issue.issue_id}
              className="rounded-xl border border-slate-200 bg-white p-4 sm:p-5 shadow-2xs space-y-3"
            >
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div className="min-w-0">
                  <span className="text-[11px] font-mono font-semibold text-teal-700">
                    {issue.issue_id}
                  </span>
                  <h4 className="text-sm font-semibold text-slate-900 mt-0.5">
                    {issue.title || 'Not available'}
                  </h4>
                </div>
                <span
                  className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-semibold shrink-0 ${getSeverityBadge(
                    issue.severity,
                  )}`}
                >
                  <AlertTriangle className="h-3 w-3" />
                  {issue.severity}
                </span>
              </div>

              <p className="text-xs text-slate-700 leading-relaxed">
                {issue.description || 'Not available'}
              </p>

              <dl className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 rounded-lg bg-slate-50 border border-slate-100 p-3 text-xs">
                <div>
                  <dt className="font-semibold text-slate-500">Category</dt>
                  <dd className="text-slate-800 mt-0.5">
                    {issue.category || 'Not available'}
                  </dd>
                </div>
                <div>
                  <dt className="font-semibold text-slate-500">Confidence</dt>
                  <dd className="text-slate-800 mt-0.5">
                    {issue.confidence || 'Not available'} ({issue.verification_status})
                  </dd>
                </div>
                <div className="sm:col-span-2">
                  <dt className="font-semibold text-slate-500">Affected UI Element</dt>
                  <dd className="text-slate-800 mt-0.5">
                    {issue.affected_element || 'Not available'}
                  </dd>
                </div>
                <div className="sm:col-span-2">
                  <dt className="font-semibold text-slate-500">Evidence</dt>
                  <dd className="text-slate-700 mt-0.5">
                    {issue.evidence || 'Not available'}
                  </dd>
                </div>
              </dl>

              <div className="rounded-lg border border-teal-100 bg-teal-50/50 p-3 text-xs">
                <p className="font-semibold text-teal-900">Recommended Solution</p>
                <p className="text-teal-900/90 mt-1 leading-relaxed">
                  {issue.recommendation || 'Not available'}
                </p>
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  );
};
