"""Phase 14: AI vs Human Expert comparison metrics, confusion matrix, and Kappa agreement."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Sequence

from schemas.research import (
    ClassificationMetrics,
    ComparisonExperimentResult,
    DatasetEvaluationSample,
    ExpertAgreementMetrics,
    ExpertFindingAnnotation,
    MatchingRulesConfig,
    ScoreDifferenceRecord,
    SeverityConfusionMatrix,
)
from schemas.validation import NormalizedSeverity

SEVERITY_LABELS: tuple[NormalizedSeverity, ...] = ("low", "medium", "high", "critical")


def _tokenize(text: str) -> set[str]:
    return {
        tok
        for tok in re.findall(r"[a-z0-9]+", text.lower())
        if len(tok) > 1
    }


def jaccard_similarity(text_a: str, text_b: str) -> float:
    """Compute token Jaccard similarity in [0.0, 1.0]."""
    tokens_a = _tokenize(text_a)
    tokens_b = _tokenize(text_b)
    if not tokens_a or not tokens_b:
        return 0.0
    union = tokens_a | tokens_b
    if not union:
        return 0.0
    return len(tokens_a & tokens_b) / len(union)


def _normalize_category(cat: str) -> str:
    lowered = cat.strip().lower()
    if "access" in lowered or "contrast" in lowered:
        return "accessibility"
    if "consist" in lowered:
        return "consistency"
    if "heur" in lowered:
        return "heuristic"
    if "interact" in lowered or "nav" in lowered or "link" in lowered:
        return "interaction"
    if "layout" in lowered:
        return "layout"
    if "usab" in lowered:
        return "usability"
    return lowered


def _components_match(comp_a: str, comp_b: str) -> bool:
    a = comp_a.strip().lower()
    b = comp_b.strip().lower()
    if not a or not b:
        return False
    if a in b or b in a:
        return True
    return jaccard_similarity(a, b) >= 0.3


def _findings_match_score(
    ai_finding: ExpertFindingAnnotation,
    human_finding: ExpertFindingAnnotation,
    rules: MatchingRulesConfig,
) -> float | None:
    """Return a match score if ai_finding matches human_finding under rules, else None."""
    if rules.require_same_category:
        if _normalize_category(ai_finding.category) != _normalize_category(
            human_finding.category
        ):
            return None
    if rules.require_same_severity and ai_finding.severity != human_finding.severity:
        return None
    if rules.match_component and not _components_match(
        ai_finding.component, human_finding.component
    ):
        return None

    sim = jaccard_similarity(ai_finding.description, human_finding.description)
    if sim < rules.min_description_similarity:
        return None
    return sim + (0.1 if ai_finding.severity == human_finding.severity else 0.0)


def deduplicate_expert_findings(
    findings: Sequence[ExpertFindingAnnotation],
    rules: MatchingRulesConfig,
) -> list[ExpertFindingAnnotation]:
    """Deduplicate overlapping annotations across multiple human experts for ground truth."""
    unique: list[ExpertFindingAnnotation] = []
    for candidate in findings:
        duplicate = False
        for existing in unique:
            if (
                _normalize_category(existing.category)
                == _normalize_category(candidate.category)
                and _components_match(existing.component, candidate.component)
                and jaccard_similarity(existing.description, candidate.description)
                >= max(0.5, rules.min_description_similarity)
            ):
                duplicate = True
                break
        if not duplicate:
            unique.append(candidate)
    return unique


def compute_cohens_kappa(
    rater_a: Sequence[str], rater_b: Sequence[str], categories: Sequence[str]
) -> float | None:
    """Compute Cohen's Kappa for two raters over identical items."""
    if len(rater_a) != len(rater_b) or not rater_a:
        return None
    n = len(rater_a)
    observed = sum(1 for a, b in zip(rater_a, rater_b) if a == b) / n

    expected = 0.0
    for cat in categories:
        pa = sum(1 for a in rater_a if a == cat) / n
        pb = sum(1 for b in rater_b if b == cat) / n
        expected += pa * pb

    denom = 1.0 - expected
    if abs(denom) < 1e-12:
        return None
    return round((observed - expected) / denom, 4)


def compute_fleiss_kappa(
    ratings_matrix: Sequence[Sequence[int]],
) -> float | None:
    """Compute Fleiss' Kappa given N items x k categories count matrix."""
    if not ratings_matrix:
        return None
    n_items = len(ratings_matrix)
    n_categories = len(ratings_matrix[0])
    if n_categories == 0:
        return None

    raters_per_item = sum(ratings_matrix[0])
    if raters_per_item < 2:
        return None

    for row in ratings_matrix:
        if len(row) != n_categories or sum(row) != raters_per_item:
            return None

    p_j = [
        sum(row[j] for row in ratings_matrix) / (n_items * raters_per_item)
        for j in range(n_categories)
    ]
    p_e = sum(p * p for p in p_j)

    p_i = [
        (sum(c * c for c in row) - raters_per_item)
        / (raters_per_item * (raters_per_item - 1))
        for row in ratings_matrix
    ]
    p_bar = sum(p_i) / n_items

    denom = 1.0 - p_e
    if abs(denom) < 1e-12:
        return None
    return round((p_bar - p_e) / denom, 4)


def _score_bucket(score: int) -> str:
    if score >= 90:
        return "excellent"
    if score >= 75:
        return "good"
    if score >= 50:
        return "medium"
    return "poor"


class EvaluationComparison:
    """Compares AI usability evaluation results against independent human experts."""

    def __init__(self, rules: MatchingRulesConfig | None = None) -> None:
        self.rules = rules or MatchingRulesConfig()

    def compare(
        self, samples: Sequence[DatasetEvaluationSample]
    ) -> ComparisonExperimentResult:
        """Compute classification, score MAE, severity confusion matrix, and Kappa."""
        expert_ids: set[str] = set()
        for s in samples:
            for h in s.human_evaluations:
                expert_ids.add(h.expert_id)

        comparable = [
            s
            for s in samples
            if s.ai_evaluation is not None
            and s.ai_evaluation.overall_score is not None
            and len(s.human_evaluations) > 0
        ]

        limitations = [
            "Token-overlap matching approximates semantic equivalence and can miss paraphrased defects.",
            "Cohen's/Fleiss' Kappa can be undefined when all raters assign the exact same category (zero marginal variance).",
            "Single-screenshot evaluations cannot capture multi-page navigation unless URL simulation is included.",
        ]

        if not comparable:
            return ComparisonExperimentResult(
                experiment_status="pending",
                evaluated_screenshots=len(samples),
                screenshots_with_both_ai_and_human=0,
                num_human_experts=len(expert_ids),
                matching_rules=self.rules,
                expert_agreement=ExpertAgreementMetrics(
                    num_experts=len(expert_ids),
                    notes="Pending: no screenshots currently have both AI results and independent human expert annotations.",
                ),
                limitations=limitations,
                summary=(
                    f"Experiment pending: dataset contains {len(samples)} screenshot(s) and "
                    f"{len(expert_ids)} human expert annotation(s); waiting for paired AI and human evaluations."
                ),
            )

        tp = 0
        fp = 0
        fn = 0
        matrix: dict[str, dict[str, int]] = {
            h: {a: 0 for a in SEVERITY_LABELS} for h in SEVERITY_LABELS
        }
        matched_pairs = 0
        exact_sev_matches = 0
        score_diffs: list[ScoreDifferenceRecord] = []

        for sample in comparable:
            assert sample.ai_evaluation is not None
            ai_findings = list(sample.ai_evaluation.findings)
            human_raw = [f for h in sample.human_evaluations for f in h.findings]
            human_findings = deduplicate_expert_findings(human_raw, self.rules)

            # Greedy 1-to-1 matching by highest match score.
            candidate_pairs: list[tuple[float, int, int]] = []
            for ai_idx, ai_f in enumerate(ai_findings):
                for hu_idx, hu_f in enumerate(human_findings):
                    score = _findings_match_score(ai_f, hu_f, self.rules)
                    if score is not None:
                        candidate_pairs.append((score, ai_idx, hu_idx))

            candidate_pairs.sort(reverse=True, key=lambda x: x[0])
            used_ai: set[int] = set()
            used_hu: set[int] = set()

            for _, ai_idx, hu_idx in candidate_pairs:
                if ai_idx in used_ai or hu_idx in used_hu:
                    continue
                used_ai.add(ai_idx)
                used_hu.add(hu_idx)
                tp += 1
                matched_pairs += 1
                hu_sev = human_findings[hu_idx].severity
                ai_sev = ai_findings[ai_idx].severity
                matrix[hu_sev][ai_sev] += 1
                if hu_sev == ai_sev:
                    exact_sev_matches += 1

            fp += len(ai_findings) - len(used_ai)
            fn += len(human_findings) - len(used_hu)

            ai_score = float(sample.ai_evaluation.overall_score)  # type: ignore[arg-type]
            human_avg = sum(h.overall_score for h in sample.human_evaluations) / len(
                sample.human_evaluations
            )
            score_diffs.append(
                ScoreDifferenceRecord(
                    screenshot_id=sample.screenshot_id,
                    ai_score=round(ai_score, 2),
                    human_average_score=round(human_avg, 2),
                    difference=round(ai_score - human_avg, 2),
                    absolute_error=round(abs(ai_score - human_avg), 2),
                )
            )

        precision = round(tp / (tp + fp), 4) if (tp + fp) > 0 else 0.0
        recall = round(tp / (tp + fn), 4) if (tp + fn) > 0 else 0.0
        f1 = (
            round(2 * precision * recall / (precision + recall), 4)
            if (precision + recall) > 0
            else 0.0
        )

        ai_avg_total = round(
            sum(d.ai_score for d in score_diffs) / len(score_diffs), 2
        )
        human_avg_total = round(
            sum(d.human_average_score for d in score_diffs) / len(score_diffs), 2
        )
        mae = round(sum(d.absolute_error for d in score_diffs) / len(score_diffs), 2)

        agreement_rate = (
            round(exact_sev_matches / matched_pairs, 4) if matched_pairs > 0 else 0.0
        )

        expert_agreement = self._compute_expert_agreement(comparable, expert_ids)

        return ComparisonExperimentResult(
            experiment_status="completed",
            evaluated_screenshots=len(samples),
            screenshots_with_both_ai_and_human=len(comparable),
            num_human_experts=len(expert_ids),
            matching_rules=self.rules,
            classification_metrics=ClassificationMetrics(
                true_positives=tp,
                false_positives=fp,
                false_negatives=fn,
                precision=precision,
                recall=recall,
                f1_score=f1,
            ),
            ai_average_score=ai_avg_total,
            human_average_score=human_avg_total,
            mae=mae,
            score_differences=score_diffs,
            severity_confusion_matrix=SeverityConfusionMatrix(
                labels=list(SEVERITY_LABELS),
                matrix=matrix,
                matched_count=matched_pairs,
                exact_agreement_rate=agreement_rate,
            ),
            expert_agreement=expert_agreement,
            limitations=limitations,
            summary=(
                f"Evaluated {len(comparable)} paired screenshot(s) against {len(expert_ids)} "
                f"expert(s): Precision={precision:.2f}, Recall={recall:.2f}, F1={f1:.2f}, MAE={mae:.2f}."
            ),
        )

    @staticmethod
    def _compute_expert_agreement(
        samples: Sequence[DatasetEvaluationSample],
        expert_ids: set[str],
    ) -> ExpertAgreementMetrics:
        """Calculate Cohen's Kappa (2 experts) and Fleiss' Kappa (>=2 experts) on score tiers."""
        buckets = ("excellent", "good", "medium", "poor")
        sorted_experts = sorted(expert_ids)

        cohen: float | None = None
        if len(sorted_experts) >= 2:
            e1, e2 = sorted_experts[0], sorted_experts[1]
            r1: list[str] = []
            r2: list[str] = []
            for s in samples:
                by_exp = {h.expert_id: h for h in s.human_evaluations}
                if e1 in by_exp and e2 in by_exp:
                    r1.append(_score_bucket(by_exp[e1].overall_score))
                    r2.append(_score_bucket(by_exp[e2].overall_score))
            cohen = compute_cohens_kappa(r1, r2, buckets)

        fleiss: float | None = None
        multi_samples = [s for s in samples if len(s.human_evaluations) >= 2]
        if multi_samples:
            min_raters = min(len(s.human_evaluations) for s in multi_samples)
            if min_raters >= 2:
                ratings_mat: list[list[int]] = []
                for s in multi_samples:
                    row = [0, 0, 0, 0]
                    for h in s.human_evaluations[:min_raters]:
                        idx = buckets.index(_score_bucket(h.overall_score))
                        row[idx] += 1
                    ratings_mat.append(row)
                fleiss = compute_fleiss_kappa(ratings_mat)

        note_parts = []
        if len(sorted_experts) < 2:
            note_parts.append("At least 2 independent experts are required for Kappa.")
        elif cohen is None and fleiss is None:
            note_parts.append("Kappa undefined due to uniform rater agreement or unmatched pairs.")

        return ExpertAgreementMetrics(
            cohens_kappa=cohen,
            fleiss_kappa=fleiss,
            num_experts=len(sorted_experts),
            notes=" ".join(note_parts) if note_parts else "Computed on score classification tiers.",
        )


def load_evaluation_dataset(manifest_path: Path) -> list[DatasetEvaluationSample]:
    """Load dataset samples from a JSON manifest file."""
    if not manifest_path.exists():
        return []
    raw = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        return []
    return [DatasetEvaluationSample.model_validate(item) for item in raw]
