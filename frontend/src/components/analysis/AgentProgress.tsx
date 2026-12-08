import React from 'react';
import { Bot, CheckCircle2, Clock, Loader2, XCircle } from 'lucide-react';
import { SEVEN_AGENTS_ORDER } from '../../services/analysisService';

interface AgentProgressProps {
  agentStatuses: Record<string, string>;
  evaluationId: string | null;
}

function getBadgeStyle(rawStatus: string) {
  const s = rawStatus.toLowerCase();
  if (s === 'completed') {
    return {
      pill: 'bg-emerald-50 text-emerald-700 border-emerald-200',
      Icon: CheckCircle2,
      iconClass: 'text-emerald-600',
      label: 'Completed',
    };
  }
  if (s === 'running') {
    return {
      pill: 'bg-amber-50 text-amber-800 border-amber-200',
      Icon: Loader2,
      iconClass: 'text-amber-600 animate-spin',
      label: 'Running',
    };
  }
  if (s === 'failed' || s === 'malformed') {
    return {
      pill: 'bg-red-50 text-red-700 border-red-200',
      Icon: XCircle,
      iconClass: 'text-red-600',
      label: rawStatus,
    };
  }
  return {
    pill: 'bg-slate-100 text-slate-600 border-slate-200',
    Icon: Clock,
    iconClass: 'text-slate-400',
    label: rawStatus || 'Pending',
  };
}

export const AgentProgress: React.FC<AgentProgressProps> = ({
  agentStatuses,
  evaluationId,
}) => {
  const items = [
    ...SEVEN_AGENTS_ORDER,
    ...(agentStatuses.playwright_interaction
      ? [{ key: 'playwright_interaction', label: 'Playwright Interaction' }]
      : []),
  ];

  const completed = items.filter(
    (i) => (agentStatuses[i.key] || '').toLowerCase() === 'completed',
  ).length;

  return (
    <section className="rounded-2xl bg-white border border-slate-200 shadow-xs p-5 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
        <div className="flex items-center gap-2">
          <Bot className="h-4 w-4 text-teal-700" />
          <div>
            <h2 className="text-base font-semibold text-slate-900">
              Multi-Agent Analysis Progress
            </h2>
            <p className="text-xs text-slate-500">
              {evaluationId
                ? `Run ID: ${evaluationId}`
                : 'Live agent states reported by FastAPI backend'}
            </p>
          </div>
        </div>
        <span className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs font-medium text-slate-700">
          {completed} / {items.length} Agents Completed
        </span>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        {items.map((item) => {
          const status = agentStatuses[item.key] || 'Pending';
          const { pill, Icon, iconClass, label } = getBadgeStyle(status);

          return (
            <div
              key={item.key}
              className="rounded-xl border border-slate-200 bg-slate-50/60 p-3 flex items-center justify-between gap-2"
            >
              <div className="flex items-center gap-2 min-w-0">
                <Icon className={`h-4 w-4 shrink-0 ${iconClass}`} />
                <span className="text-xs font-medium text-slate-900 truncate">
                  {item.label}
                </span>
              </div>
              <span
                className={`rounded-full border px-2 py-0.5 text-[11px] font-semibold shrink-0 ${pill}`}
              >
                {label}
              </span>
            </div>
          );
        })}
      </div>
    </section>
  );
};
