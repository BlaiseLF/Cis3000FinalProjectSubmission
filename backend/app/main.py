"""FastAPI application entrypoint for Fairs: Discrimination-Free AI Hiring."""

from __future__ import annotations

import sqlite3
from contextlib import asynccontextmanager
from typing import Iterator

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from app.config import APP_NAME, APP_VERSION, get_cors_origins, get_database_path
from app.db import fetch_applicants, fetch_job, get_connection, init_database
from app.fairness import build_fairness_audit_response
from app.ml_experiment import run_ml_experiment
from app.reviews import (
    create_review_request,
    get_reviews_state,
    reset_reviews_demo,
    submit_review_decision,
)
from app.schemas import (
    ApplicantDetailResponse,
    ApplicantExplanationResponse,
    ApplicantsListResponse,
    FairnessAuditResponse,
    HealthResponse,
    JobRequisition,
    MLMetricsResponse,
    ReviewActionResponse,
    ReviewCreateRequest,
    ReviewDecisionRequest,
    ReviewResetResponse,
    ReviewsListResponse,
    ScreeningResponse,
    ScoringMode,
)
from app.scoring import (
    build_applicant_detail_response,
    build_applicants_list_response,
    build_explanation_response,
    build_screening_response,
)


def get_db() -> Iterator[sqlite3.Connection]:
    """FastAPI dependency yielding a SQLite connection."""
    with get_connection(get_database_path()) as conn:
        yield conn


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Ensure SQLite tables and canonical synthetic seed data exist on startup."""
    init_database(get_database_path())
    yield


app = FastAPI(
    title=APP_NAME,
    version=APP_VERSION,
    description=(
        "Educational AI hiring simulation backend reproducing the Figma design "
        "for Fairs: Discrimination-Free AI Hiring. Uses synthetic data only and "
        "keeps experimental scikit-learn ML diagnostics strictly separate from "
        "the deterministic 8-applicant simulation."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_cors_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", response_model=HealthResponse, tags=["System"])
def health_check(conn: sqlite3.Connection = Depends(get_db)) -> HealthResponse:
    """Report service health and database readiness."""
    applicants = fetch_applicants(conn)
    return HealthResponse(
        status="ok",
        service=APP_NAME,
        simulation_only=True,
        database_ready=True,
        applicant_count=len(applicants),
    )


@app.get("/api/job", response_model=JobRequisition, tags=["Simulation"])
def get_job(conn: sqlite3.Connection = Depends(get_db)) -> JobRequisition:
    """Return the fictional Junior Software Developer requisition (FRS-001)."""
    return JobRequisition(**fetch_job(conn))


@app.get("/api/applicants", response_model=ApplicantsListResponse, tags=["Applicants"])
def list_applicants(
    conn: sqlite3.Connection = Depends(get_db),
) -> ApplicantsListResponse:
    """List all 8 synthetic applicants with deterministic Biased and Fairer scores."""
    job = fetch_job(conn)
    applicants = fetch_applicants(conn)
    return build_applicants_list_response(
        applicants, job["requisition_id"], job["shortlist_size"]
    )


@app.get(
    "/api/applicants/{applicant_id}",
    response_model=ApplicantDetailResponse,
    tags=["Applicants"],
)
def get_applicant(
    applicant_id: str, conn: sqlite3.Connection = Depends(get_db)
) -> ApplicantDetailResponse:
    """Return full rubric breakdown and dual-mode scores for a single applicant."""
    job = fetch_job(conn)
    applicants = fetch_applicants(conn)
    try:
        return build_applicant_detail_response(
            applicants, applicant_id, job["shortlist_size"]
        )
    except KeyError as exc:
        raise HTTPException(
            status_code=404, detail=f"Applicant '{applicant_id}' not found."
        ) from exc


@app.get("/api/screening", response_model=ScreeningResponse, tags=["Screening"])
def run_screening(
    mode: ScoringMode = Query(
        default=ScoringMode.BIASED,
        description="Deterministic scoring mode: 'biased' (+14 male bonus) or 'fairer' (job-related evidence only).",
    ),
    conn: sqlite3.Connection = Depends(get_db),
) -> ScreeningResponse:
    """Return ranked applicants and top-4 shortlist for the chosen scoring mode."""
    job = fetch_job(conn)
    applicants = fetch_applicants(conn)
    return build_screening_response(
        applicants, job["requisition_id"], mode, job["shortlist_size"]
    )


@app.get("/api/fairness", response_model=FairnessAuditResponse, tags=["Fairness"])
def get_fairness_audit(
    conn: sqlite3.Connection = Depends(get_db),
) -> FairnessAuditResponse:
    """Compute gender selection rates, gaps, shortlist changes, and limitations."""
    job = fetch_job(conn)
    applicants = fetch_applicants(conn)
    return build_fairness_audit_response(
        applicants, job["requisition_id"], job["shortlist_size"]
    )


@app.get(
    "/api/explanations/{applicant_id}",
    response_model=ApplicantExplanationResponse,
    tags=["Explainability"],
)
def get_explanation(
    applicant_id: str, conn: sqlite3.Connection = Depends(get_db)
) -> ApplicantExplanationResponse:
    """Return arithmetic breakdown, ranks, recommendations, and explanations."""
    job = fetch_job(conn)
    applicants = fetch_applicants(conn)
    try:
        return build_explanation_response(
            applicants, applicant_id, job["shortlist_size"]
        )
    except KeyError as exc:
        raise HTTPException(
            status_code=404, detail=f"Applicant '{applicant_id}' not found."
        ) from exc


@app.get("/api/reviews", response_model=ReviewsListResponse, tags=["Human Review"])
def list_reviews(conn: sqlite3.Connection = Depends(get_db)) -> ReviewsListResponse:
    """List pending review requests, decided reviews, and audit history."""
    return get_reviews_state(conn)


@app.post(
    "/api/reviews",
    response_model=ReviewActionResponse,
    status_code=201,
    tags=["Human Review"],
)
def request_review(
    payload: ReviewCreateRequest, conn: sqlite3.Connection = Depends(get_db)
) -> ReviewActionResponse:
    """Submit a human review request for an applicant."""
    return create_review_request(
        conn, payload.applicant_id, payload.reason, payload.requested_by
    )


@app.post(
    "/api/reviews/{review_id}/decision",
    response_model=ReviewActionResponse,
    tags=["Human Review"],
)
def decide_review(
    review_id: str,
    payload: ReviewDecisionRequest,
    conn: sqlite3.Connection = Depends(get_db),
) -> ReviewActionResponse:
    """Record APPROVE, OVERRIDE, or RECONSIDER with a non-empty justification."""
    return submit_review_decision(
        conn, review_id, payload.action, payload.justification, payload.reviewer_name
    )


@app.post(
    "/api/reviews/reset",
    response_model=ReviewResetResponse,
    tags=["Human Review"],
)
def reset_reviews(conn: sqlite3.Connection = Depends(get_db)) -> ReviewResetResponse:
    """Reset the human review queue and decision history to initial demo state."""
    return reset_reviews_demo(conn)


@app.get(
    "/api/ml/metrics",
    response_model=MLMetricsResponse,
    tags=["Experimental ML"],
)
def get_ml_metrics() -> MLMetricsResponse:
    """Return real metrics from the separate synthetic scikit-learn fairness experiment."""
    return run_ml_experiment()
