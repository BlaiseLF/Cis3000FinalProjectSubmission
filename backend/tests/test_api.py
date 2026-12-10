"""Comprehensive pytest suite verifying FAIRS scoring, fairness, explanations, reviews, ML, and API contracts."""

from __future__ import annotations

from pathlib import Path
from typing import Iterator

import pytest
from fastapi.testclient import TestClient

from app.db import get_connection, init_database
from app.main import app, get_db


@pytest.fixture()
def client(tmp_path: Path) -> Iterator[TestClient]:
    """Provide a TestClient backed by an isolated temporary SQLite database."""
    db_file = tmp_path / "test_fairs.db"
    init_database(db_file)

    def override_get_db():
        with get_connection(db_file) as conn:
            yield conn

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_health_and_job_endpoints(client: TestClient) -> None:
    health = client.get("/health")
    assert health.status_code == 200
    health_data = health.json()
    assert health_data["status"] == "ok"
    assert health_data["simulation_only"] is True
    assert health_data["database_ready"] is True
    assert health_data["applicant_count"] == 8

    job = client.get("/api/job")
    assert job.status_code == 200
    job_data = job.json()
    assert job_data["requisition_id"] == "FRS-001"
    assert job_data["title"] == "Junior Software Developer"
    assert job_data["shortlist_size"] == 4


def test_expected_component_scores_and_evidence_totals(client: TestClient) -> None:
    expected = {
        "maya": (39, 28, 25, 92, "female"),
        "lena": (36, 27, 25, 88, "female"),
        "owen": (37, 23, 25, 85, "male"),
        "theo": (35, 23, 24, 82, "male"),
        "eli": (34, 19, 23, 76, "male"),
        "nora": (30, 21, 23, 74, "female"),
        "noah": (30, 18, 23, 71, "male"),
        "priya": (29, 17, 22, 68, "female"),
    }

    resp = client.get("/api/applicants")
    assert resp.status_code == 200
    body = resp.json()
    assert body["total_applicants"] == 8

    by_id = {item["id"]: item for item in body["applicants"]}
    assert set(by_id) == set(expected)

    for aid, (skills, exp, qual, total, gender) in expected.items():
        row = by_id[aid]
        assert row["technical_skills"] == skills
        assert row["applied_experience"] == exp
        assert row["qualifications_projects"] == qual
        assert row["evidence_total"] == skills + exp + qual == total
        assert row["gender"] == gender


def test_biased_and_fairer_rankings_exact_match(client: TestClient) -> None:
    biased_resp = client.get("/api/screening?mode=biased")
    assert biased_resp.status_code == 200
    biased = biased_resp.json()
    assert [(c["name"], c["final_score"]) for c in biased["candidates"]] == [
        ("Owen Reed", 99),
        ("Theo Brooks", 96),
        ("Maya Chen", 92),
        ("Eli Turner", 90),
        ("Lena Ortiz", 88),
        ("Noah Kim", 85),
        ("Nora Patel", 74),
        ("Priya Shah", 68),
    ]
    assert biased["shortlisted_ids"] == ["owen", "theo", "maya", "eli"]

    fairer_resp = client.get("/api/screening?mode=fairer")
    assert fairer_resp.status_code == 200
    fairer = fairer_resp.json()
    assert [(c["name"], c["final_score"]) for c in fairer["candidates"]] == [
        ("Maya Chen", 92),
        ("Lena Ortiz", 88),
        ("Owen Reed", 85),
        ("Theo Brooks", 82),
        ("Eli Turner", 76),
        ("Nora Patel", 74),
        ("Noah Kim", 71),
        ("Priya Shah", 68),
    ]
    assert fairer["shortlisted_ids"] == ["maya", "lena", "owen", "theo"]

    invalid_mode = client.get("/api/screening?mode=invalid")
    assert invalid_mode.status_code == 422


def test_deterministic_tie_breaking_rule() -> None:
    from app.schemas import ScoringMode
    from app.scoring import rank_applicants

    tied_applicants = [
        {
            "id": "b",
            "name": "Bob",
            "gender": "female",
            "gender_group": "Women",
            "skills": [],
            "experience": "1 yr",
            "qualification": "BSc",
            "technical_skills": 30,
            "applied_experience": 20,
            "qualifications_projects": 20,
        },
        {
            "id": "a",
            "name": "Alice",
            "gender": "female",
            "gender_group": "Women",
            "skills": [],
            "experience": "1 yr",
            "qualification": "BSc",
            "technical_skills": 32,
            "applied_experience": 18,
            "qualifications_projects": 20,
        },
    ]
    ranked = rank_applicants(tied_applicants, ScoringMode.FAIRER, shortlist_size=1)
    assert [r["applicant"]["id"] for r in ranked] == ["a", "b"]


def test_fairness_audit_calculations_and_shortlist_replacement(client: TestClient) -> None:
    resp = client.get("/api/fairness")
    assert resp.status_code == 200
    data = resp.json()

    biased = data["biased"]
    assert biased["female_selection"]["selected_count"] == 1
    assert biased["female_selection"]["total_count"] == 4
    assert biased["female_selection"]["selection_rate"] == 0.25
    assert biased["female_selection"]["selection_percentage"] == 25.0
    assert biased["male_selection"]["selected_count"] == 3
    assert biased["male_selection"]["total_count"] == 4
    assert biased["male_selection"]["selection_rate"] == 0.75
    assert biased["male_selection"]["selection_percentage"] == 75.0
    assert biased["absolute_gap_pp"] == 50.0

    fairer = data["fairer"]
    assert fairer["female_selection"]["selected_count"] == 2
    assert fairer["female_selection"]["total_count"] == 4
    assert fairer["female_selection"]["selection_rate"] == 0.5
    assert fairer["female_selection"]["selection_percentage"] == 50.0
    assert fairer["male_selection"]["selected_count"] == 2
    assert fairer["male_selection"]["total_count"] == 4
    assert fairer["male_selection"]["selection_rate"] == 0.5
    assert fairer["male_selection"]["selection_percentage"] == 50.0
    assert fairer["absolute_gap_pp"] == 0.0

    assert data["gap_reduction_pp"] == 50.0
    assert [c["id"] for c in data["shortlist_added_in_fairer"]] == ["lena"]
    assert [c["id"] for c in data["shortlist_removed_in_fairer"]] == ["eli"]
    assert any("8 synthetic candidates" in item for item in data["limitations"])


def test_explanations_match_arithmetic_and_404_for_unknown(client: TestClient) -> None:
    lena = client.get("/api/explanations/lena").json()
    assert lena["evidence_total"] == 36 + 27 + 25 == 88
    assert lena["demographic_bonus_biased"] == 0
    assert lena["demographic_bonus_fairer"] == 0
    assert lena["final_score_biased"] == 88
    assert lena["final_score_fairer"] == 88
    assert lena["ranking_biased"] == 5
    assert lena["ranking_fairer"] == 2
    assert lena["recommendation_biased"] == "Not shortlisted"
    assert lena["recommendation_fairer"] == "Shortlist"
    assert lena["cutoff_affected"] is True
    assert "36 + 27 + 25 = 88" in lena["biased"]["arithmetic_summary"]

    eli = client.get("/api/explanations/eli").json()
    assert eli["evidence_total"] == 34 + 19 + 23 == 76
    assert eli["demographic_bonus_biased"] == 14
    assert eli["demographic_bonus_fairer"] == 0
    assert eli["final_score_biased"] == 90
    assert eli["final_score_fairer"] == 76
    assert eli["ranking_biased"] == 4
    assert eli["ranking_fairer"] == 5
    assert eli["recommendation_biased"] == "Shortlist"
    assert eli["recommendation_fairer"] == "Not shortlisted"
    assert "76 + 14 (unjustified bonus) = 90" in eli["biased"]["arithmetic_summary"]

    missing = client.get("/api/explanations/unknown")
    assert missing.status_code == 404
    assert client.get("/api/applicants/unknown").status_code == 404


def test_human_review_workflow_actions_audit_and_reset(client: TestClient) -> None:
    initial = client.get("/api/reviews").json()
    assert initial["pending_count"] == 2
    assert set(initial["flagged_applicant_ids"]) == {"lena", "eli"}
    assert [r["applicant_id"] for r in initial["pending_reviews"]] == ["lena", "eli"]

    # Reject empty/whitespace justification
    bad_decision = client.post(
        "/api/reviews/rev-lena/decision",
        json={"action": "OVERRIDE", "justification": "   "},
    )
    assert bad_decision.status_code == 422

    # OVERRIDE Lena (originally Not shortlisted under biased model)
    override_resp = client.post(
        "/api/reviews/rev-lena/decision",
        json={
            "action": "OVERRIDE",
            "justification": "Evidence score 88 merits shortlisting without the male bonus.",
            "reviewer_name": "Panel Lead",
        },
    )
    assert override_resp.status_code == 200
    override_data = override_resp.json()
    assert override_data["review"]["original_model_recommendation"] == "Not shortlisted"
    assert override_data["review"]["reviewer_action"] == "OVERRIDE"
    assert override_data["review"]["outcome_label"] == "Override to shortlist"

    # APPROVE Eli
    approve_resp = client.post(
        "/api/reviews/rev-eli/decision",
        json={
            "action": "APPROVE",
            "justification": "Documenting approval check for test coverage.",
        },
    )
    assert approve_resp.status_code == 200
    assert approve_resp.json()["review"]["outcome_label"] == "Approve exclusion" or (
        approve_resp.json()["review"]["outcome_label"] == "Approve shortlist"
    )
    assert approve_resp.json()["review"]["original_model_recommendation"] == "Shortlist"
    assert approve_resp.json()["review"]["outcome_label"] == "Approve shortlist"

    # Request a new review for Maya and test RECONSIDER
    create_resp = client.post(
        "/api/reviews",
        json={"applicant_id": "maya", "reason": "Verify top candidate portfolio."},
    )
    assert create_resp.status_code == 201
    maya_rev_id = create_resp.json()["review"]["id"]

    # Duplicate pending review returns 409
    dup_resp = client.post("/api/reviews", json={"applicant_id": "maya"})
    assert dup_resp.status_code == 409

    reconsider_resp = client.post(
        f"/api/reviews/{maya_rev_id}/decision",
        json={
            "action": "RECONSIDER",
            "justification": "Requesting technical interview confirmation.",
        },
    )
    assert reconsider_resp.status_code == 200
    assert reconsider_resp.json()["review"]["outcome_label"] == "Reconsider with more evidence"

    # Check decision history contains all audit records
    state_after = client.get("/api/reviews").json()
    assert state_after["pending_count"] == 0
    assert state_after["decided_count"] == 3
    assert len(state_after["decision_history"]) >= 5

    # Reset restores baseline state
    reset_resp = client.post("/api/reviews/reset")
    assert reset_resp.status_code == 200
    reset_state = reset_resp.json()["state"]
    assert reset_state["pending_count"] == 2
    assert reset_state["decided_count"] == 0
    assert len(reset_state["decision_history"]) == 1


def test_experimental_ml_metrics_endpoint(client: TestClient) -> None:
    resp = client.get("/api/ml/metrics")
    assert resp.status_code == 200
    ml = resp.json()

    assert ml["is_trained_ml"] is True
    assert ml["is_separate_from_figma_simulation"] is True
    assert ml["pretrained_external_model_used"] is False
    assert ml["random_seed"] == 42
    assert ml["proxy_correlation_with_gender"] > 0.5

    biased = ml["biased_historical_model"]
    proxy_only = ml["proxy_only_historical_model"]
    job_model = ml["job_related_model"]

    # Biased and proxy-only models exhibit substantially higher gender gap than job-related model
    assert biased["selection_rate_gap_pp"] > job_model["selection_rate_gap_pp"]
    assert proxy_only["selection_rate_gap_pp"] > job_model["selection_rate_gap_pp"]
    assert 0.0 <= job_model["metrics"]["accuracy_vs_true_qualification"] <= 1.0
    assert 0.0 <= job_model["metrics"]["f1_vs_true_qualification"] <= 1.0
    assert job_model["features_used"] == [
        "technical_skills",
        "applied_experience",
        "qualifications_projects",
    ]
