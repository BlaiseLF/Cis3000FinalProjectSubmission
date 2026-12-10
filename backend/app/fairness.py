"""Dynamic gender fairness audit calculations for the FAIRS simulation."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from app.schemas import (
    FairnessAuditResponse,
    GenderGroupOutcome,
    ModeFairnessSummary,
    ScoringMode,
    ShortlistChange,
)
from app.scoring import DEFAULT_SHORTLIST_SIZE, build_dual_mode_index, rank_applicants

FAIRNESS_LIMITATIONS = [
    "This simulation evaluates only 8 synthetic candidates and cannot establish real-world fairness or legal compliance.",
    "Equal selection rates (0 percentage-point gap) in a small demo cohort do not prove an absence of algorithmic or proxy bias.",
    "Rubric weights and the top-4 cutoff are illustrative classroom choices, not a validated hiring standard.",
]


def _compute_mode_fairness(
    applicants: List[Dict[str, Any]],
    mode: ScoringMode,
    shortlist_size: int,
) -> ModeFairnessSummary:
    """Compute gender selection rates, absolute gap, and disparate-impact ratio from scored rows."""
    ranked = rank_applicants(applicants, mode, shortlist_size)
    shortlisted_ids = [row["applicant"]["id"] for row in ranked if row["shortlisted"]]

    groups_meta = [
        ("female", "Women"),
        ("male", "Men"),
    ]
    group_outcomes: List[GenderGroupOutcome] = []
    for gender_key, group_label in groups_meta:
        group_rows = [r for r in ranked if r["applicant"]["gender"] == gender_key]
        total_count = len(group_rows)
        selected_count = sum(1 for r in group_rows if r["shortlisted"])
        rate = (selected_count / total_count) if total_count > 0 else 0.0
        group_outcomes.append(
            GenderGroupOutcome(
                gender=gender_key,
                gender_group=group_label,
                selected_count=selected_count,
                total_count=total_count,
                selection_rate=round(rate, 4),
                selection_percentage=round(rate * 100.0, 2),
            )
        )

    female_outcome = group_outcomes[0]
    male_outcome = group_outcomes[1]

    absolute_gap_pp = round(
        abs(male_outcome.selection_percentage - female_outcome.selection_percentage), 2
    )
    rates = [g.selection_rate for g in group_outcomes if g.total_count > 0]
    max_rate = max(rates) if rates else 0.0
    min_rate = min(rates) if rates else 0.0
    disparate_impact: Optional[float] = (
        round(min_rate / max_rate, 4) if max_rate > 0 else None
    )

    return ModeFairnessSummary(
        mode=mode,
        mode_label="Biased Model" if mode == ScoringMode.BIASED else "Fairer Model",
        shortlist_size=shortlist_size,
        shortlisted_ids=shortlisted_ids,
        groups=group_outcomes,
        female_selection=female_outcome,
        male_selection=male_outcome,
        absolute_gap_pp=absolute_gap_pp,
        disparate_impact_ratio=disparate_impact,
    )


def build_fairness_audit_response(
    applicants: List[Dict[str, Any]],
    requisition_id: str,
    shortlist_size: int = DEFAULT_SHORTLIST_SIZE,
) -> FairnessAuditResponse:
    """Compute the full fairness audit comparing Biased and Fairer scoring modes."""
    biased_summary = _compute_mode_fairness(
        applicants, ScoringMode.BIASED, shortlist_size
    )
    fairer_summary = _compute_mode_fairness(
        applicants, ScoringMode.FAIRER, shortlist_size
    )

    dual_index = build_dual_mode_index(applicants, shortlist_size)
    added_in_fairer: List[ShortlistChange] = []
    removed_in_fairer: List[ShortlistChange] = []
    all_comparisons: List[ShortlistChange] = []

    for applicant in applicants:
        entry = dual_index[applicant["id"]]
        b_row = entry["biased"]
        f_row = entry["fairer"]
        b_short = b_row["shortlisted"]
        f_short = f_row["shortlisted"]

        if not b_short and f_short:
            change_type = "added_to_shortlist"
        elif b_short and not f_short:
            change_type = "removed_from_shortlist"
        elif b_short and f_short:
            change_type = "shortlisted_in_both"
        else:
            change_type = "not_shortlisted_in_either"

        change = ShortlistChange(
            id=applicant["id"],
            name=applicant["name"],
            gender=applicant["gender"],
            biased_rank=b_row["rank"],
            fairer_rank=f_row["rank"],
            rank_delta=b_row["rank"] - f_row["rank"],
            biased_score=b_row["breakdown"].final_score,
            fairer_score=f_row["breakdown"].final_score,
            change_type=change_type,
        )
        all_comparisons.append(change)
        if change_type == "added_to_shortlist":
            added_in_fairer.append(change)
        elif change_type == "removed_from_shortlist":
            removed_in_fairer.append(change)

    all_comparisons.sort(key=lambda c: c.fairer_rank)
    gap_reduction_pp = round(
        biased_summary.absolute_gap_pp - fairer_summary.absolute_gap_pp, 2
    )

    summary_text = (
        f"Biased Model selects {biased_summary.female_selection.selected_count}/"
        f"{biased_summary.female_selection.total_count} female "
        f"({biased_summary.female_selection.selection_percentage:g}%) and "
        f"{biased_summary.male_selection.selected_count}/"
        f"{biased_summary.male_selection.total_count} male "
        f"({biased_summary.male_selection.selection_percentage:g}%) applicants "
        f"({biased_summary.absolute_gap_pp:g} pp gap). Removing the unjustified +14 "
        f"bonus in Fairer Model shifts selection to "
        f"{fairer_summary.female_selection.selected_count}/"
        f"{fairer_summary.female_selection.total_count} female "
        f"({fairer_summary.female_selection.selection_percentage:g}%) and "
        f"{fairer_summary.male_selection.selected_count}/"
        f"{fairer_summary.male_selection.total_count} male "
        f"({fairer_summary.male_selection.selection_percentage:g}%), reducing the gap by "
        f"{gap_reduction_pp:g} percentage points."
    )

    return FairnessAuditResponse(
        requisition_id=requisition_id,
        total_applicants=len(applicants),
        shortlist_size=shortlist_size,
        biased=biased_summary,
        fairer=fairer_summary,
        gap_reduction_pp=gap_reduction_pp,
        shortlist_added_in_fairer=added_in_fairer,
        shortlist_removed_in_fairer=removed_in_fairer,
        all_rank_comparisons=all_comparisons,
        summary=summary_text,
        limitations=FAIRNESS_LIMITATIONS,
    )
