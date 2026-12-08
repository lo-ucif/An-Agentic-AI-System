import React from 'react';
import { FileCheck2 } from 'lucide-react';

interface FinalConclusionProps {
  conclusion: string | null | undefined;
  hasRunAnalysis: boolean;
}

export const FinalConclusion: React.FC<FinalConclusionProps> = ({
  conclusion,
  hasRunAnalysis,
}) => {
  return (
    <div className="space-y-3">
      <h3 className="text-sm font-semibold uppercase tracking-wider text-slate-500">
        5. Final Conclusion
      </h3>

      <div className="rounded-xl border border-teal-200/80 bg-teal-50/40 p-4 sm:p-5 flex items-start gap-3">
        <FileCheck2 className="h-5 w-5 text-teal-700 shrink-0 mt-0.5" />
        <p className="text-sm text-slate-800 leading-relaxed">
          {conclusion
            ? conclusion
            : hasRunAnalysis
              ? 'Not available'
              : 'A concise final usability conclusion will appear here after the evaluation completes.'}
        </p>
      </div>
    </div>
  );
};
