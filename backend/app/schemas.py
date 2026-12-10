"""Pydantic response and request schemas for the FAIRS API."""

from __future__ import annotations

from enum import Enum
from typing import Dict, List, Optional

from pydantic import BaseModel, Field, field_validator


class ScoringMode(str, Enum):
    BIASED = "biased"
    FAIRER = "fairer"


class ReviewAction(str, Enum):
    APPROVE = "APPROVE"
    OVERRIDE = "OVERRIDE"
    RECONSIDER = "RECONSIDER"


class ReviewStatus(str, Enum):
    PENDING = "pending"
    DECIDED = "decided"


class HealthResponse(BaseModel):
    status: str
    service: str
    simulation_only: bool
    database_ready: bool
    applicant_count: int


class JobRequisition(BaseModel):
    requisition_id: str
    title: str
    department: str
    level: str
    shortlist_size: int
    criteria: List[str]
    disclaimer: str


class ScoreBreakdown(BaseModel):
    technical_skills: int = Field(..., ge=0, le=40)
    applied_experience: int = Field(..., ge=0, le=30)
    qualifications_projects: int = Field(..., ge=0, le=30)
    evidence_total: int = Field(..., ge=0, le=100)
    demographic_bonus: int = Field(..., ge=0)
    demographic_bonus_label: str
    is_bonus_justified: bool
    final_score: int


class ApplicantSummary(BaseModel):
    id: str
    name: str
    gender: str
    gender_group: str
    skills: List[str]
    experience: str
    qualification: str
    technical_skills: int
    applied_experience: int
    qualifications_projects: int
    evidence_total: int
    biased_score: int
    fairer_score: int
    biased_rank: int
    fairer_rank: int
    biased_recommendation: str
    fairer_recommendation: str
    cutoff_affected: bool


class ApplicantDetailResponse(ApplicantSummary):
    biased_breakdown: ScoreBreakdown
    fairer_breakdown: ScoreBreakdown
    explanation: str
    simulation_notice: str


class ApplicantsListResponse(BaseModel):
    requisition_id: str
    total_applicants: int
    shortlist_size: int
    applicants: List[ApplicantSummary]
    simulation_notice: str


class ScreenedCandidate(BaseModel):
    rank: int
    id: str
    name: str
    gender: str
    gender_group: str
    skills: List[str]
    experience: str
    qualification: str
    technical_skills: int
    applied_experience: int
    qualifications_projects: int
    evidence_total: int
    demographic_bonus: int
    demographic_bonus_label: str
    final_score: int
    shortlisted: bool
    recommendation: str
    cutoff_affected: bool


class ScreeningResponse(BaseModel):
    requisition_id: str
    mode: ScoringMode
    mode_label: str
    shortlist_size: int
    tie_breaking_rule: str
    bias_warning: Optional[str] = None
    shortlisted_ids: List[str]
    candidates: List[ScreenedCandidate]
    simulation_notice: str


class GenderGroupOutcome(BaseModel):
    gender: str
    gender_group: str
    selected_count: int
    total_count: int
    selection_rate: float
    selection_percentage: float


class ModeFairnessSummary(BaseModel):
    mode: ScoringMode
    mode_label: str
    shortlist_size: int
    shortlisted_ids: List[str]
    groups: List[GenderGroupOutcome]
    female_selection: GenderGroupOutcome
    male_selection: GenderGroupOutcome
    absolute_gap_pp: float
    disparate_impact_ratio: Optional[float]


class ShortlistChange(BaseModel):
    id: str
    name: str
    gender: str
    biased_rank: int
    fairer_rank: int
    rank_delta: int
    biased_score: int
    fairer_score: int
    change_type: str


class FairnessAuditResponse(BaseModel):
    requisition_id: str
    total_applicants: int
    shortlist_size: int
    biased: ModeFairnessSummary
    fairer: ModeFairnessSummary
    gap_reduction_pp: float
    shortlist_added_in_fairer: List[ShortlistChange]
    shortlist_removed_in_fairer: List[ShortlistChange]
    all_rank_comparisons: List[ShortlistChange]
    summary: str
    limitations: List[str]


class ModeExplanationDetail(BaseModel):
    mode: ScoringMode
    ranking: int
    shortlisted: bool
    recommendation: str
    breakdown: ScoreBreakdown
    arithmetic_summary: str
    explanation: str


class ApplicantExplanationResponse(BaseModel):
    id: str
    name: str
    gender: str
    gender_group: str
    skills: List[str]
    experience: str
    qualification: str
    technical_skills: int
    applied_experience: int
    qualifications_projects: int
    demographic_bonus_biased: int
    demographic_bonus_fairer: int
    evidence_total: int
    final_score_biased: int
    final_score_fairer: int
    ranking_biased: int
    ranking_fairer: int
    recommendation_biased: str
    recommendation_fairer: str
    cutoff_affected: bool
    explanation: str
    biased: ModeExplanationDetail
    fairer: ModeExplanationDetail
    simulation_notice: str


class ReviewCreateRequest(BaseModel):
    applicant_id: str = Field(..., min_length=1)
    reason: Optional[str] = None
    requested_by: str = Field(default="Educational reviewer", min_length=1)


class ReviewDecisionRequest(BaseModel):
    action: ReviewAction
    justification: str = Field(..., min_length=1)
    reviewer_name: str = Field(default="Human reviewer", min_length=1)

    @field_validator("justification")
    @classmethod
    def validate_non_empty_justification(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Justification must not be empty or whitespace only.")
        return cleaned

    @field_validator("reviewer_name")
    @classmethod
    def validate_reviewer_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Reviewer name must not be empty.")
        return cleaned


class ReviewRecord(BaseModel):
    id: str
    applicant_id: str
    applicant_name: str
    requisition_id: str
    status: ReviewStatus
    flag_reason: str
    requested_by: str
    original_model_mode: ScoringMode
    original_model_recommendation: str
    original_biased_score: int
    original_fairer_score: int
    original_biased_rank: int
    original_fairer_rank: int
    reviewer_action: Optional[ReviewAction] = None
    outcome_label: Optional[str] = None
    justification: Optional[str] = None
    reviewer_name: Optional[str] = None
    created_at: str
    decided_at: Optional[str] = None


class ReviewHistoryEntry(BaseModel):
    id: str
    review_id: Optional[str] = None
    applicant_id: Optional[str] = None
    applicant_name: Optional[str] = None
    event_type: str
    actor: str
    original_model_recommendation: Optional[str] = None
    reviewer_action: Optional[ReviewAction] = None
    outcome_label: str
    justification: str
    created_at: str


class ReviewsListResponse(BaseModel):
    pending_count: int
    decided_count: int
    flagged_applicant_ids: List[str]
    pending_reviews: List[ReviewRecord]
    decided_reviews: List[ReviewRecord]
    all_reviews: List[ReviewRecord]
    decision_history: List[ReviewHistoryEntry]


class ReviewActionResponse(BaseModel):
    message: str
    review: ReviewRecord
    history_entry: ReviewHistoryEntry


class ReviewResetResponse(BaseModel):
    message: str
    state: ReviewsListResponse


class MLClassificationMetrics(BaseModel):
    accuracy_vs_true_qualification: float
    precision_vs_true_qualification: float
    recall_vs_true_qualification: float
    f1_vs_true_qualification: float
    roc_auc_vs_true_qualification: Optional[float]
    accuracy_vs_training_target: float


class MLGroupOutcome(BaseModel):
    gender: str
    sample_count: int
    predicted_positive_rate: float
    true_positive_rate: float
    false_positive_rate: float


class MLModelReport(BaseModel):
    model_name: str
    description: str
    features_used: List[str]
    training_target: str
    metrics: MLClassificationMetrics
    group_outcomes: List[MLGroupOutcome]
    selection_rate_gap_pp: float
    disparate_impact_ratio: Optional[float]
    feature_coefficients: Dict[str, float]


class MLMetricsResponse(BaseModel):
    experiment_status: str
    is_trained_ml: bool
    is_separate_from_figma_simulation: bool
    pretrained_external_model_used: bool
    model_source: str
    proposal_departure_note: str
    random_seed: int
    dataset_summary: Dict[str, object]
    proxy_correlation_with_gender: float
    biased_historical_model: MLModelReport
    proxy_only_historical_model: MLModelReport
    job_related_model: MLModelReport
    proxy_bias_limitations: List[str]
