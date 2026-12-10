"""Human review queue, decision recording, and audit history persistence."""

from __future__ import annotations

import sqlite3
from typing import Any, Dict, List, Optional
from uuid import uuid4

from fastapi import HTTPException

from app.db import fetch_applicant_by_id, fetch_applicants, fetch_job, utc_now_iso
from app.schemas import (
    ReviewAction,
    ReviewActionResponse,
    ReviewHistoryEntry,
    ReviewRecord,
    ReviewResetResponse,
    ReviewsListResponse,
    ReviewStatus,
    ScoringMode,
)
from app.scoring import build_dual_mode_index


def _row_to_review(row: sqlite3.Row, applicant_name: str) -> ReviewRecord:
    return ReviewRecord(
        id=row["id"],
        applicant_id=row["applicant_id"],
        applicant_name=applicant_name,
        requisition_id=row["requisition_id"],
        status=ReviewStatus(row["status"]),
        flag_reason=row["flag_reason"],
        requested_by=row["requested_by"],
        original_model_mode=ScoringMode(row["original_model_mode"]),
        original_model_recommendation=row["original_model_recommendation"],
        original_biased_score=row["original_biased_score"],
        original_fairer_score=row["original_fairer_score"],
        original_biased_rank=row["original_biased_rank"],
        original_fairer_rank=row["original_fairer_rank"],
        reviewer_action=(
            ReviewAction(row["reviewer_action"]) if row["reviewer_action"] else None
        ),
        outcome_label=row["outcome_label"],
        justification=row["justification"],
        reviewer_name=row["reviewer_name"],
        created_at=row["created_at"],
        decided_at=row["decided_at"],
    )


def _row_to_history(row: sqlite3.Row) -> ReviewHistoryEntry:
    return ReviewHistoryEntry(
        id=row["id"],
        review_id=row["review_id"],
        applicant_id=row["applicant_id"],
        applicant_name=row["applicant_name"],
        event_type=row["event_type"],
        actor=row["actor"],
        original_model_recommendation=row["original_model_recommendation"],
        reviewer_action=(
            ReviewAction(row["reviewer_action"]) if row["reviewer_action"] else None
        ),
        outcome_label=row["outcome_label"],
        justification=row["justification"],
        created_at=row["created_at"],
    )


def _flagged_reason(entry: Dict[str, Any]) -> str:
    """Build an accurate flag reason from the dual-mode comparison."""
    applicant = entry["applicant"]
    b_row = entry["biased"]
    f_row = entry["fairer"]
    b_bd = b_row["breakdown"]
    f_bd = f_row["breakdown"]

    if not b_row["shortlisted"] and f_row["shortlisted"]:
        return (
            f"{applicant['name']} has {b_bd.evidence_total} job-related evidence points "
            f"(Fairer rank #{f_row['rank']}) but was excluded at Biased rank #{b_row['rank']} "
            f"when an unjustified demographic bonus pushed lower-evidence male applicants above the cutoff."
        )
    if b_row["shortlisted"] and not f_row["shortlisted"]:
        return (
            f"{applicant['name']} was shortlisted at Biased rank #{b_row['rank']} with a "
            f"score of {b_bd.final_score}, including a +{b_bd.demographic_bonus} demographic bonus "
            f"unrelated to job qualifications (Fairer score {f_bd.final_score}, rank #{f_row['rank']})."
        )
    return (
        f"Manual review requested for {applicant['name']} (Biased score {b_bd.final_score}, "
        f"rank #{b_row['rank']}; Fairer score {f_bd.final_score}, rank #{f_row['rank']})."
    )


def _compute_outcome_label(
    action: ReviewAction, original_recommendation: str
) -> str:
    is_shortlisted = original_recommendation == "Shortlist"
    if action == ReviewAction.APPROVE:
        return "Approve shortlist" if is_shortlisted else "Approve exclusion"
    if action == ReviewAction.OVERRIDE:
        return "Override to not shortlisted" if is_shortlisted else "Override to shortlist"
    return "Reconsider with more evidence"


def seed_initial_reviews(conn: sqlite3.Connection) -> None:
    """Seed the initial flagged review cases (Lena and Eli) and baseline history entry."""
    job = fetch_job(conn)
    applicants = fetch_applicants(conn)
    dual_index = build_dual_mode_index(applicants, job["shortlist_size"])
    now = utc_now_iso()

    flagged_ids = [
        aid for aid, entry in dual_index.items() if entry["cutoff_affected"]
    ]
    for aid in flagged_ids:
        entry = dual_index[aid]
        b_row = entry["biased"]
        f_row = entry["fairer"]
        review_id = f"rev-{aid}"
        conn.execute(
            """
            INSERT INTO reviews (
                id, applicant_id, requisition_id, status, flag_reason, requested_by,
                original_model_mode, original_model_recommendation,
                original_biased_score, original_fairer_score,
                original_biased_rank, original_fairer_rank, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                review_id,
                aid,
                job["requisition_id"],
                ReviewStatus.PENDING.value,
                _flagged_reason(entry),
                "Automated fairness flag",
                ScoringMode.BIASED.value,
                b_row["recommendation"],
                b_row["breakdown"].final_score,
                f_row["breakdown"].final_score,
                b_row["rank"],
                f_row["rank"],
                now,
            ),
        )

    conn.execute(
        """
        INSERT INTO review_history (
            id, review_id, applicant_id, applicant_name, event_type, actor,
            original_model_recommendation, reviewer_action, outcome_label,
            justification, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            "hist-baseline",
            None,
            None,
            None,
            "AUTOMATED_FLAG",
            "Baseline fairness check",
            None,
            None,
            "Flagged cutoff shift (Lena Ortiz & Eli Turner)",
            "A rank change at the top-four cutoff between Biased Model and Fairer Model triggered human review.",
            now,
        ),
    )


def ensure_initial_reviews_seeded(conn: sqlite3.Connection) -> None:
    """Populate initial demo reviews only when the reviews and history tables are empty."""
    review_count = conn.execute("SELECT COUNT(*) FROM reviews").fetchone()[0]
    history_count = conn.execute("SELECT COUNT(*) FROM review_history").fetchone()[0]
    if review_count == 0 and history_count == 0:
        seed_initial_reviews(conn)


def get_reviews_state(conn: sqlite3.Connection) -> ReviewsListResponse:
    """Load current pending reviews, decided reviews, and full decision history."""
    applicants = fetch_applicants(conn)
    names_by_id = {a["id"]: a["name"] for a in applicants}
    dual_index = build_dual_mode_index(applicants)
    flagged_ids = [
        aid for aid, entry in dual_index.items() if entry["cutoff_affected"]
    ]

    review_rows = conn.execute(
        "SELECT * FROM reviews ORDER BY created_at ASC, rowid ASC"
    ).fetchall()
    all_reviews = [
        _row_to_review(row, names_by_id.get(row["applicant_id"], row["applicant_id"]))
        for row in review_rows
    ]
    pending = [r for r in all_reviews if r.status == ReviewStatus.PENDING]
    decided = [r for r in all_reviews if r.status == ReviewStatus.DECIDED]

    history_rows = conn.execute(
        "SELECT * FROM review_history ORDER BY created_at DESC, rowid DESC"
    ).fetchall()
    history = [_row_to_history(row) for row in history_rows]

    return ReviewsListResponse(
        pending_count=len(pending),
        decided_count=len(decided),
        flagged_applicant_ids=flagged_ids,
        pending_reviews=pending,
        decided_reviews=decided,
        all_reviews=all_reviews,
        decision_history=history,
    )


def create_review_request(
    conn: sqlite3.Connection,
    applicant_id: str,
    reason: Optional[str],
    requested_by: str,
) -> ReviewActionResponse:
    """Create a new human-review request while preserving original model recommendations."""
    applicant = fetch_applicant_by_id(conn, applicant_id)
    if applicant is None:
        raise HTTPException(
            status_code=404, detail=f"Unknown applicant_id '{applicant_id}'."
        )

    existing_pending = conn.execute(
        "SELECT id FROM reviews WHERE applicant_id = ? AND status = ?",
        (applicant_id, ReviewStatus.PENDING.value),
    ).fetchone()
    if existing_pending is not None:
        raise HTTPException(
            status_code=409,
            detail=(
                f"A pending review ('{existing_pending['id']}') already exists for "
                f"applicant '{applicant_id}'."
            ),
        )

    job = fetch_job(conn)
    applicants = fetch_applicants(conn)
    dual_index = build_dual_mode_index(applicants, job["shortlist_size"])
    entry = dual_index[applicant_id]
    b_row = entry["biased"]
    f_row = entry["fairer"]

    review_id = f"rev-{applicant_id}-{uuid4().hex[:8]}"
    now = utc_now_iso()
    flag_reason = (
        reason.strip() if reason and reason.strip() else _flagged_reason(entry)
    )

    conn.execute(
        """
        INSERT INTO reviews (
            id, applicant_id, requisition_id, status, flag_reason, requested_by,
            original_model_mode, original_model_recommendation,
            original_biased_score, original_fairer_score,
            original_biased_rank, original_fairer_rank, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            review_id,
            applicant_id,
            job["requisition_id"],
            ReviewStatus.PENDING.value,
            flag_reason,
            requested_by.strip(),
            ScoringMode.BIASED.value,
            b_row["recommendation"],
            b_row["breakdown"].final_score,
            f_row["breakdown"].final_score,
            b_row["rank"],
            f_row["rank"],
            now,
        ),
    )

    history_id = f"hist-{uuid4().hex[:10]}"
    conn.execute(
        """
        INSERT INTO review_history (
            id, review_id, applicant_id, applicant_name, event_type, actor,
            original_model_recommendation, reviewer_action, outcome_label,
            justification, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            history_id,
            review_id,
            applicant_id,
            applicant["name"],
            "REVIEW_REQUESTED",
            requested_by.strip(),
            b_row["recommendation"],
            None,
            "Added to human review queue",
            flag_reason,
            now,
        ),
    )

    review_row = conn.execute(
        "SELECT * FROM reviews WHERE id = ?", (review_id,)
    ).fetchone()
    history_row = conn.execute(
        "SELECT * FROM review_history WHERE id = ?", (history_id,)
    ).fetchone()

    return ReviewActionResponse(
        message=f"Review request created for {applicant['name']}.",
        review=_row_to_review(review_row, applicant["name"]),
        history_entry=_row_to_history(history_row),
    )


def submit_review_decision(
    conn: sqlite3.Connection,
    review_id: str,
    action: ReviewAction,
    justification: str,
    reviewer_name: str,
) -> ReviewActionResponse:
    """Record APPROVE, OVERRIDE, or RECONSIDER with audit history preservation."""
    review_row = conn.execute(
        "SELECT * FROM reviews WHERE id = ?", (review_id,)
    ).fetchone()
    if review_row is None:
        raise HTTPException(status_code=404, detail=f"Unknown review_id '{review_id}'.")

    if review_row["status"] == ReviewStatus.DECIDED.value:
        raise HTTPException(
            status_code=409,
            detail=(
                f"Review '{review_id}' has already been decided. "
                "Create a new review request or reset demo reviews."
            ),
        )

    applicant = fetch_applicant_by_id(conn, review_row["applicant_id"])
    applicant_name = applicant["name"] if applicant else review_row["applicant_id"]
    outcome_label = _compute_outcome_label(
        action, review_row["original_model_recommendation"]
    )
    now = utc_now_iso()

    conn.execute(
        """
        UPDATE reviews
        SET status = ?, reviewer_action = ?, outcome_label = ?,
            justification = ?, reviewer_name = ?, decided_at = ?
        WHERE id = ?
        """,
        (
            ReviewStatus.DECIDED.value,
            action.value,
            outcome_label,
            justification,
            reviewer_name,
            now,
            review_id,
        ),
    )

    history_id = f"hist-{uuid4().hex[:10]}"
    conn.execute(
        """
        INSERT INTO review_history (
            id, review_id, applicant_id, applicant_name, event_type, actor,
            original_model_recommendation, reviewer_action, outcome_label,
            justification, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            history_id,
            review_id,
            review_row["applicant_id"],
            applicant_name,
            "REVIEW_DECISION",
            reviewer_name,
            review_row["original_model_recommendation"],
            action.value,
            outcome_label,
            justification,
            now,
        ),
    )

    updated_review = conn.execute(
        "SELECT * FROM reviews WHERE id = ?", (review_id,)
    ).fetchone()
    history_row = conn.execute(
        "SELECT * FROM review_history WHERE id = ?", (history_id,)
    ).fetchone()

    return ReviewActionResponse(
        message=f"Recorded {action.value} decision for {applicant_name}.",
        review=_row_to_review(updated_review, applicant_name),
        history_entry=_row_to_history(history_row),
    )


def reset_reviews_demo(conn: sqlite3.Connection) -> ReviewResetResponse:
    """Reset persisted review queue and decision history back to initial demo state."""
    conn.execute("DELETE FROM reviews")
    conn.execute("DELETE FROM review_history")
    seed_initial_reviews(conn)
    return ReviewResetResponse(
        message="Human review queue and decision history reset to initial demo state.",
        state=get_reviews_state(conn),
    )
