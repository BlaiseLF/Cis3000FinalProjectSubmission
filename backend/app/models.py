from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Applicant(BaseModel):
    model_config = ConfigDict(extra="forbid")

    applicant_id: str
    name: str
    skills: List[str]
    years_experience: float = Field(ge=0)
    certifications: List[str]
    synthetic_group: str
    pair_id: str


class DemoJob(BaseModel):
    model_config = ConfigDict(extra="forbid")

    job_id: str
    title: str
    required_skills: Dict[str, float]
    minimum_years_experience: float = Field(ge=0)
    experience_points: float = Field(ge=0)
    required_certifications: Dict[str, float]
    recommendation_threshold: float = Field(ge=0, le=100)


class BiasPreference(BaseModel):
    model_config = ConfigDict(extra="forbid")

    attribute: Literal["synthetic_group"]
    preferred_value: str = Field(min_length=1)
    points: float = Field(gt=0, le=100)


class ScoreRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mode: Literal["fair", "bias_demo"] = "fair"
    applicant_ids: Optional[List[str]] = None
    bias_preference: Optional[BiasPreference] = None

    @model_validator(mode="after")
    def validate_bias_preference(self):
        if self.mode == "fair" and self.bias_preference is not None:
            raise ValueError("bias_preference is only allowed in bias_demo mode")
        if self.mode == "bias_demo" and self.bias_preference is None:
            raise ValueError("bias_preference is required in bias_demo mode")
        return self


class FairnessComparisonRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cutoff: float = Field(default=60, ge=0, le=100)
    bias_preference: BiasPreference


class ReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    applicant_id: str = Field(min_length=1)
    decision: Literal["advance", "do_not_advance", "needs_more_information"]
    reason: Optional[str] = Field(default=None, max_length=1000)


class BreakdownItem(BaseModel):
    criterion: str
    earned: float
    possible: float
    explanation: str


class ScoreResult(BaseModel):
    applicant_id: str
    name: str
    synthetic_group: str
    mode: Literal["fair", "bias_demo"]
    fair_score: float
    final_score: float
    recommendation: Literal["meets_demo_threshold", "below_demo_threshold"]
    threshold: float
    breakdown: List[BreakdownItem]
    explanation: str
    bias_demo_applied: bool


class HumanReview(BaseModel):
    review_id: str
    applicant_id: str
    decision: Literal["advance", "do_not_advance", "needs_more_information"]
    reason: Optional[str]
    reviewed_at: str
