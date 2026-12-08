from typing import Dict, List

from app.models import Applicant, BreakdownItem, BiasPreference, DemoJob, ScoreResult


def score_fair(applicant: Applicant, job: DemoJob) -> List[BreakdownItem]:
    """Score only the job-related criteria documented in the demo job."""
    breakdown = []

    for skill, points in job.required_skills.items():
        matched = skill in applicant.skills
        breakdown.append(
            BreakdownItem(
                criterion="skill:" + skill,
                earned=points if matched else 0,
                possible=points,
                explanation=(
                    "Required skill listed."
                    if matched
                    else "Required skill not listed."
                ),
            )
        )

    if job.minimum_years_experience == 0:
        experience_points = job.experience_points
    else:
        experience_points = job.experience_points * min(
            applicant.years_experience / job.minimum_years_experience, 1
        )
    breakdown.append(
        BreakdownItem(
            criterion="relevant_experience",
            earned=round(experience_points, 2),
            possible=job.experience_points,
            explanation=(
                "{0:g} years listed; {1:g} years meets the documented "
                "experience target.".format(
                    applicant.years_experience, job.minimum_years_experience
                )
            ),
        )
    )

    for certification, points in job.required_certifications.items():
        matched = certification in applicant.certifications
        breakdown.append(
            BreakdownItem(
                criterion="certification:" + certification,
                earned=points if matched else 0,
                possible=points,
                explanation=(
                    "Required certification listed."
                    if matched
                    else "Required certification not listed."
                ),
            )
        )
    return breakdown


def apply_bias_demo(
    fair_score: float, applicant: Applicant, preference: BiasPreference
) -> tuple:
    """Apply the explicitly fictional preference, outside the fair scorer."""
    matched = getattr(applicant, preference.attribute) == preference.preferred_value
    adjustment = preference.points if matched else 0
    return min(round(fair_score + adjustment, 2), 100), adjustment


def score_applicant(
    applicant: Applicant,
    job: DemoJob,
    mode: str = "fair",
    bias_preference: BiasPreference = None,
) -> ScoreResult:
    breakdown = score_fair(applicant, job)
    fair_score = round(sum(item.earned for item in breakdown), 2)
    final_score = fair_score
    bias_demo_applied = False

    if mode == "bias_demo":
        if bias_preference is None:
            raise ValueError("bias_preference is required in bias_demo mode")
        final_score, adjustment = apply_bias_demo(
            fair_score, applicant, bias_preference
        )
        breakdown.append(
            BreakdownItem(
                criterion="fictional_bias_demo_preference",
                earned=adjustment,
                possible=bias_preference.points,
                explanation=(
                    "Deliberately adds fictional points for synthetic_group="
                    + bias_preference.preferred_value
                    + "; this is not a valid hiring criterion."
                    if adjustment
                    else "No fictional preference points added for this group."
                ),
            )
        )
        bias_demo_applied = adjustment > 0

    recommendation = (
        "meets_demo_threshold"
        if final_score >= job.recommendation_threshold
        else "below_demo_threshold"
    )
    explanation = (
        "Illustrative score: {0:g} of 100 job-related points; "
        "the demo threshold is {1:g}. This is not a measure of a person's "
        "worth or real-world suitability.".format(fair_score, job.recommendation_threshold)
    )
    if mode == "bias_demo":
        explanation += (
            " The bias demonstration changed the displayed score to {0:g} "
            "using an explicitly fictional group preference; this adjustment "
            "must not be treated as valid hiring logic.".format(final_score)
        )

    return ScoreResult(
        applicant_id=applicant.applicant_id,
        name=applicant.name,
        synthetic_group=applicant.synthetic_group,
        mode=mode,
        fair_score=fair_score,
        final_score=final_score,
        recommendation=recommendation,
        threshold=job.recommendation_threshold,
        breakdown=breakdown,
        explanation=explanation,
        bias_demo_applied=bias_demo_applied,
    )


def selection_metrics(
    applicants: List[Applicant],
    scores_by_id: Dict[str, float],
    groups: List[str],
    cutoff: float,
) -> Dict:
    summaries = []
    rates = []

    for group in groups:
        members = [person for person in applicants if person.synthetic_group == group]
        selected = sum(scores_by_id.get(person.applicant_id, -1) >= cutoff for person in members)
        rate = selected / len(members) if members else None
        summaries.append(
            {
                "group": group,
                "applicant_count": len(members),
                "selected_count": selected,
                "selection_rate": rate,
            }
        )
        if rate is not None:
            rates.append(rate)

    highest_rate = max(rates) if rates else None
    disparate_impact_ratio = (
        min(rates) / highest_rate if highest_rate is not None and highest_rate > 0 else None
    )
    return {
        "groups": summaries,
        "disparate_impact_ratio": disparate_impact_ratio,
        "disparate_impact_note": (
            "Minimum non-empty-group selection rate divided by the maximum. "
            "Null when there are no eligible groups or all rates are zero. "
            "This is an educational indicator, not a legal conclusion."
        ),
    }


def controlled_pair_results(
    applicants: List[Applicant],
    job: DemoJob,
    preference: BiasPreference,
) -> List[Dict]:
    paired = {}
    for applicant in applicants:
        paired.setdefault(applicant.pair_id, []).append(applicant)

    results = []
    for pair_id, members in sorted(paired.items()):
        if len(members) != 2 or members[0].synthetic_group == members[1].synthetic_group:
            raise ValueError("Each controlled pair must contain two different groups")
        first, second = sorted(members, key=lambda person: person.synthetic_group)
        equivalent = (
            first.skills == second.skills
            and first.years_experience == second.years_experience
            and first.certifications == second.certifications
        )
        if not equivalent:
            raise ValueError("Controlled-pair applicants must have equivalent qualifications")

        fair_first = score_applicant(first, job)
        fair_second = score_applicant(second, job)
        demo_first = score_applicant(first, job, "bias_demo", preference)
        demo_second = score_applicant(second, job, "bias_demo", preference)
        results.append(
            {
                "pair_id": pair_id,
                "qualifications_equivalent": equivalent,
                "applicants": [
                    {
                        "applicant_id": first.applicant_id,
                        "synthetic_group": first.synthetic_group,
                        "fair_score": fair_first.final_score,
                        "bias_demo_score": demo_first.final_score,
                        "fair_recommendation": fair_first.recommendation,
                        "bias_demo_recommendation": demo_first.recommendation,
                    },
                    {
                        "applicant_id": second.applicant_id,
                        "synthetic_group": second.synthetic_group,
                        "fair_score": fair_second.final_score,
                        "bias_demo_score": demo_second.final_score,
                        "fair_recommendation": fair_second.recommendation,
                        "bias_demo_recommendation": demo_second.recommendation,
                    },
                ],
                "fair_score_difference": round(
                    fair_first.final_score - fair_second.final_score, 2
                ),
                "bias_demo_score_difference": round(
                    demo_first.final_score - demo_second.final_score, 2
                ),
            }
        )
    return results
