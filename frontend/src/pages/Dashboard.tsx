import React, { useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  Check,
  Copy,
  Download,
  ExternalLink,
  Eye,
  FileJson,
  FileSpreadsheet,
  Server,
  X,
} from 'lucide-react';
import { DashboardLayout } from '../components/layout/DashboardLayout';
import { ImageUploader } from '../components/upload/ImageUploader';
import { ImagePreview } from '../components/upload/ImagePreview';
import { UsabilityScore } from '../components/analysis/UsabilityScore';
import { MetadataCard } from '../components/analysis/MetadataCard';
import { AgentProgress } from '../components/analysis/AgentProgress';
import { AnalysisChecks } from '../components/analysis/AnalysisChecks';
import { OCRResults } from '../components/analysis/OCRResults';
import { AnnotatedImage } from '../components/analysis/AnnotatedImage';
import { ExecutiveSummary } from '../components/report/ExecutiveSummary';
import { IssuesList } from '../components/report/IssuesList';
import { Recommendations } from '../components/report/Recommendations';
import { AgentResults } from '../components/report/AgentResults';
import { FinalConclusion } from '../components/report/FinalConclusion';
import { EvaluationResultsPage } from '../components/research/EvaluationResultsPage';
import { useAnalysis } from '../hooks/useAnalysis';
import {
  checkBackendHealth,
  deriveExecutiveSummary,
  fetchEvaluationJsonReport,
  getAnalyzeEndpointPath,
  getApiBaseUrl,
  getEvaluationHtmlReportUrl,
} from '../services/analysisService';
import type { NavSection } from '../types/analysis';

export const Dashboard: React.FC = () => {
  const [activeSection, setActiveSection] = useState<NavSection>('dashboard');
  const [copiedReport, setCopiedReport] = useState(false);
  const [fullReportOpen, setFullReportOpen] = useState(false);
  const [healthStatus, setHealthStatus] = useState<{
    reachable: boolean;
    apiUrl: string;
    endpointConfigured: boolean;
    message: string;
  } | null>(null);

  const {
    selectedImage,
    evaluationMode,
    setEvaluationMode,
    targetUrl,
    setTargetUrl,
    validationError,
    apiError,
    isAnalyzing,
    uploadProgress,
    activeEvaluationId,
    agentStatuses,
    stages,
    analysisResult,
    history,
    dashboardStats,
    selectImage,
    clearAnalysis,
    runAnalysis,
  } = useAnalysis();

  useEffect(() => {
    let active = true;
    checkBackendHealth().then((status) => {
      if (active) setHealthStatus(status);
    });
    return () => {
      active = false;
    };
  }, []);

  const hasRunAnalysis = analysisResult !== null;
  const executiveSummary = useMemo(
    () => (analysisResult ? deriveExecutiveSummary(analysisResult) : null),
    [analysisResult],
  );

  const handleDownloadJson = async () => {
    if (!analysisResult) return;
    let payload: unknown = analysisResult.raw_response ?? analysisResult;
    if (activeEvaluationId) {
      try {
        payload = await fetchEvaluationJsonReport(activeEvaluationId);
      } catch {
        // Fallback to locally received raw JSON if direct endpoint download fails.
      }
    }
    const blob = new Blob([JSON.stringify(payload, null, 2)], {
      type: 'application/json;charset=utf-8',
    });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    const base = selectedImage?.filename
      ? selectedImage.filename.replace(/\.[^/.]+$/, '')
      : activeEvaluationId || 'usability_analysis';
    link.href = url;
    link.download = `${base}_report.json`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
  };

  const handleOpenHtmlReport = () => {
    if (!activeEvaluationId) return;
    window.open(getEvaluationHtmlReportUrl(activeEvaluationId), '_blank', 'noopener,noreferrer');
  };

  const handleCopyReport = async () => {
    if (!analysisResult) return;
    const summaryText = [
      'FINAL USABILITY EVALUATION REPORT',
      `Evaluation ID: ${activeEvaluationId ?? 'N/A'}`,
      `File: ${selectedImage?.filename ?? analysisResult.image_metadata?.filename ?? 'Not available'}`,
      `Overall Score: ${
        executiveSummary?.overall_score !== null && executiveSummary?.overall_score !== undefined
          ? `${executiveSummary.overall_score}/100 (${executiveSummary.classification ?? 'N/A'})`
          : 'Not available'
      }`,
      `Total Issues: ${executiveSummary?.total_issues ?? 'Not available'}`,
      `Conclusion: ${analysisResult.final_conclusion ?? 'Not available'}`,
    ].join('\n');

    try {
      await navigator.clipboard.writeText(summaryText);
      setCopiedReport(true);
      setTimeout(() => setCopiedReport(false), 2000);
    } catch {
      setCopiedReport(false);
    }
  };

  return (
    <DashboardLayout
      activeSection={activeSection}
      onSelectSection={setActiveSection}
      onNewAnalysis={() => {
        clearAnalysis();
        setActiveSection('dashboard');
      }}
      isAnalyzing={isAnalyzing}
      historyCount={dashboardStats?.total_evaluations ?? history.length}
    >
      {activeSection === 'dashboard' && (
        <>
          {/* Dashboard Summary KPI Cards */}
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div className="rounded-2xl bg-white border border-slate-200 shadow-xs p-4">
              <p className="text-xs font-medium text-slate-500">Total Evaluations</p>
              <p className="mt-1 text-2xl font-bold text-slate-900">
                {dashboardStats ? dashboardStats.total_evaluations : history.length}
              </p>
            </div>
            <div className="rounded-2xl bg-white border border-slate-200 shadow-xs p-4">
              <p className="text-xs font-medium text-slate-500">Average Usability Score</p>
              <p className="mt-1 text-2xl font-bold text-teal-700">
                {dashboardStats?.average_usability_score !== null &&
                dashboardStats?.average_usability_score !== undefined
                  ? `${dashboardStats.average_usability_score} / 100`
                  : '—'}
              </p>
            </div>
            <div className="rounded-2xl bg-white border border-slate-200 shadow-xs p-4">
              <p className="text-xs font-medium text-slate-500">Critical Issues Detected</p>
              <p className="mt-1 text-2xl font-bold text-rose-700">
                {dashboardStats ? dashboardStats.critical_issues : 0}
              </p>
            </div>
          </div>

          {apiError && (
            <div
              role="alert"
              className="rounded-2xl border border-red-200 bg-red-50 px-5 py-4 flex items-start gap-3 shadow-xs"
            >
              <AlertTriangle className="h-5 w-5 text-red-600 shrink-0 mt-0.5" />
              <div className="min-w-0">
                <p className="text-sm font-semibold text-red-900">
                  Backend Analysis Request Failed
                </p>
                <p className="text-xs text-red-800 mt-1">{apiError.message}</p>
                {apiError.details && (
                  <p className="text-xs text-red-700/90 mt-1 font-mono">
                    {apiError.details}
                  </p>
                )}
              </div>
            </div>
          )}

          {/* Top Grid: Upload/Config & Preview + Score & Metadata */}
          <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
            <div className="xl:col-span-8 space-y-6">
              <ImageUploader
                selectedImage={selectedImage}
                evaluationMode={evaluationMode}
                targetUrl={targetUrl}
                validationError={validationError}
                isAnalyzing={isAnalyzing}
                uploadProgress={uploadProgress}
                onModeChange={setEvaluationMode}
                onTargetUrlChange={setTargetUrl}
                onSelectFile={selectImage}
                onRemoveImage={clearAnalysis}
                onAnalyze={runAnalysis}
              />

              <ImagePreview
                selectedImage={selectedImage}
                onReplaceFile={selectImage}
                isAnalyzing={isAnalyzing}
              />
            </div>

            <div className="xl:col-span-4 space-y-6">
              <UsabilityScore
                scoreSummary={analysisResult?.usability_score}
                hasRunAnalysis={hasRunAnalysis}
              />

              <MetadataCard
                localImage={selectedImage}
                backendMetadata={analysisResult?.image_metadata}
              />
            </div>
          </div>

          {/* 7-Agent Real Execution Progress */}
          <AgentProgress
            agentStatuses={agentStatuses}
            evaluationId={activeEvaluationId}
          />

          {/* Pipeline Stages */}
          <AnalysisChecks stages={stages} />

          {/* OCR Table & Annotated Screenshot */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <OCRResults
              ocrResult={analysisResult?.ocr}
              hasRunAnalysis={hasRunAnalysis}
            />

            <AnnotatedImage
              originalImageUrl={selectedImage?.previewUrl ?? null}
              annotatedImageUrl={analysisResult?.annotated_image_url}
              annotatedImageBase64={analysisResult?.annotated_image_base64}
              filename={selectedImage?.filename ?? null}
              hasRunAnalysis={hasRunAnalysis}
            />
          </div>

          {/* Final Usability Evaluation Report */}
          <section className="rounded-2xl bg-white border border-slate-200 shadow-xs p-5 sm:p-7 space-y-8">
            <div className="flex flex-wrap items-center justify-between gap-4 pb-5 border-b border-slate-200">
              <div>
                <h2 className="text-xl font-bold text-slate-900 tracking-tight">
                  Final Usability Evaluation Report
                </h2>
                <p className="text-xs sm:text-sm text-slate-500 mt-1">
                  Comprehensive findings, recommendations, agent outputs, and final verdict
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-2 no-print">
                <button
                  type="button"
                  onClick={handleDownloadJson}
                  disabled={!analysisResult}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-40"
                >
                  <FileJson className="h-3.5 w-3.5" />
                  Download JSON Report
                </button>
                <button
                  type="button"
                  onClick={handleOpenHtmlReport}
                  disabled={!activeEvaluationId}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-40"
                >
                  <ExternalLink className="h-3.5 w-3.5" />
                  Download HTML Report
                </button>
                <button
                  type="button"
                  onClick={handleCopyReport}
                  disabled={!analysisResult}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-40"
                >
                  {copiedReport ? (
                    <>
                      <Check className="h-3.5 w-3.5 text-emerald-600" />
                      Copied
                    </>
                  ) : (
                    <>
                      <Copy className="h-3.5 w-3.5" />
                      Copy Report
                    </>
                  )}
                </button>
                <button
                  type="button"
                  onClick={() => setFullReportOpen(true)}
                  disabled={!analysisResult}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-teal-700 px-3.5 py-2 text-xs font-medium text-white hover:bg-teal-800 disabled:bg-slate-200 disabled:text-slate-500"
                >
                  <Eye className="h-3.5 w-3.5" />
                  View Full Report
                </button>
              </div>
            </div>

            <ExecutiveSummary
              summary={executiveSummary}
              hasRunAnalysis={hasRunAnalysis}
            />

            <IssuesList
              issues={analysisResult?.issues}
              hasRunAnalysis={hasRunAnalysis}
            />

            <Recommendations
              recommendations={analysisResult?.recommendations}
              hasRunAnalysis={hasRunAnalysis}
            />

            <AgentResults
              agentResults={analysisResult?.agent_results}
              hasRunAnalysis={hasRunAnalysis}
            />

            <FinalConclusion
              conclusion={analysisResult?.final_conclusion}
              hasRunAnalysis={hasRunAnalysis}
            />
          </section>
        </>
      )}

      {activeSection === 'research' && <EvaluationResultsPage />}

      {activeSection === 'history' && (
        <section className="rounded-2xl bg-white border border-slate-200 shadow-xs p-6">
          <h2 className="text-lg font-semibold text-slate-900">
            Analysis History
          </h2>
          <p className="text-xs text-slate-500 mt-1">
            Recent evaluations recorded in this backend &amp; session
          </p>

          {(dashboardStats?.evaluations.length ?? 0) === 0 && history.length === 0 ? (
            <div className="mt-6 rounded-xl border border-slate-200 bg-slate-50 p-10 text-center text-sm text-slate-500">
              No evaluations have been executed yet.
            </div>
          ) : (
            <div className="mt-4 overflow-x-auto rounded-xl border border-slate-200">
              <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
                <thead className="bg-slate-50">
                  <tr>
                    <th className="px-4 py-3 font-semibold text-slate-600">Timestamp</th>
                    <th className="px-4 py-3 font-semibold text-slate-600">Target / File</th>
                    <th className="px-4 py-3 font-semibold text-slate-600">Score</th>
                    <th className="px-4 py-3 font-semibold text-slate-600">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 bg-white">
                  {history.map((entry) => (
                    <tr key={entry.id}>
                      <td className="px-4 py-3 text-slate-500 whitespace-nowrap">
                        {new Date(entry.timestamp).toLocaleString()}
                      </td>
                      <td className="px-4 py-3 font-medium text-slate-900">
                        {entry.filename}
                      </td>
                      <td className="px-4 py-3 text-slate-800">
                        {entry.score !== null ? `${entry.score}/100` : 'Not available'}
                      </td>
                      <td className="px-4 py-3">
                        <span
                          className={`inline-flex rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                            entry.status === 'Completed'
                              ? 'bg-emerald-50 text-emerald-700'
                              : 'bg-red-50 text-red-700'
                          }`}
                        >
                          {entry.status}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      )}

      {activeSection === 'reports' && (
        <section className="rounded-2xl bg-white border border-slate-200 shadow-xs p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-lg font-semibold text-slate-900">Reports</h2>
              <p className="text-xs text-slate-500 mt-1">
                Download generated JSON and standalone HTML evaluation reports
              </p>
            </div>
            {analysisResult && (
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={handleDownloadJson}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
                >
                  <Download className="h-3.5 w-3.5" />
                  Download JSON Report
                </button>
                {activeEvaluationId && (
                  <button
                    type="button"
                    onClick={handleOpenHtmlReport}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-teal-700 px-3.5 py-2 text-xs font-medium text-white hover:bg-teal-800"
                  >
                    <ExternalLink className="h-3.5 w-3.5" />
                    Open HTML Report
                  </button>
                )}
              </div>
            )}
          </div>

          {!analysisResult ? (
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-10 text-center">
              <FileSpreadsheet className="h-8 w-8 text-slate-400 mx-auto" />
              <p className="mt-3 text-sm font-medium text-slate-700">
                No report generated yet
              </p>
              <p className="mt-1 text-xs text-slate-500">
                Complete a backend evaluation from the Dashboard to download JSON or HTML reports.
              </p>
            </div>
          ) : (
            <pre className="max-h-[520px] overflow-auto rounded-xl border border-slate-200 bg-slate-950 text-slate-100 p-4 text-xs">
              {JSON.stringify(analysisResult.raw_response ?? analysisResult, null, 2)}
            </pre>
          )}
        </section>
      )}

      {activeSection === 'settings' && (
        <section className="rounded-2xl bg-white border border-slate-200 shadow-xs p-6 space-y-4">
          <div className="flex items-center gap-2.5">
            <Server className="h-5 w-5 text-teal-700" />
            <div>
              <h2 className="text-lg font-semibold text-slate-900">
                Backend Integration Settings
              </h2>
              <p className="text-xs text-slate-500">
                Configured via Vite environment variables (no API keys stored in frontend)
              </p>
            </div>
          </div>

          <dl className="divide-y divide-slate-100 rounded-xl border border-slate-200 bg-slate-50/50 px-4">
            <div className="py-3 flex flex-wrap items-center justify-between gap-2 text-sm">
              <dt className="text-slate-500 font-medium">VITE_API_URL</dt>
              <dd className="font-mono text-xs text-slate-900">{getApiBaseUrl()}</dd>
            </div>
            <div className="py-3 flex flex-wrap items-center justify-between gap-2 text-sm">
              <dt className="text-slate-500 font-medium">Evaluations Endpoint</dt>
              <dd className="font-mono text-xs text-slate-900">{getAnalyzeEndpointPath()}</dd>
            </div>
            <div className="py-3 flex flex-wrap items-center justify-between gap-2 text-sm">
              <dt className="text-slate-500 font-medium">Connection Status</dt>
              <dd className="text-xs text-slate-700">
                {healthStatus?.message ?? 'Checking...'}
              </dd>
            </div>
          </dl>
        </section>
      )}

      {fullReportOpen && analysisResult && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/75 p-4 backdrop-blur-xs"
          role="dialog"
          aria-modal="true"
          aria-label="Full Usability Evaluation Report"
        >
          <div className="max-w-5xl w-full max-h-[90vh] rounded-2xl bg-white shadow-2xl flex flex-col overflow-hidden">
            <div className="flex items-center justify-between px-6 py-4 border-b border-slate-200">
              <h3 className="text-base font-semibold text-slate-900">
                Full Usability Evaluation Report — Raw &amp; Structured Output
              </h3>
              <button
                type="button"
                onClick={() => setFullReportOpen(false)}
                className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-900"
                aria-label="Close full report"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="flex-1 overflow-y-auto p-6 space-y-6">
              <ExecutiveSummary summary={executiveSummary} hasRunAnalysis={hasRunAnalysis} />
              <IssuesList issues={analysisResult.issues} hasRunAnalysis={hasRunAnalysis} />
              <Recommendations recommendations={analysisResult.recommendations} hasRunAnalysis={hasRunAnalysis} />
              <AgentResults agentResults={analysisResult.agent_results} hasRunAnalysis={hasRunAnalysis} />
              <FinalConclusion conclusion={analysisResult.final_conclusion} hasRunAnalysis={hasRunAnalysis} />
              <div>
                <p className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">
                  Raw Backend JSON
                </p>
                <pre className="rounded-xl bg-slate-950 text-slate-100 p-4 text-xs overflow-x-auto">
                  {JSON.stringify(analysisResult.raw_response ?? analysisResult, null, 2)}
                </pre>
              </div>
            </div>
          </div>
        </div>
      )}
    </DashboardLayout>
  );
};
