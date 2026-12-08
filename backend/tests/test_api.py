from fastapi.testclient import TestClient

from app.main import app, reviews
from app.scoring import score_applicant, selection_metrics
from app.data import load_demo_data
from app.models import BiasPreference

client = TestClient(app)
applicants, job = load_demo_data()


def test_fair_score_has_requirement_breakdown_and_excludes_group():
    person = applicants[0]
    result = score_applicant(person, job)
    changed_group = person.model_copy(update={"synthetic_group": "Unlisted Group"})
    changed_result = score_applicant(changed_group, job)

    assert result.final_score == 100
    assert result.fair_score == 100
    assert len(result.breakdown) == 7
    assert all(item.earned <= item.possible for item in result.breakdown)
    assert result.final_score == changed_result.final_score
    assert result.recommendation == "meets_demo_threshold"
    assert result.bias_demo_applied is False


def test_bias_demo_isolated_and_changes_only_the_configured_group():
    preference = BiasPreference(
        attribute="synthetic_group", preferred_value="Group A", points=20
    )
    group_a = score_applicant(applicants[2], job, "bias_demo", preference)
    group_b = score_applicant(applicants[3], job, "bias_demo", preference)
    fair = score_applicant(applicants[2], job)

    assert group_a.fair_score == group_b.fair_score == 65
    assert group_a.final_score == 85
    assert group_b.final_score == 65
    assert group_a.bias_demo_applied is True
    assert group_b.bias_demo_applied is False
    assert fair.final_score == 65
    assert group_a.breakdown[-1].criterion == "fictional_bias_demo_preference"


def test_fairness_metrics_handle_empty_groups_and_zero_rates():
    only_group_a = applicants[:1]
    metrics = selection_metrics(
        only_group_a,
        {"app-001": 10},
        ["Group A", "Group B", "Group C"],
        cutoff=60,
    )

    assert metrics["groups"][0]["selection_rate"] == 0
    assert metrics["groups"][1]["applicant_count"] == 0
    assert metrics["groups"][1]["selection_rate"] is None
    assert metrics["groups"][2]["selection_rate"] is None
    assert metrics["disparate_impact_ratio"] is None

    all_empty = selection_metrics([], {}, ["Group A", "Group B"], cutoff=60)
    assert all(group["selection_rate"] is None for group in all_empty["groups"])
    assert all_empty["disparate_impact_ratio"] is None

    one_group_unselected = selection_metrics(
        applicants[:2],
        {"app-001": 100, "app-002": 0},
        ["Group A", "Group B"],
        cutoff=60,
    )
    assert one_group_unselected["disparate_impact_ratio"] == 0


def test_health_and_demo_data_endpoints():
    assert client.get("/health").json() == {"status": "ok"}
    assert len(client.get("/applicants").json()) == 8
    assert client.get("/job").json()["title"] == "Fictional Junior Data Quality Analyst"


def test_fairness_comparison_includes_equivalent_controlled_pairs():
    response = client.post(
        "/fairness/compare",
        json={
            "bias_preference": {
                "attribute": "synthetic_group",
                "preferred_value": "Group A",
                "points": 20,
            }
        },
    )

    assert response.status_code == 200
    result = response.json()
    assert result["controlled_paired_test"]["pair_count"] == 4
    assert all(
        pair["qualifications_equivalent"]
        and pair["fair_score_difference"] == 0
        for pair in result["controlled_paired_test"]["results"]
    )
    assert result["metrics"]["fair"]["disparate_impact_ratio"] == 1
    assert result["metrics"]["bias_demo"]["disparate_impact_ratio"] < 1


def test_score_validation_and_unknown_applicants_return_helpful_errors():
    missing_preference = client.post("/score", json={"mode": "bias_demo"})
    fair_with_preference = client.post(
        "/score",
        json={
            "mode": "fair",
            "bias_preference": {
                "attribute": "synthetic_group",
                "preferred_value": "Group A",
                "points": 20,
            },
        },
    )
    unknown_applicant = client.post(
        "/score", json={"applicant_ids": ["unknown-applicant"]}
    )

    assert missing_preference.status_code == 422
    assert "bias_preference is required" in missing_preference.text
    assert fair_with_preference.status_code == 422
    assert "only allowed in bias_demo mode" in fair_with_preference.text
    assert unknown_applicant.status_code == 404
    assert "Unknown applicant_id" in unknown_applicant.text

    invalid_review = client.post(
        "/reviews", json={"applicant_id": "app-001", "decision": "hire"}
    )
    unknown_review_applicant = client.post(
        "/reviews", json={"applicant_id": "unknown", "decision": "advance"}
    )
    assert invalid_review.status_code == 422
    assert unknown_review_applicant.status_code == 404


def test_review_is_persisted_separately_from_recommendation():
    reviews.clear()
    before = client.post("/score", json={"applicant_ids": ["app-001"]}).json()
    response = client.post(
        "/reviews",
        json={
            "applicant_id": "app-001",
            "decision": "do_not_advance",
            "reason": "Classroom review example",
        },
    )
    retrieved = client.get("/reviews", params={"applicant_id": "app-001"})
    after = client.post("/score", json={"applicant_ids": ["app-001"]}).json()

    assert response.status_code == 201
    assert response.json()["reviewed_at"]
    assert retrieved.json() == [response.json()]
    assert before["results"][0]["recommendation"] == "meets_demo_threshold"
    assert after["results"][0]["recommendation"] == "meets_demo_threshold"
