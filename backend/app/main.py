from datetime import datetime, timezone
from typing import Dict, List, Optional
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Query

from app.data import load_demo_data
from app.models import (
    Applicant,
    BiasPreference,
    FairnessComparisonRequest,
    HumanReview,
    ReviewRequest,
    ScoreRequest,
)
from app.scoring import controlled_pair_results, score_applicant, selection_metrics

applicants, demo_job = load_demo_data()
applicants_by_id: Dict[str, Applicant] = {
    applicant.applicant_id: applicant for applicant in applicants
}
synthetic_groups = sorted({person.synthetic_group for person in applicants})
reviews: List[HumanReview] = []

app = FastAPI(
    title="Fairs: Discrimination-Free AI Hiring — Educational API",
    description=(
        "A classroom-only resume-screening simulation. Scores are illustrative, "
        "not measures of human worth or real hiring suitability."
    ),
    version="1.0.0",
)


def validate_preference(preference: BiasPreference) -> None:
    if preference.preferred_value not in synthetic_groups:
        raise HTTPException(
            status_code=422,
            detail=(
                "preferred_value must be one of the fictional groups: "
                + ", ".join(synthetic_groups)
            ),
        )


@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.get("/applicants", response_model=List[Applicant])
def list_applicants():
    return applicants


@app.get("/job")
def get_demo_job():
    return demo_job


@app.post("/score")
def score_applicants(request: ScoreRequest):
    if request.bias_preference is not None:
        validate_preference(request.bias_preference)
    if request.applicant_ids is None:
        selected_applicants = applicants
    else:
        unknown = sorted(set(request.applicant_ids) - set(applicants_by_id))
        if unknown:
            raise HTTPException(
                status_code=404, detail="Unknown applicant_id(s): " + ", ".join(unknown)
            )
        selected_applicants = [
            applicants_by_id[applicant_id] for applicant_id in request.applicant_ids
        ]

    results = [
        score_applicant(
            person, demo_job, request.mode, request.bias_preference
        )
        for person in selected_applicants
    ]
    return {
        "mode": request.mode,
        "results": results,
        "notice": (
            "Synthetic classroom examples only; scores are not objective measures "
            "of a person's worth or suitability."
        ),
    }


@app.post("/fairness/compare")
def compare_outcomes(request: FairnessComparisonRequest):
    validate_preference(request.bias_preference)
    fair_scores = {
        person.applicant_id: score_applicant(person, demo_job).final_score
        for person in applicants
    }
    demo_scores = {
        person.applicant_id: score_applicant(
            person, demo_job, "bias_demo", request.bias_preference
        ).final_score
        for person in applicants
    }
    return {
        "cutoff": request.cutoff,
        "metrics": {
            "fair": selection_metrics(
                applicants, fair_scores, synthetic_groups, request.cutoff
            ),
            "bias_demo": selection_metrics(
                applicants, demo_scores, synthetic_groups, request.cutoff
            ),
        },
        "controlled_paired_test": {
            "pair_count": len(applicants) // 2,
            "method": (
                "Within each synthetic pair, qualifications are identical and only "
                "the fictional group attribute differs. Per-pair score differences "
                "are reported; no inferential statistical claim is made."
            ),
            "results": controlled_pair_results(
                applicants, demo_job, request.bias_preference
            ),
        },
        "limitations": (
            "Small synthetic examples are illustrative, not proof of fairness or "
            "discrimination. Selection rates and disparate-impact ratios are "
            "educational indicators, not legal conclusions."
        ),
    }


@app.post("/reviews", response_model=HumanReview, status_code=201)
def submit_review(request: ReviewRequest):
    if request.applicant_id not in applicants_by_id:
        raise HTTPException(
            status_code=404, detail="Unknown applicant_id: " + request.applicant_id
        )
    review = HumanReview(
        review_id=str(uuid4()),
        applicant_id=request.applicant_id,
        decision=request.decision,
        reason=request.reason,
        reviewed_at=datetime.now(timezone.utc).isoformat(),
    )
    reviews.append(review)
    return review


@app.get("/reviews", response_model=List[HumanReview])
def get_reviews(applicant_id: Optional[str] = Query(default=None)):
    if applicant_id is not None and applicant_id not in applicants_by_id:
        raise HTTPException(
            status_code=404, detail="Unknown applicant_id: " + applicant_id
        )
    return [
        review
        for review in reviews
        if applicant_id is None or review.applicant_id == applicant_id
    ]
