import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { Dashboard } from '../Dashboard';
import * as analysisService from '../../services/analysisService';
import type { EvaluationV1Record, ResearchComparisonResult } from '../../types/analysis';

vi.mock('../../services/analysisService', async () => {
  const actual = await vi.importActual<typeof import('../../services/analysisService')>(
    '../../services/analysisService',
  );
  return {
    ...actual,
    checkBackendHealth: vi.fn(),
    listEvaluations: vi.fn(),
    createEvaluation: vi.fn(),
    getEvaluationStatus: vi.fn(),
    getEvaluation: vi.fn(),
    fetchEvaluationJsonReport: vi.fn(),
    fetchResearchComparison: vi.fn(),
  };
});

class MockImage {
  naturalWidth = 1280;
  naturalHeight = 720;
  onload: (() => void) | null = null;
  onerror: (() => void) | null = null;
  set src(_val: string) {
    setTimeout(() => this.onload?.(), 0);
  }
}

const SAMPLE_RECORD: EvaluationV1Record = {
  evaluation_id: 'eval-frontend-01',
  mode: 'complete_evaluation',
  status: 'completed',
  created_at: '2026-12-08T16:00:00Z',
  updated_at: '2026-12-08T16:00:02Z',
  target_url: 'https://example.com',
  screenshot_info: {
    filename: 'login.png',
    format: 'PNG',
    width: 1280,
    height: 720,
    channels: 3,
    file_size: 12000,
  },
  agent_statuses: {
    perception: 'Completed',
    usability: 'Completed',
    accessibility: 'Completed',
    consistency: 'Completed',
    heuristic: 'Completed',
    evaluation: 'Completed',
    report: 'Completed',
    playwright_interaction: 'Completed',
  },
  overall_score: 86,
  classification: 'Good',
  validation_status: 'valid',
  json_report: {
    evaluation_id: 'eval-frontend-01',
    mode: 'complete_evaluation',
    target_url: 'https://example.com',
    screenshot_info: { filename: 'login.png', width: 1280, height: 720 },
    evaluation_date: '2026-12-08T16:00:02Z',
    overall_score: 86,
    classification: 'Good',
    individual_agent_results: {
      perception: {
        agent_name: 'perception',
        status: 'completed',
        findings_count: 5,
        issues: [],
        errors: [],
        summary: 'Detected login form',
      },
    },
    detected_ui_components: { counts: { buttons: 1, inputs: 2 } },
    usability_issues: [
      {
        issue_id: 'USB-001',
        title: 'Missing password rules',
        description: 'Password rules are not displayed inline.',
        evidence: 'Password input has no helper hint.',
        severity: 'Medium',
        recommendation: 'Add inline password requirements below input.',
        confidence: 'High',
        verification_status: 'Verified',
        category: 'Usability',
        affected_element: 'INP-002',
      },
    ],
    accessibility_issues: [],
    consistency_issues: [],
    heuristic_findings: [],
    interaction_findings: [],
    severity_levels: { critical: 0, high: 0, medium: 1, low: 0, total: 1 },
    recommendations: [
      {
        id: 'REC-001',
        title: 'Show password rules inline',
        priority: 'Medium',
        description: 'Display password complexity hints below the field.',
        related_issue_ids: ['USB-001'],
      },
    ],
    validation_status: 'valid',
    validation_errors: [],
    executive_summary: 'Good login UI with one medium guidance improvement.',
    final_conclusion: 'Interface is clear and usable with one minor guidance fix.',
  },
};

describe('Dashboard React UI (Phase 11, 13 & 14)', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    (globalThis as unknown as { Image: typeof MockImage }).Image = MockImage;

    vi.mocked(analysisService.checkBackendHealth).mockResolvedValue({
      reachable: true,
      apiUrl: 'http://localhost:8000',
      endpointConfigured: true,
      message: 'Connected to FastAPI',
    });
    vi.mocked(analysisService.listEvaluations).mockResolvedValue({
      total_evaluations: 1,
      average_usability_score: 86,
      critical_issues: 0,
      evaluations: [],
    });
  });

  it('supports mode selection, URL input, screenshot upload, progress, results display, and JSON/HTML download', async () => {
    const user = userEvent.setup();
    vi.mocked(analysisService.createEvaluation).mockResolvedValue({
      ...SAMPLE_RECORD,
      status: 'running',
      agent_statuses: { ...SAMPLE_RECORD.agent_statuses, report: 'Running' },
    });
    vi.mocked(analysisService.getEvaluationStatus).mockResolvedValue({
      evaluation_id: 'eval-frontend-01',
      mode: 'complete_evaluation',
      status: 'completed',
      updated_at: '2026-12-08T16:00:02Z',
      agent_statuses: SAMPLE_RECORD.agent_statuses,
      validation_status: 'valid',
      overall_score: 86,
    });
    vi.mocked(analysisService.getEvaluation).mockResolvedValue(SAMPLE_RECORD);
    vi.mocked(analysisService.fetchEvaluationJsonReport).mockResolvedValue(
      SAMPLE_RECORD.json_report,
    );

    const openSpy = vi.spyOn(window, 'open').mockImplementation(() => null);

    render(<Dashboard />);

    // Mode selection & URL input
    const completeBtn = screen.getByRole('radio', { name: /Complete Evaluation/i });
    await user.click(completeBtn);
    expect(completeBtn).toHaveAttribute('aria-checked', 'true');

    const urlInput = screen.getByLabelText(/Website URL/i);
    await user.type(urlInput, 'https://example.com');

    // Screenshot upload
    const fileInput = screen.getByLabelText(/Browse screenshot file/i) as HTMLInputElement;
    const pngFile = new File([new Uint8Array([137, 80, 78, 71])], 'login.png', {
      type: 'image/png',
    });
    fireEvent.change(fileInput, { target: { files: [pngFile] } });

    await waitFor(() => {
      expect(screen.getAllByText(/login\.png/i).length).toBeGreaterThan(0);
    });

    // Start evaluation
    const startBtn = screen.getByRole('button', { name: /Start Evaluation/i });
    expect(startBtn).toBeEnabled();
    await user.click(startBtn);

    // Results displayed
    await waitFor(() => {
      expect(screen.getByText('Missing password rules')).toBeInTheDocument();
      expect(screen.getByText('Show password rules inline')).toBeInTheDocument();
      expect(screen.getByText(/7 \/ 8 Agents Completed|8 \/ 8 Agents Completed/)).toBeInTheDocument();
    });

    // Download JSON & HTML buttons
    const jsonBtn = screen.getByRole('button', { name: /Download JSON Report/i });
    const htmlBtn = screen.getByRole('button', { name: /Download HTML Report/i });
    expect(jsonBtn).toBeEnabled();
    expect(htmlBtn).toBeEnabled();

    await user.click(jsonBtn);
    expect(analysisService.fetchEvaluationJsonReport).toHaveBeenCalledWith('eval-frontend-01');

    await user.click(htmlBtn);
    expect(openSpy).toHaveBeenCalledWith(
      'http://localhost:8000/api/v1/evaluations/eval-frontend-01/report/html',
      '_blank',
      'noopener,noreferrer',
    );
    openSpy.mockRestore();
  });

  it('displays clear error alert when backend evaluation request fails', async () => {
    const user = userEvent.setup();
    vi.mocked(analysisService.createEvaluation).mockRejectedValue(
      new analysisService.AnalysisApiError('FastAPI server offline', 'NETWORK_ERROR'),
    );

    render(<Dashboard />);
    const modeBtn = screen.getByRole('radio', { name: /Website Interaction Analysis/i });
    await user.click(modeBtn);
    await user.type(screen.getByLabelText(/Website URL/i), 'https://example.com');
    await user.click(screen.getByRole('button', { name: /Start Evaluation/i }));

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent(/FastAPI server offline/i);
    });
  });

  it('renders Phase 14 Evaluation Results dashboard with real comparison metrics', async () => {
    const user = userEvent.setup();
    const mockResearch: ResearchComparisonResult = {
      experiment_status: 'completed',
      evaluated_screenshots: 4,
      screenshots_with_both_ai_and_human: 4,
      num_human_experts: 2,
      classification_metrics: {
        true_positives: 6,
        false_positives: 2,
        false_negatives: 1,
        precision: 0.75,
        recall: 0.8571,
        f1_score: 0.8,
      },
      ai_average_score: 76.5,
      human_average_score: 74.0,
      mae: 3.5,
      score_differences: [
        {
          screenshot_id: 'sample-1',
          ai_score: 80,
          human_average_score: 76,
          difference: 4,
          absolute_error: 4,
        },
      ],
      severity_confusion_matrix: {
        labels: ['low', 'medium', 'high', 'critical'],
        matrix: {
          low: { low: 1, medium: 0, high: 0, critical: 0 },
          medium: { low: 0, medium: 3, high: 1, critical: 0 },
          high: { low: 0, medium: 0, high: 1, critical: 0 },
          critical: { low: 0, medium: 0, high: 0, critical: 0 },
        },
        matched_count: 6,
        exact_agreement_rate: 0.8333,
      },
      expert_agreement: {
        cohens_kappa: 0.72,
        fleiss_kappa: 0.72,
        num_experts: 2,
        notes: 'Computed on score tiers.',
      },
      limitations: [],
      summary: 'Evaluated 4 paired samples.',
    };
    vi.mocked(analysisService.fetchResearchComparison).mockResolvedValue(mockResearch);

    render(<Dashboard />);
    await user.click(screen.getByRole('button', { name: /Evaluation Results/i }));

    await waitFor(() => {
      expect(screen.getByText(/AI vs Human Expert Evaluation Results/i)).toBeInTheDocument();
      expect(screen.getByText('0.750')).toBeInTheDocument();
      expect(screen.getByText('0.800')).toBeInTheDocument();
      expect(screen.getByText('3.50')).toBeInTheDocument();
      expect(screen.getByText('83.3%')).toBeInTheDocument();
    });
  });
});
