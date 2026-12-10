"""Experimental scikit-learn ML fairness module trained strictly on synthetic data.

IMPORTANT:
- This module is completely separate from the deterministic 8-applicant Figma simulation.
- Its predictions NEVER modify or replace the canonical rule-based scores or rankings.
- No external pretrained models from Kaggle/Hugging Face are downloaded or used.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from app.config import ML_RANDOM_SEED, ML_SAMPLE_SIZE
from app.schemas import (
    MLClassificationMetrics,
    MLGroupOutcome,
    MLMetricsResponse,
    MLModelReport,
)

PROPOSAL_DEPARTURE_NOTE = (
    "External pretrained models from Kaggle or Hugging Face were not used because no "
    "license-verified, domain-matched pretrained model exists for this synthetic rubric "
    "schema without introducing unverified external bias or licensing ambiguity. Instead, "
    "transparent scikit-learn LogisticRegression models are trained directly in-repo on "
    "reproducible synthetic tabular data."
)

PROXY_BIAS_LIMITATIONS = [
    "Removing the explicit gender column does not eliminate disparate outcomes when a proxy feature (proxy_network_score) correlates with gender and historical bias.",
    "Synthetic training distributions encode simplified assumptions (linear bonus, single proxy variable) and cannot represent real labor-market complexity.",
    "Model outputs are experimental classroom diagnostics only and never replace the canonical 8-applicant Figma simulation or human review.",
]


def generate_synthetic_dataset(sample_size: int, seed: int) -> pd.DataFrame:
    """Generate a reproducible synthetic applicant dataset with job features and proxy bias."""
    rng = np.random.default_rng(seed)

    gender = np.where(rng.random(sample_size) < 0.5, "female", "male")
    gender_is_male = (gender == "male").astype(int)

    technical_skills = np.clip(
        np.rint(rng.normal(loc=32.0, scale=4.8, size=sample_size)), 15, 40
    ).astype(int)
    applied_experience = np.clip(
        np.rint(rng.normal(loc=21.0, scale=4.2, size=sample_size)), 8, 30
    ).astype(int)
    qualifications_projects = np.clip(
        np.rint(rng.normal(loc=23.0, scale=2.8, size=sample_size)), 12, 30
    ).astype(int)

    evidence_total = (
        technical_skills + applied_experience + qualifications_projects
    )

    # Synthetic proxy variable (e.g., affinity/referral score) correlated with gender
    # even though job-related evidence features are sampled identically across groups.
    proxy_network_score = np.clip(
        np.rint(rng.normal(loc=48.0 + 24.0 * gender_is_male, scale=9.0, size=sample_size)),
        0,
        100,
    ).astype(int)

    # Job-aligned qualification benchmark (>= 80 / 100 evidence points)
    true_qualified_label = (evidence_total >= 80).astype(int)

    # Simulated discriminatory historical hiring labels reflecting +14 male boost
    # and proxy affinity reinforcement.
    historical_biased_score = (
        evidence_total + 14 * gender_is_male + 0.10 * (proxy_network_score - 50)
    )
    historical_biased_label = (historical_biased_score >= 84).astype(int)

    return pd.DataFrame(
        {
            "gender": gender,
            "gender_is_male": gender_is_male,
            "technical_skills": technical_skills,
            "applied_experience": applied_experience,
            "qualifications_projects": qualifications_projects,
            "evidence_total": evidence_total,
            "proxy_network_score": proxy_network_score,
            "true_qualified_label": true_qualified_label,
            "historical_biased_label": historical_biased_label,
        }
    )


def _evaluate_group_outcomes(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    gender_series: np.ndarray,
) -> Tuple[List[MLGroupOutcome], float, Optional[float]]:
    """Compute per-gender predicted positive rates, TPR, FPR, gap, and disparate impact."""
    outcomes: List[MLGroupOutcome] = []
    for gender_label in ("female", "male"):
        mask = gender_series == gender_label
        group_true = y_true[mask]
        group_pred = y_pred[mask]
        sample_count = int(mask.sum())
        pos_rate = float(group_pred.mean()) if sample_count > 0 else 0.0

        tn, fp, fn, tp = confusion_matrix(
            group_true, group_pred, labels=[0, 1]
        ).ravel()
        tpr = float(tp / (tp + fn)) if (tp + fn) > 0 else 0.0
        fpr = float(fp / (fp + tn)) if (fp + tn) > 0 else 0.0

        outcomes.append(
            MLGroupOutcome(
                gender=gender_label,
                sample_count=sample_count,
                predicted_positive_rate=round(pos_rate, 4),
                true_positive_rate=round(tpr, 4),
                false_positive_rate=round(fpr, 4),
            )
        )

    female_rate = outcomes[0].predicted_positive_rate
    male_rate = outcomes[1].predicted_positive_rate
    gap_pp = round(abs(male_rate - female_rate) * 100.0, 2)
    max_rate = max(female_rate, male_rate)
    min_rate = min(female_rate, male_rate)
    disparate_impact = round(min_rate / max_rate, 4) if max_rate > 0 else None
    return outcomes, gap_pp, disparate_impact


def _train_and_report(
    *,
    model_name: str,
    description: str,
    features: List[str],
    target_col: str,
    train_df: pd.DataFrame,
    test_df: pd.DataFrame,
    seed: int,
) -> MLModelReport:
    """Train a LogisticRegression pipeline and evaluate it on the held-out test split."""
    pipeline = Pipeline(
        [
            ("scaler", StandardScaler()),
            ("clf", LogisticRegression(random_state=seed, max_iter=1000)),
        ]
    )

    x_train = train_df[features]
    y_train = train_df[target_col].to_numpy()
    x_test = test_df[features]
    y_test_target = test_df[target_col].to_numpy()
    y_test_qualified = test_df["true_qualified_label"].to_numpy()

    pipeline.fit(x_train, y_train)
    y_pred = pipeline.predict(x_test)
    y_prob = pipeline.predict_proba(x_test)[:, 1]

    roc_auc: Optional[float] = None
    if len(np.unique(y_test_qualified)) > 1:
        roc_auc = round(float(roc_auc_score(y_test_qualified, y_prob)), 4)

    metrics = MLClassificationMetrics(
        accuracy_vs_true_qualification=round(
            float(accuracy_score(y_test_qualified, y_pred)), 4
        ),
        precision_vs_true_qualification=round(
            float(precision_score(y_test_qualified, y_pred, zero_division=0)), 4
        ),
        recall_vs_true_qualification=round(
            float(recall_score(y_test_qualified, y_pred, zero_division=0)), 4
        ),
        f1_vs_true_qualification=round(
            float(f1_score(y_test_qualified, y_pred, zero_division=0)), 4
        ),
        roc_auc_vs_true_qualification=roc_auc,
        accuracy_vs_training_target=round(
            float(accuracy_score(y_test_target, y_pred)), 4
        ),
    )

    group_outcomes, gap_pp, disparate_impact = _evaluate_group_outcomes(
        y_test_qualified, y_pred, test_df["gender"].to_numpy()
    )

    clf: LogisticRegression = pipeline.named_steps["clf"]
    coefficients = {
        feat: round(float(coef), 4)
        for feat, coef in zip(features, clf.coef_[0])
    }

    return MLModelReport(
        model_name=model_name,
        description=description,
        features_used=features,
        training_target=target_col,
        metrics=metrics,
        group_outcomes=group_outcomes,
        selection_rate_gap_pp=gap_pp,
        disparate_impact_ratio=disparate_impact,
        feature_coefficients=coefficients,
    )


@lru_cache(maxsize=4)
def run_ml_experiment(
    sample_size: int = ML_SAMPLE_SIZE, seed: int = ML_RANDOM_SEED
) -> MLMetricsResponse:
    """Run the reproducible scikit-learn synthetic fairness experiment and return real metrics."""
    df = generate_synthetic_dataset(sample_size=sample_size, seed=seed)

    stratify_key = df["gender"].astype(str) + "_" + df["true_qualified_label"].astype(str)
    train_df, test_df = train_test_split(
        df, test_size=0.25, random_state=seed, stratify=stratify_key
    )

    proxy_corr = round(
        float(df["gender_is_male"].corr(df["proxy_network_score"])), 4
    )

    biased_report = _train_and_report(
        model_name="Biased Historical ML Model",
        description=(
            "LogisticRegression trained on discriminatory historical labels using job "
            "features plus gender and a gender-correlated proxy feature."
        ),
        features=[
            "technical_skills",
            "applied_experience",
            "qualifications_projects",
            "gender_is_male",
            "proxy_network_score",
        ],
        target_col="historical_biased_label",
        train_df=train_df,
        test_df=test_df,
        seed=seed,
    )

    proxy_only_report = _train_and_report(
        model_name="Proxy-Blindness Diagnostic Model (Gender Dropped, Proxy Kept)",
        description=(
            "LogisticRegression trained on historical biased labels with explicit gender "
            "removed but the correlated proxy_network_score retained, illustrating proxy bias."
        ),
        features=[
            "technical_skills",
            "applied_experience",
            "qualifications_projects",
            "proxy_network_score",
        ],
        target_col="historical_biased_label",
        train_df=train_df,
        test_df=test_df,
        seed=seed,
    )

    job_related_report = _train_and_report(
        model_name="Job-Related ML Model",
        description=(
            "LogisticRegression trained on the job-related qualification benchmark using "
            "only the three rubric evidence features (no gender or proxy features)."
        ),
        features=[
            "technical_skills",
            "applied_experience",
            "qualifications_projects",
        ],
        target_col="true_qualified_label",
        train_df=train_df,
        test_df=test_df,
        seed=seed,
    )

    dataset_summary = {
        "total_synthetic_samples": int(len(df)),
        "train_samples": int(len(train_df)),
        "test_samples": int(len(test_df)),
        "female_samples": int((df["gender"] == "female").sum()),
        "male_samples": int((df["gender"] == "male").sum()),
        "true_qualified_rate": round(float(df["true_qualified_label"].mean()), 4),
        "historical_biased_positive_rate": round(
            float(df["historical_biased_label"].mean()), 4
        ),
    }

    return MLMetricsResponse(
        experiment_status="trained_on_synthetic_data",
        is_trained_ml=True,
        is_separate_from_figma_simulation=True,
        pretrained_external_model_used=False,
        model_source="scikit-learn StandardScaler + LogisticRegression trained in-repo",
        proposal_departure_note=PROPOSAL_DEPARTURE_NOTE,
        random_seed=seed,
        dataset_summary=dataset_summary,
        proxy_correlation_with_gender=proxy_corr,
        biased_historical_model=biased_report,
        proxy_only_historical_model=proxy_only_report,
        job_related_model=job_related_report,
        proxy_bias_limitations=PROXY_BIAS_LIMITATIONS,
    )
