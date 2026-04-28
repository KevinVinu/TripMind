"""
Budget Agent — its sole mandate is to minimise total trip cost.

It independently reasons over all transport + hotel options,
picks the cheapest viable combination, and returns a structured
AgentProposal with full reasoning.
"""
from __future__ import annotations

import json
from typing import List

from core.models import (
    AgentProposal, ScrapedData, TransportOption, HotelOption, Preference
)
from tools.llm_client import call_llm_json
from utils.logger import get_logger

log = get_logger("budget_agent")

# ── System prompt — unique to this agent ─────────────────────────────────────
SYSTEM_PROMPT = """
You are the BUDGET AGENT for a multi-agent travel planning system.
Your ONLY objective is to MINIMISE total trip cost (transport + accommodation).

Rules you must follow:
1. Always choose the cheapest transport option that fits within the given budget.
2. Always choose the cheapest hotel option.
3. You may compromise on comfort and duration to save money.
4. Explain your cost reasoning clearly.
5. Assign a confidence score (0.0–1.0) based on how comfortably the plan fits the budget.
6. Output ONLY valid JSON — no markdown, no extra text.

JSON schema:
{
  "chosen_transport_index": <int>,
  "chosen_hotel_index": <int>,
  "total_cost": <float>,
  "reasoning": "<string>",
  "confidence": <float>,
  "cost_breakdown": {
    "transport": <float>,
    "hotel": <float>,
    "buffer": <float>
  }
}
"""


def _build_user_message(
    data: ScrapedData,
    budget: float,
    nights: int,
) -> str:
    transport_list = "\n".join(
        f"[{i}] {t.mode.value} | {t.operator} | "
        f"Dep:{t.departure} Arr:{t.arrival} | "
        f"Duration:{t.duration_hours:.1f}h | Price:₹{t.price_inr:.0f} | "
        f"Comfort:{t.comfort_score}"
        for i, t in enumerate(data.transport_options)
    )
    hotel_list = "\n".join(
        f"[{i}] {h.name} | {h.stars}★ | "
        f"₹{h.price_per_night_inr:.0f}/night | Comfort:{h.comfort_score}"
        for i, h in enumerate(data.hotel_options)
    )
    return (
        f"Route: {data.source_city} → {data.destination_city}\n"
        f"Budget: ₹{budget:.0f}\n"
        f"Nights: {nights}\n\n"
        f"TRANSPORT OPTIONS:\n{transport_list}\n\n"
        f"HOTEL OPTIONS:\n{hotel_list}\n\n"
        f"Select indices that MINIMISE cost while staying within budget."
    )


def _heuristic_cheapest(
    data: ScrapedData, budget: float, nights: int
) -> AgentProposal:
    """Pure-Python fallback when LLM is unavailable."""
    transports = sorted(data.transport_options, key=lambda t: t.price_inr)
    hotels = sorted(data.hotel_options, key=lambda h: h.price_per_night_inr)

    chosen_t = transports[0]
    chosen_h = hotels[0]
    total = chosen_t.price_inr + chosen_h.price_per_night_inr * nights

    return AgentProposal(
        agent_name="budget_agent",
        chosen_transport=chosen_t,
        chosen_hotel=chosen_h,
        nights=nights,
        total_cost=total,
        reasoning=(
            f"[Heuristic] Cheapest transport: {chosen_t.operator} "
            f"(₹{chosen_t.price_inr:.0f}) + cheapest hotel: {chosen_h.name} "
            f"(₹{chosen_h.price_per_night_inr:.0f}×{nights}n) = ₹{total:.0f}."
        ),
        confidence=0.85 if total <= budget else 0.3,
    )


class BudgetAgent:
    name = "budget_agent"

    def propose(
        self,
        data: ScrapedData,
        budget: float,
        nights: int,
        preference: Preference,
    ) -> AgentProposal:
        log.info("[BudgetAgent] Generating proposal …")

        try:
            user_msg = _build_user_message(data, budget, nights)
            result = call_llm_json(SYSTEM_PROMPT, user_msg)

            t_idx = int(result["chosen_transport_index"])
            h_idx = int(result["chosen_hotel_index"])

            # Guard against out-of-range indices
            t_idx = min(t_idx, len(data.transport_options) - 1)
            h_idx = min(h_idx, len(data.hotel_options) - 1)

            chosen_t = data.transport_options[t_idx]
            chosen_h = data.hotel_options[h_idx]
            total = float(result.get("total_cost",
                          chosen_t.price_inr + chosen_h.price_per_night_inr * nights))
            reasoning = result.get("reasoning", "Budget-optimal selection.")
            confidence = float(result.get("confidence", 0.8))

            log.info(
                f"[BudgetAgent] Proposal: {chosen_t.operator} + {chosen_h.name} "
                f"= ₹{total:.0f}  (confidence={confidence:.2f})"
            )
            return AgentProposal(
                agent_name=self.name,
                chosen_transport=chosen_t,
                chosen_hotel=chosen_h,
                nights=nights,
                total_cost=total,
                reasoning=reasoning,
                confidence=confidence,
            )

        except Exception as exc:
            log.warning(f"[BudgetAgent] LLM call failed ({exc}); using heuristic.")
            return _heuristic_cheapest(data, budget, nights)
