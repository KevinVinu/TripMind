"""
Core Planner — the top-level orchestrator.

Flow:
  Input → scrape data → [Budget|Time|Comfort] agents propose in parallel
       → Manager Agent decides → Validator checks
       → if failed → self-correction re-plan (up to MAX_REPLAN_ATTEMPTS)
       → return final TripPlan
"""
from __future__ import annotations

import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List

from core.config import MAX_REPLAN_ATTEMPTS
from core.models import (
    AgentProposal, Preference, ScrapedData, TripPlan, TripRequest
)
from core.validator import validate_plan, explain_failures
from agents.budget_agent import BudgetAgent
from agents.time_agent import TimeAgent
from agents.comfort_agent import ComfortAgent
from agents.manager_agent import ManagerAgent
from tools.scraper import scrape_travel_data
from utils.logger import get_logger

log = get_logger("planner")

# Agent singletons — instantiated once, reused across requests
_budget_agent = BudgetAgent()
_time_agent = TimeAgent()
_comfort_agent = ComfortAgent()
_manager_agent = ManagerAgent()


def _run_agent_proposals(
    data: ScrapedData,
    budget: float,
    nights: int,
    preference: Preference,
) -> List[AgentProposal]:
    """
    Run all three specialist agents concurrently.
    Each agent is independent — different system prompts, different logic.
    Falls back gracefully if any individual agent errors.
    """
    proposals: List[AgentProposal] = []

    def safe_propose(agent, data, budget, nights, preference):
        try:
            return agent.propose(data, budget, nights, preference)
        except Exception as exc:
            log.error(f"[planner] Agent {agent.name} crashed: {exc}")
            return None

    with ThreadPoolExecutor(max_workers=3, thread_name_prefix="agent") as pool:
        futures = {
            pool.submit(safe_propose, _budget_agent, data, budget, nights, preference): "budget",
            pool.submit(safe_propose, _time_agent, data, budget, nights, preference): "time",
            pool.submit(safe_propose, _comfort_agent, data, budget, nights, preference): "comfort",
        }
        for future in as_completed(futures):
            result = future.result()
            if result is not None:
                proposals.append(result)
                log.info(f"[planner] Received proposal from {result.agent_name}")

    if not proposals:
        raise RuntimeError("All agents failed to produce proposals — cannot plan trip.")

    return proposals


def _adjust_budget_constraint(
    data: ScrapedData,
    budget: float,
    nights: int,
    preference: Preference,
    failure_explanation: str,
    attempt: int,
) -> tuple[ScrapedData, float]:
    """
    Self-correction strategy: progressively tighten the search space
    so cheaper options are forced on subsequent re-plan attempts.
    """
    log.info(f"[planner] Self-correction attempt {attempt} …")
    log.info(f"[planner] Failure reason: {failure_explanation}")

    # Strategy 1: reduce effective budget by 10% per attempt to force cheaper picks
    corrected_budget = budget * (1 - 0.10 * attempt)

    # Strategy 2: filter out options that are individually over budget
    max_transport_budget = corrected_budget * 0.6
    max_hotel_budget = (corrected_budget * 0.4) / max(nights, 1)

    affordable_transport = [
        t for t in data.transport_options if t.price_inr <= max_transport_budget
    ]
    affordable_hotels = [
        h for h in data.hotel_options if h.price_per_night_inr <= max_hotel_budget
    ]

    # Always keep at least 1 option (the cheapest) so system never gets stuck
    if not affordable_transport:
        affordable_transport = sorted(data.transport_options, key=lambda t: t.price_inr)[:1]
        log.warning("[planner] No transport within corrected budget — using absolute cheapest.")
    if not affordable_hotels:
        affordable_hotels = sorted(data.hotel_options, key=lambda h: h.price_per_night_inr)[:1]
        log.warning("[planner] No hotel within corrected budget — using absolute cheapest.")

    corrected_data = ScrapedData(
        source_city=data.source_city,
        destination_city=data.destination_city,
        transport_options=affordable_transport,
        hotel_options=affordable_hotels,
        scrape_success=data.scrape_success,
        fallback_used=data.fallback_used,
    )

    log.info(
        f"[planner] Corrected data: {len(affordable_transport)} transport(s), "
        f"{len(affordable_hotels)} hotel(s), effective budget=₹{corrected_budget:.0f}"
    )
    return corrected_data, corrected_budget


def plan_trip(request: TripRequest) -> TripPlan:
    """
    Main entry point. Orchestrates scraping → agents → manager → validation → re-plan loop.
    """
    request_id = str(uuid.uuid4())
    log.info(
        f"[planner] ══ New request {request_id[:8]} ══ "
        f"{request.source_city} → {request.destination_city} | "
        f"₹{request.budget_inr:.0f} | {request.preference.value} | {request.nights}n"
    )

    # ── Step 1: Scrape live data (with fallback) ──────────────────────────────
    log.info("[planner] Step 1: Scraping travel data …")
    data = scrape_travel_data(request.source_city, request.destination_city)
    log.info(
        f"[planner] Data ready: {len(data.transport_options)} transport option(s), "
        f"{len(data.hotel_options)} hotel(s) | "
        f"live={'yes' if data.scrape_success else 'no (fallback)'}"
    )

    current_data = data
    current_budget = request.budget_inr
    last_plan: TripPlan | None = None

    for attempt in range(MAX_REPLAN_ATTEMPTS + 1):
        is_replan = attempt > 0
        if is_replan:
            log.info(f"[planner] ↺ Re-plan attempt {attempt}/{MAX_REPLAN_ATTEMPTS}")

        # ── Step 2: Agent proposals (parallel) ───────────────────────────────
        log.info(f"[planner] Step 2: Running agent proposals (attempt {attempt}) …")
        proposals = _run_agent_proposals(
            current_data, current_budget, request.nights, request.preference
        )

        # ── Step 3: Manager decides ────────────────────────────────────────────
        log.info("[planner] Step 3: Manager agent resolving conflicts …")
        plan = _manager_agent.decide(
            proposals=proposals,
            data=current_data,
            budget=current_budget,
            nights=request.nights,
            preference=request.preference,
            request_id=request_id,
            replan_count=attempt,
        )

        # ── Step 4: Validate ───────────────────────────────────────────────────
        log.info("[planner] Step 4: Validating plan …")
        validation = validate_plan(plan)
        plan.validation = validation
        last_plan = plan

        if validation.passed:
            log.info(f"[planner] ✅ Plan validated on attempt {attempt}.")
            break

        if attempt < MAX_REPLAN_ATTEMPTS:
            failure_msg = explain_failures(validation)
            log.warning(f"[planner] ❌ Validation failed. Triggering self-correction …")
            current_data, current_budget = _adjust_budget_constraint(
                current_data, request.budget_inr, request.nights,
                request.preference, failure_msg, attempt + 1,
            )
        else:
            log.error(
                f"[planner] ❌ Exhausted {MAX_REPLAN_ATTEMPTS} re-plan attempts. "
                f"Returning best available plan."
            )

    assert last_plan is not None, "Planner produced no plan — critical error."
    log.info(
        f"[planner] ══ Done {request_id[:8]} ══ "
        f"Total=₹{last_plan.total_cost:.0f} | "
        f"Valid={last_plan.validation.passed} | "
        f"Replans={last_plan.replan_count}"
    )
    return last_plan
