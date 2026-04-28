"""
Validator — checks that the final TripPlan satisfies all constraints.

If validation fails it returns a structured report with reasons,
which the core planner uses to trigger a self-correction re-plan.
"""
from __future__ import annotations

from core.config import BUDGET_SAFETY_MARGIN
from core.models import TripPlan, ValidationResult
from utils.logger import get_logger

log = get_logger("validator")


def validate_plan(plan: TripPlan) -> ValidationResult:
    """
    Run all constraint checks on a TripPlan.
    Returns ValidationResult with passed=True only if all checks succeed.
    """
    failures: list[str] = []
    checks: dict[str, bool] = {}

    budget_limit = plan.budget_inr
    total = plan.total_cost

    # ── 1. Budget check ───────────────────────────────────────────────────────
    within_budget = total <= budget_limit * (1 + BUDGET_SAFETY_MARGIN)
    checks["within_budget"] = within_budget
    if not within_budget:
        failures.append(
            f"Total cost ₹{total:.0f} exceeds budget ₹{budget_limit:.0f} "
            f"(+{BUDGET_SAFETY_MARGIN*100:.0f}% margin = ₹{budget_limit*(1+BUDGET_SAFETY_MARGIN):.0f})"
        )

    # ── 2. Transport sanity ───────────────────────────────────────────────────
    has_transport = plan.chosen_transport is not None
    checks["transport_selected"] = has_transport
    if not has_transport:
        failures.append("No transport option was selected.")

    # ── 3. Hotel sanity ───────────────────────────────────────────────────────
    has_hotel = plan.chosen_hotel is not None
    checks["hotel_selected"] = has_hotel
    if not has_hotel:
        failures.append("No hotel option was selected.")

    # ── 4. Duration sanity (no zero-hour trip) ────────────────────────────────
    if has_transport:
        valid_duration = plan.chosen_transport.duration_hours > 0
        checks["valid_duration"] = valid_duration
        if not valid_duration:
            failures.append("Transport duration is 0 hours — invalid option.")

    # ── 5. Cost consistency ───────────────────────────────────────────────────
    if has_transport and has_hotel:
        expected_min = (
            plan.chosen_transport.price_inr
            + plan.chosen_hotel.price_per_night_inr * plan.nights
        )
        # Allow 10 % tolerance for taxes/fees the LLM might include
        cost_consistent = total >= expected_min * 0.9
        checks["cost_consistent"] = cost_consistent
        if not cost_consistent:
            failures.append(
                f"Reported total ₹{total:.0f} is inconsistently low vs "
                f"components ₹{expected_min:.0f}. Possible data error."
            )

    # ── 6. Positive nights ────────────────────────────────────────────────────
    valid_nights = plan.nights >= 1
    checks["valid_nights"] = valid_nights
    if not valid_nights:
        failures.append("Number of nights must be ≥ 1.")

    # ── 7. Non-empty route ────────────────────────────────────────────────────
    valid_route = (
        bool(plan.source_city.strip()) and
        bool(plan.destination_city.strip()) and
        plan.source_city.lower() != plan.destination_city.lower()
    )
    checks["valid_route"] = valid_route
    if not valid_route:
        failures.append(
            f"Invalid route: '{plan.source_city}' → '{plan.destination_city}'"
        )

    passed = len(failures) == 0

    if passed:
        log.info(f"[Validator] ✅ All checks passed. Total=₹{total:.0f} / Budget=₹{budget_limit:.0f}")
    else:
        log.warning(f"[Validator] ❌ {len(failures)} check(s) failed: {failures}")

    return ValidationResult(
        passed=passed,
        budget_used=total,
        budget_limit=budget_limit,
        constraint_checks=checks,
        failure_reasons=failures,
    )


def explain_failures(result: ValidationResult) -> str:
    """Human-readable failure summary for re-plan prompts."""
    if result.passed:
        return "All constraints satisfied."
    lines = ["Constraint failures detected:"]
    for i, reason in enumerate(result.failure_reasons, 1):
        lines.append(f"  {i}. {reason}")
    lines.append(
        f"\nRe-plan must keep total cost ≤ ₹{result.budget_limit:.0f}."
    )
    return "\n".join(lines)
