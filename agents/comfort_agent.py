"""
Comfort Agent — its sole mandate is to maximise travel comfort.

Independently evaluates all options through its own LLM prompt,
scoring and selecting based on comfort metrics for both transport
and accommodation.
"""
from __future__ import annotations

from core.models import (
    AgentProposal, ScrapedData, TransportMode, Preference
)
from tools.llm_client import call_llm_json
from utils.logger import get_logger

log = get_logger("comfort_agent")

# ── System prompt — unique to this agent ──────────────────────────────────────
SYSTEM_PROMPT = """
You are the COMFORT AGENT for a multi-agent travel planning system.
Your ONLY objective is to MAXIMISE travel comfort for the passenger.

Comfort scoring criteria:
- Transport: prefer flights > AC train > non-AC train > bus
- Look at comfort_score field (0–10 scale) and stars for hotels
- Prefer direct routes, premium carriers, higher-star hotels
- Consider total journey fatigue: long uncomfortable journeys = low comfort
- Budget is a soft constraint — push comfort as high as possible WITHIN budget

Rules:
1. Choose the highest-comfort transport within budget.
2. Choose the highest-comfort (stars + comfort_score) hotel within budget.
3. If the premium option busts the budget, explain the trade-off and pick the next best.
4. Assign a confidence score (0.0–1.0) based on how premium the selected experience is.
5. Output ONLY valid JSON — no markdown, no extra text.

JSON schema:
{
  "chosen_transport_index": <int>,
  "chosen_hotel_index": <int>,
  "total_cost": <float>,
  "reasoning": "<string>",
  "confidence": <float>,
  "comfort_analysis": {
    "transport_comfort_score": <float>,
    "hotel_comfort_score": <float>,
    "overall_comfort_score": <float>,
    "comfort_vs_budget_tradeoff": "<string>"
  }
}
"""


def _build_user_message(data: ScrapedData, budget: float, nights: int) -> str:
    transport_list = "\n".join(
        f"[{i}] {t.mode.value} | {t.operator} | "
        f"Dep:{t.departure} Arr:{t.arrival} | "
        f"Duration:{t.duration_hours:.1f}h | Price:₹{t.price_inr:.0f} | "
        f"ComfortScore:{t.comfort_score}/10"
        for i, t in enumerate(data.transport_options)
    )
    hotel_list = "\n".join(
        f"[{i}] {h.name} | {h.stars}★ | "
        f"₹{h.price_per_night_inr:.0f}/night | ComfortScore:{h.comfort_score}/10 | "
        f"Location: {h.location_note}"
        for i, h in enumerate(data.hotel_options)
    )
    return (
        f"Route: {data.source_city} → {data.destination_city}\n"
        f"Budget: ₹{budget:.0f}\n"
        f"Nights: {nights}\n\n"
        f"TRANSPORT OPTIONS:\n{transport_list}\n\n"
        f"HOTEL OPTIONS:\n{hotel_list}\n\n"
        f"Select the combination with the HIGHEST overall comfort "
        f"while keeping total cost ≤ ₹{budget:.0f}."
    )


def _heuristic_most_comfortable(
    data: ScrapedData, budget: float, nights: int
) -> AgentProposal:
    """Pure-Python fallback — picks highest comfort within budget."""
    def total_cost(t, h):
        return t.price_inr + h.price_per_night_inr * nights

    # Sort transport by comfort descending
    transports = sorted(data.transport_options, key=lambda t: -t.comfort_score)
    hotels = sorted(data.hotel_options, key=lambda h: -h.comfort_score)

    # Pick best transport + hotel that fits budget; fall back if nothing fits
    chosen_t, chosen_h = transports[0], hotels[0]
    for t in transports:
        for h in hotels:
            if total_cost(t, h) <= budget:
                chosen_t, chosen_h = t, h
                break
        else:
            continue
        break

    total = total_cost(chosen_t, chosen_h)
    overall_comfort = (chosen_t.comfort_score + chosen_h.comfort_score) / 2

    return AgentProposal(
        agent_name="comfort_agent",
        chosen_transport=chosen_t,
        chosen_hotel=chosen_h,
        nights=nights,
        total_cost=total,
        reasoning=(
            f"[Heuristic] Highest-comfort transport within budget: "
            f"{chosen_t.operator} (comfort={chosen_t.comfort_score}/10, "
            f"₹{chosen_t.price_inr:.0f}). Best hotel: {chosen_h.name} "
            f"({chosen_h.stars}★, comfort={chosen_h.comfort_score}/10, "
            f"₹{chosen_h.price_per_night_inr:.0f}/night). "
            f"Overall comfort score: {overall_comfort:.1f}/10."
        ),
        confidence=min(1.0, overall_comfort / 10 + 0.1),
    )


class ComfortAgent:
    name = "comfort_agent"

    def propose(
        self,
        data: ScrapedData,
        budget: float,
        nights: int,
        preference: Preference,
    ) -> AgentProposal:
        log.info("[ComfortAgent] Generating proposal …")

        try:
            user_msg = _build_user_message(data, budget, nights)
            result = call_llm_json(SYSTEM_PROMPT, user_msg)

            t_idx = min(int(result["chosen_transport_index"]), len(data.transport_options) - 1)
            h_idx = min(int(result["chosen_hotel_index"]), len(data.hotel_options) - 1)

            chosen_t = data.transport_options[t_idx]
            chosen_h = data.hotel_options[h_idx]
            total = float(result.get(
                "total_cost",
                chosen_t.price_inr + chosen_h.price_per_night_inr * nights
            ))
            reasoning = result.get("reasoning", "Comfort-optimal selection.")
            confidence = float(result.get("confidence", 0.8))

            log.info(
                f"[ComfortAgent] Proposal: {chosen_t.operator} "
                f"(comfort={chosen_t.comfort_score}) + {chosen_h.name} "
                f"({chosen_h.stars}★) = ₹{total:.0f}  (confidence={confidence:.2f})"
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
            log.warning(f"[ComfortAgent] LLM call failed ({exc}); using heuristic.")
            return _heuristic_most_comfortable(data, budget, nights)
