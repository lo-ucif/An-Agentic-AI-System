import React from 'react';
import { Bot } from 'lucide-react';
import type { AgentExecutionResult } from '../../types/analysis';

interface AgentResultsProps {
  agentResults: AgentExecutionResult[] | null | undefined;
  hasRunAnalysis: boolean;
}

export const AgentResults: React.FC<AgentResultsProps> = ({
  agentResults,
  hasRunAnalysis,
}) => {
  return (
    <div className="space-y-4">
      <h3 className="text-sm font-semibold uppercase tracking-wider text-slate-500">
        4. Agent Results
      </h3>

      {!agentResults ? (
        <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-6 text-center text-sm text-slate-500">
          {hasRunAnalysis
            ? 'Not available'
            : 'Per-agent evaluation outputs will appear here once the multi-agent backend runs.'}
        </div>
      ) : agentResults.length === 0 ? (
        <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-5 text-sm text-slate-600">
          No individual agent outputs returned.
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
          {agentResults.map((agent) => (
            <div
              key={agent.agent_name}
              className="rounded-xl border border-slate-200 bg-slate-50/50 p-4 space-y-2"
            >
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Bot className="h-4 w-4 text-teal-700" />
                  <h4 className="text-sm font-semibold text-slate-900">
                    {agent.agent_name}
                  </h4>
                </div>
                <span className="rounded-full border border-slate-200 bg-white px-2.5 py-0.5 text-[11px] font-medium text-slate-700">
                  {agent.status}
                </span>
              </div>
              <p className="text-xs text-slate-600 leading-relaxed">
                {agent.summary || 'Not available'}
              </p>
              <div className="flex items-center justify-between text-[11px] text-slate-500 pt-1 border-t border-slate-200/70">
                <span>Findings: {agent.findings?.length ?? 0}</span>
                <span>
                  {typeof agent.execution_time_ms === 'number'
                    ? `${Math.round(agent.execution_time_ms)} ms`
                    : '—'}
                </span>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
