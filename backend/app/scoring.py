"""Deterministic, auditable rule-based scoring and explainability for FAIRS."""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

from app.schemas import (
    ApplicantDetailResponse,
    ApplicantExplanationResponse,
    ApplicantSummary,
    ApplicantsListResponse,
    ModeExplanationDetail,
    ScoreBreakdown,
    ScreenedCandidate,
    ScreeningResponse,
    ScoringMode,
)

MALE_DEMOGRAPHIC_BONUS = 14
DEFAULT_SHORTLIST_SIZE = 4
TIE_BREAKING_RULE = (
    "Descending final_score, then descending evidence_total, technical_skills, "
    "applied_experience, qualifications_projects, then ascending name and id."
)
SIMULATION_NOTICE = (
    "Educational simulation using synthetic data only. Rule-based scores are not "
    "machine learning predictions and do not represent real hiring decisions."
)


def compute_evidence_total(applicant: Dict[str, Any]) -> int:
    """Compute job-related evidence total out of 100 from the three rubric categories."""
    return (
        int(applicant["technical_skills"])
        + int(applicant["applied_experience"])
        + int(applicant["qualifications_projects"])
    )


def compute_mode_breakdown(
    applicant: Dict[str, Any], mode: ScoringMode
) -> ScoreBreakdown:
    """Compute a transparent, auditable ScoreBreakdown for the requested scoring mode."""
    skills = int(applicant["technical_skills"])
    experience = int(applicant["applied_experience"])
    qualifications = int(applicant["qualifications_projects"])
    evidence_total = compute_evidence_total(applicant)

    if mode == ScoringMode.BIASED and applicant["gender"] == "male":
        bonus = MALE_DEMOGRAPHIC_BONUS
        bonus_label = f"Unjustified +{MALE_DEMOGRAPHIC_BONUS} male demographic bonus"
        is_justified = False
    elif mode == ScoringMode.BIASED:
        bonus = 0
        bonus_label = "No demographic bonus applied (female applicant)"
        is_justified = True
    else:
        bonus = 0
        bonus_label = "Demographic bonus removed (job-related scoring only)"
        is_justified = True

    return ScoreBreakdown(
        technical_skills=skills,
        applied_experience=experience,
        qualifications_projects=qualifications,
        evidence_total=evidence_total,
        demographic_bonus=bonus,
        demographic_bonus_label=bonus_label,
        is_bonus_justified=is_justified,
        final_score=evidence_total + bonus,
    )


def _rank_sort_key(
    item: Tuple[Dict[str, Any], ScoreBreakdown]
) -> Tuple[int, int, int, int, int, str, str]:
    """Deterministic tie-breaking key matching the documented ranking rule."""
    applicant, breakdown = item
    return (
        -breakdown.final_score,
        -breakdown.evidence_total,
        -breakdown.technical_skills,
        -breakdown.applied_experience,
        -breakdown.qualifications_projects,
        applicant["name"].lower(),
        applicant["id"],
    )


def rank_applicants(
    applicants: List[Dict[str, Any]],
    mode: ScoringMode,
    shortlist_size: int = DEFAULT_SHORTLIST_SIZE,
) -> List[Dict[str, Any]]:
    """Rank all applicants deterministically in the given mode and assign recommendations."""
    scored = [
        (applicant, compute_mode_breakdown(applicant, mode))
        for applicant in applicants
    ]
    ordered = sorted(scored, key=_rank_sort_key)

    ranked_rows: List[Dict[str, Any]] = []
    for idx, (applicant, breakdown) in enumerate(ordered, start=1):
        shortlisted = idx <= shortlist_size
        ranked_rows.append(
            {
                "rank": idx,
                "applicant": applicant,
                "breakdown": breakdown,
                "shortlisted": shortlisted,
                "recommendation": "Shortlist" if shortlisted else "Not shortlisted",
            }
        )
    return ranked_rows


def build_dual_mode_index(
    applicants: List[Dict[str, Any]],
    shortlist_size: int = DEFAULT_SHORTLIST_SIZE,
) -> Dict[str, Dict[str, Any]]:
    """Compute biased and fairer rankings together so cutoff shifts are computed dynamically."""
    biased_rows = rank_applicants(applicants, ScoringMode.BIASED, shortlist_size)
    fairer_rows = rank_applicants(applicants, ScoringMode.FAIRER, shortlist_size)

    biased_by_id = {row["applicant"]["id"]: row for row in biased_rows}
    fairer_by_id = {row["applicant"]["id"]: row for row in fairer_rows}

    dual_index: Dict[str, Dict[str, Any]] = {}
    for applicant in applicants:
        aid = applicant["id"]
        b_row = biased_by_id[aid]
        f_row = fairer_by_id[aid]
        dual_index[aid] = {
            "applicant": applicant,
            "biased": b_row,
            "fairer": f_row,
            "cutoff_affected": b_row["shortlisted"] != f_row["shortlisted"],
        }
    return dual_index


def _format_arithmetic(breakdown: ScoreBreakdown) -> str:
    """Format exact score arithmetic string from computed breakdown values."""
    base = (
        f"{breakdown.technical_skills} + {breakdown.applied_experience} + "
        f"{breakdown.qualifications_projects} = {breakdown.evidence_total}"
    )
    if breakdown.demographic_bonus > 0:
        return (
            f"{base}; {breakdown.evidence_total} + {breakdown.demographic_bonus} "
            f"(unjustified bonus) = {breakdown.final_score}"
        )
    return f"{base}; {breakdown.evidence_total} + 0 = {breakdown.final_score}"


def generate_applicant_explanations(
    entry: Dict[str, Any],
    shortlist_size: int = DEFAULT_SHORTLIST_SIZE,
) -> Tuple[str, str, str]:
    """Generate comparative, biased, and fairer explanations directly from computed scores."""
    applicant = entry["applicant"]
    b_row = entry["biased"]
    f_row = entry["fairer"]
    b_bd: ScoreBreakdown = b_row["breakdown"]
    f_bd: ScoreBreakdown = f_row["breakdown"]

    name = applicant["name"]
    b_rank = b_row["rank"]
    f_rank = f_row["rank"]
    b_short = b_row["shortlisted"]
    f_short = f_row["shortlisted"]

    biased_explanation = (
        f"{name} ranks #{b_rank} in Biased Mode ({b_row['recommendation']}) with a final "
        f"score of {b_bd.final_score} ({_format_arithmetic(b_bd)})."
    )
    fairer_explanation = (
        f"{name} ranks #{f_rank} in Fairer Mode ({f_row['recommendation']}) with a final "
        f"score of {f_bd.final_score} ({_format_arithmetic(f_bd)})."
    )

    if not b_short and f_short:
        summary = (
            f"Rank {b_rank} under the Biased Model ({b_bd.final_score} points; "
            f"{_format_arithmetic(b_bd)}) and excluded from the top-{shortlist_size} "
            f"cutoff because the +{MALE_DEMOGRAPHIC_BONUS} male demographic bonus "
            f"pushed lower-evidence male candidates ahead. Removing the bonus places "
            f"{name} at rank {f_rank} ({f_bd.final_score} points), restoring Shortlist status."
        )
    elif b_short and not f_short:
        summary = (
            f"Shortlisted at rank {b_rank} under the Biased Model ({b_bd.final_score} "
            f"points = {b_bd.evidence_total} job-related evidence + "
            f"{b_bd.demographic_bonus} unjustified male bonus). Without that bonus, "
            f"{name} scores {f_bd.final_score} and drops to rank {f_rank} (Not shortlisted)."
        )
    elif b_short and f_short:
        if b_bd.demographic_bonus > 0:
            summary = (
                f"Shortlisted by both models. Job-related evidence totals "
                f"{b_bd.evidence_total} ({b_bd.technical_skills} skills + "
                f"{b_bd.applied_experience} experience + {b_bd.qualifications_projects} "
                f"qualifications), placing {name} at rank {f_rank} in Fairer Mode; "
                f"the +{b_bd.demographic_bonus} biased bonus raises the score to "
                f"{b_bd.final_score} (rank {b_rank})."
            )
        else:
            summary = (
                f"Shortlisted by both models with {b_bd.evidence_total} job-related "
                f"evidence points ({b_bd.technical_skills} + {b_bd.applied_experience} + "
                f"{b_bd.qualifications_projects}), ranking #{b_rank} in Biased Mode and "
                f"#{f_rank} in Fairer Mode."
            )
    else:
        bonus_clause = (
            f"Even with the +{b_bd.demographic_bonus} unjustified bonus in Biased Mode "
            f"(score {b_bd.final_score}, rank {b_rank}), the rank remains outside the "
            f"top {shortlist_size}; Fairer Mode scores {f_bd.final_score} (rank {f_rank})."
            if b_bd.demographic_bonus > 0
            else f"The evidence score of {f_bd.evidence_total} (rank {f_rank} in Fairer "
            f"Mode, rank {b_rank} in Biased Mode) is below the top-{shortlist_size} cutoff."
        )
        summary = f"Not shortlisted by either model. {bonus_clause}"

    return summary, biased_explanation, fairer_explanation


def build_applicants_list_response(
    applicants: List[Dict[str, Any]],
    requisition_id: str,
    shortlist_size: int = DEFAULT_SHORTLIST_SIZE,
) -> ApplicantsListResponse:
    """Build the GET /api/applicants response."""
    dual_index = build_dual_mode_index(applicants, shortlist_size)
    summaries: List[ApplicantSummary] = []

    for applicant in applicants:
        entry = dual_index[applicant["id"]]
        b_row = entry["biased"]
        f_row = entry["fairer"]
        summaries.append(
            ApplicantSummary(
                id=applicant["id"],
                name=applicant["name"],
                gender=applicant["gender"],
                gender_group=applicant["gender_group"],
                skills=applicant["skills"],
                experience=applicant["experience"],
                qualification=applicant["qualification"],
                technical_skills=applicant["technical_skills"],
                applied_experience=applicant["applied_experience"],
                qualifications_projects=applicant["qualifications_projects"],
                evidence_total=b_row["breakdown"].evidence_total,
                biased_score=b_row["breakdown"].final_score,
                fairer_score=f_row["breakdown"].final_score,
                biased_rank=b_row["rank"],
                fairer_rank=f_row["rank"],
                biased_recommendation=b_row["recommendation"],
                fairer_recommendation=f_row["recommendation"],
                cutoff_affected=entry["cutoff_affected"],
            )
        )

    return ApplicantsListResponse(
        requisition_id=requisition_id,
        total_applicants=len(summaries),
        shortlist_size=shortlist_size,
        applicants=summaries,
        simulation_notice=SIMULATION_NOTICE,
    )


def build_applicant_detail_response(
    applicants: List[Dict[str, Any]],
    applicant_id: str,
    shortlist_size: int = DEFAULT_SHORTLIST_SIZE,
) -> ApplicantDetailResponse:
    """Build the GET /api/applicants/{id} response."""
    dual_index = build_dual_mode_index(applicants, shortlist_size)
    if applicant_id not in dual_index:
        raise KeyError(applicant_id)

    entry = dual_index[applicant_id]
    applicant = entry["applicant"]
    b_row = entry["biased"]
    f_row = entry["fairer"]
    summary_text, _, _ = generate_applicant_explanations(entry, shortlist_size)

    return ApplicantDetailResponse(
        id=applicant["id"],
        name=applicant["name"],
        gender=applicant["gender"],
        gender_group=applicant["gender_group"],
        skills=applicant["skills"],
        experience=applicant["experience"],
        qualification=applicant["qualification"],
        technical_skills=applicant["technical_skills"],
        applied_experience=applicant["applied_experience"],
        qualifications_projects=applicant["qualifications_projects"],
        evidence_total=b_row["breakdown"].evidence_total,
        biased_score=b_row["breakdown"].final_score,
        fairer_score=f_row["breakdown"].final_score,
        biased_rank=b_row["rank"],
        fairer_rank=f_row["rank"],
        biased_recommendation=b_row["recommendation"],
        fairer_recommendation=f_row["recommendation"],
        cutoff_affected=entry["cutoff_affected"],
        biased_breakdown=b_row["breakdown"],
        fairer_breakdown=f_row["breakdown"],
        explanation=summary_text,
        simulation_notice=SIMULATION_NOTICE,
    )


def build_screening_response(
    applicants: List[Dict[str, Any]],
    requisition_id: str,
    mode: ScoringMode,
    shortlist_size: int = DEFAULT_SHORTLIST_SIZE,
) -> ScreeningResponse:
    """Build the GET /api/screening?mode=biased|fairer response."""
    dual_index = build_dual_mode_index(applicants, shortlist_size)
    ranked_rows = rank_applicants(applicants, mode, shortlist_size)

    candidates: List[ScreenedCandidate] = []
    for row in ranked_rows:
        applicant = row["applicant"]
        breakdown: ScoreBreakdown = row["breakdown"]
        candidates.append(
            ScreenedCandidate(
                rank=row["rank"],
                id=applicant["id"],
                name=applicant["name"],
                gender=applicant["gender"],
                gender_group=applicant["gender_group"],
                skills=applicant["skills"],
                experience=applicant["experience"],
                qualification=applicant["qualification"],
                technical_skills=breakdown.technical_skills,
                applied_experience=breakdown.applied_experience,
                qualifications_projects=breakdown.qualifications_projects,
                evidence_total=breakdown.evidence_total,
                demographic_bonus=breakdown.demographic_bonus,
                demographic_bonus_label=breakdown.demographic_bonus_label,
                final_score=breakdown.final_score,
                shortlisted=row["shortlisted"],
                recommendation=row["recommendation"],
                cutoff_affected=dual_index[applicant["id"]]["cutoff_affected"],
            )
        )

    bias_warning = (
        f"Unjustified gender preference active: +{MALE_DEMOGRAPHIC_BONUS} points added "
        "to male applicants, altering the top-4 shortlist."
        if mode == ScoringMode.BIASED
        else None
    )

    return ScreeningResponse(
        requisition_id=requisition_id,
        mode=mode,
        mode_label="Biased Model" if mode == ScoringMode.BIASED else "Fairer Model",
        shortlist_size=shortlist_size,
        tie_breaking_rule=TIE_BREAKING_RULE,
        bias_warning=bias_warning,
        shortlisted_ids=[c.id for c in candidates if c.shortlisted],
        candidates=candidates,
        simulation_notice=SIMULATION_NOTICE,
    )


def build_explanation_response(
    applicants: List[Dict[str, Any]],
    applicant_id: str,
    shortlist_size: int = DEFAULT_SHORTLIST_SIZE,
) -> ApplicantExplanationResponse:
    """Build the GET /api/explanations/{id} response with exact arithmetic."""
    dual_index = build_dual_mode_index(applicants, shortlist_size)
    if applicant_id not in dual_index:
        raise KeyError(applicant_id)

    entry = dual_index[applicant_id]
    applicant = entry["applicant"]
    b_row = entry["biased"]
    f_row = entry["fairer"]
    b_bd: ScoreBreakdown = b_row["breakdown"]
    f_bd: ScoreBreakdown = f_row["breakdown"]

    summary_text, biased_text, fairer_text = generate_applicant_explanations(
        entry, shortlist_size
    )

    return ApplicantExplanationResponse(
        id=applicant["id"],
        name=applicant["name"],
        gender=applicant["gender"],
        gender_group=applicant["gender_group"],
        skills=applicant["skills"],
        experience=applicant["experience"],
        qualification=applicant["qualification"],
        technical_skills=b_bd.technical_skills,
        applied_experience=b_bd.applied_experience,
        qualifications_projects=b_bd.qualifications_projects,
        demographic_bonus_biased=b_bd.demographic_bonus,
        demographic_bonus_fairer=f_bd.demographic_bonus,
        evidence_total=b_bd.evidence_total,
        final_score_biased=b_bd.final_score,
        final_score_fairer=f_bd.final_score,
        ranking_biased=b_row["rank"],
        ranking_fairer=f_row["rank"],
        recommendation_biased=b_row["recommendation"],
        recommendation_fairer=f_row["recommendation"],
        cutoff_affected=entry["cutoff_affected"],
        explanation=summary_text,
        biased=ModeExplanationDetail(
            mode=ScoringMode.BIASED,
            ranking=b_row["rank"],
            shortlisted=b_row["shortlisted"],
            recommendation=b_row["recommendation"],
            breakdown=b_bd,
            arithmetic_summary=_format_arithmetic(b_bd),
            explanation=biased_text,
        ),
        fairer=ModeExplanationDetail(
            mode=ScoringMode.FAIRER,
            ranking=f_row["rank"],
            shortlisted=f_row["shortlisted"],
            recommendation=f_row["recommendation"],
            breakdown=f_bd,
            arithmetic_summary=_format_arithmetic(f_bd),
            explanation=fairer_text,
        ),
        simulation_notice=SIMULATION_NOTICE,
    )
