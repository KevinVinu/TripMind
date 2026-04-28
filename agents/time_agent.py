"""
Time Agent — its sole mandate is to minimise total travel duration.

Completely independent reasoning from the Budget and Comfort agents.
It reasons via its own dedicated LLM prompt and heuristic fallback.
"""
from __future__ import annotations

from core.models import (
    AgentProposal, ScrapedData, TransportOption, HotelOption, Preference
)
from tools.llm_client import call_llm_json
from utils.logger import get_logger

log = get_logger("time_agent")

# ── System prompt — unique to this agent ─────────────────────────────────────
SYSTEM_PROMPT = """
You are the TIME AGENT for a multi-agent travel planning system.
Your ONLY objective is to MINIMISE total travel duration (transport time).

Rules you must follow:
1. Always choose the transport option with the shortest duration.
2. For hotels, choose the one closest to the destination city centre / airport to save commute time.
3. You may accept a higher cost to save hours of travel.
4. Consider layovers or stops — direct routes are always preferred.
5. Assign a confidence score (0.0–1.0) based on how significantly this option saves time.
6. Output ONLY valid JSON — no markdown, no extra text.

JSON schema:
{
  "chosen_transport_index": <int>,
  "chosen_hotel_index": <int>,
  "total_cost": <float>,
  "reasoning": "<string>",
  "confidence": <float>,
  "time_analysis": {
    "chosen_duration_hours": <float>,
    "time_saved_vs_slowest_hours": <float>,
    "is_direct": <bool>
  }
}
"""


def _build_user_message(data: ScrapedData, budget: float, nights: int) -> str:
    transport_list = "\n".join(
        f"[{i}] {t.mode.value} | {t.operator} | "
        f"Dep:{t.departure} Arr:{t.arrival} | "
        f"Duration:{t.duration_hours:.1f}h | Price:₹{t.price_inr:.0f} | "
        f"Comfort:{t.comfort_score}"
        for i, t in enumerate(data.transport_options)
    )
    hotel_list = "\n".join(
        f"[{i}] {h.name} | {h.stars}★ | "
        f"₹{h.price_per_night_inr:.0f}/night | Comfort:{h.comfort_score} | "
        f"Location: {h.location_note}"
        for i, h in enumerate(data.hotel_options)
    )
    return (
        f"Route: {data.source_city} → {data.destination_city}\n"
        f"Budget: ₹{budget:.0f}\n"
        f"Nights: {nights}\n\n"
        f"TRANSPORT OPTIONS:\n{transport_list}\n\n"
        f"HOTEL OPTIONS:\n{hotel_list}\n\n"
        f"Select the combination that MINIMISES total travel duration. "
        f"Stay within budget if possible, but prioritise speed."
    )


def _heuristic_fastest(
    data: ScrapedData, budget: float, nights: int
) -> AgentProposal:
    """Pure-Python fallback — picks shortest duration transport."""
    transports = sorted(data.transport_options, key=lambda t: t.duration_hours)
    # For hotel pick: prefer higher comfort (time agent cares about quality too)
    hotels = sorted(data.hotel_options, key=lambda h: -h.comfort_score)

    chosen_t = transports[0]
    chosen_h = hotels[0]
    total = chosen_t.price_inr + chosen_h.price_per_night_inr * nights

    slowest_dur = max(t.duration_hours for t in data.transport_options)

    return AgentProposal(
        agent_name="time_agent",
        chosen_transport=chosen_t,
        chosen_hotel=chosen_h,
        nights=nights,
        total_cost=total,
        reasoning=(
            f"[Heuristic] Fastest transport: {chosen_t.operator} "
            f"({chosen_t.duration_hours:.1f}h, saves "
            f"{slowest_dur - chosen_t.duration_hours:.1f}h vs slowest). "
            f"Hotel: {chosen_h.name} for best post-travel comfort."
        ),
        confidence=0.85,
    )


class TimeAgent:
    name = "time_agent"

    def propose(
        self,
        data: ScrapedData,
        budget: float,
        nights: int,
        preference: Preference,
    ) -> AgentProposal:
        log.info("[TimeAgent] Generating proposal …")

        try:
            user_msg = _build_user_message(data, budget, nights)
            result = call_llm_json(SYSTEM_PROMPT, user_msg)

            t_idx = min(int(result["chosen_transport_index"]), len(data.transport_options) - 1)
            h_idx = min(int(result["chosen_hotel_index"]), len(data.hotel_options) - 1)

            chosen_t = data.transport_options[t_idx]
            chosen_h = data.hotel_options[h_idx]
            total = float(result.get("total_cost",
                          chosen_t.price_inr + chosen_h.price_per_night_inr * nights))
            reasoning = result.get("reasoning", "Time-optimal selection.")
            confidence = float(result.get("confidence", 0.8))

            log.info(
                f"[TimeAgent] Proposal: {chosen_t.operator} ({chosen_t.duration_hours:.1f}h) "
                f"+ {chosen_h.name} = ₹{total:.0f}  (confidence={confidence:.2f})"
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
            log.warning(f"[TimeAgent] LLM call failed ({exc}); using heuristic.")
            return _heuristic_fastest(data, budget, nights)
