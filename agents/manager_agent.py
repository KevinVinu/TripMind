"""
Manager Agent — the orchestrator that resolves conflicts between
Budget, Time, and Comfort agents and makes the final decision.

It receives all three proposals, detects conflicts, reasons over
trade-offs using its own dedicated LLM prompt, and produces the
authoritative final recommendation.
"""
from __future__ import annotations

from typing import List, Dict, Any

from core.models import (
    AgentProposal, ConflictRecord, ScrapedData, Preference, TripPlan,
    TransportOption, HotelOption, ValidationResult
)
from tools.llm_client import call_llm_json
from utils.logger import get_logger
import uuid

log = get_logger("manager_agent")

# ── System prompt — unique to this agent ──────────────────────────────────────
SYSTEM_PROMPT = """
You are the MANAGER AGENT in a multi-agent travel planning system.
You receive proposals from three specialist agents:
  - BUDGET AGENT: minimises cost
  - TIME AGENT: minimises duration
  - COMFORT AGENT: maximises comfort

Your responsibilities:
1. Identify conflicts (agents recommending different transports/hotels).
2. Consider the user's stated preference (cheap / fast / comfort) as the primary weight.
3. Resolve conflicts by reasoning over trade-offs explicitly.
4. Select the FINAL transport and hotel from the available options.
5. Justify your decision comprehensively — explain why you accepted or rejected each agent's proposal.
6. Compute a trade-off score table (cost_score, time_score, comfort_score each 0–10).
7. Output ONLY valid JSON — no markdown, no extra text.

JSON schema:
{
  "final_transport_index": <int>,
  "final_hotel_index": <int>,
  "total_cost": <float>,
  "reasoning": "<comprehensive explanation>",
  "conflicts": [
    {
      "conflicting_agents": ["agent_a", "agent_b"],
      "conflict_description": "<what they disagreed on>",
      "resolution": "<how you resolved it>"
    }
  ],
  "rejected_options": [
    {
      "agent": "<agent_name>",
      "transport": "<operator>",
      "hotel": "<hotel_name>",
      "reason_rejected": "<why>"
    }
  ],
  "trade_offs": {
    "cost_score": <float 0-10>,
    "time_score": <float 0-10>,
    "comfort_score": <float 0-10>,
    "overall_score": <float 0-10>,
    "summary": "<one-line trade-off summary>"
  },
  "confidence": <float>
}
"""


def _build_user_message(
    proposals: List[AgentProposal],
    data: ScrapedData,
    budget: float,
    nights: int,
    preference: Preference,
) -> str:
    transport_list = "\n".join(
        f"[{i}] {t.mode.value} | {t.operator} | "
        f"Duration:{t.duration_hours:.1f}h | ₹{t.price_inr:.0f} | "
        f"Comfort:{t.comfort_score}/10"
        for i, t in enumerate(data.transport_options)
    )
    hotel_list = "\n".join(
        f"[{i}] {h.name} | {h.stars}★ | "
        f"₹{h.price_per_night_inr:.0f}/night | Comfort:{h.comfort_score}/10"
        for i, h in enumerate(data.hotel_options)
    )
    proposals_txt = "\n\n".join(
        f"--- {p.agent_name.upper()} ---\n"
        f"Transport: {p.chosen_transport.operator} ({p.chosen_transport.mode.value})\n"
        f"Hotel: {p.chosen_hotel.name} ({p.chosen_hotel.stars}★)\n"
        f"Total Cost: ₹{p.total_cost:.0f}\n"
        f"Confidence: {p.confidence:.2f}\n"
        f"Reasoning: {p.reasoning}"
        for p in proposals
    )
    # Map transport/hotel to index for manager to reference
    t_name_to_idx = {t.operator: i for i, t in enumerate(data.transport_options)}
    h_name_to_idx = {h.name: i for i, h in enumerate(data.hotel_options)}

    return (
        f"Route: {data.source_city} → {data.destination_city}\n"
        f"Budget: ₹{budget:.0f} | Nights: {nights} | User Preference: {preference.value.upper()}\n\n"
        f"ALL TRANSPORT OPTIONS (use these indices):\n{transport_list}\n\n"
        f"ALL HOTEL OPTIONS (use these indices):\n{hotel_list}\n\n"
        f"AGENT PROPOSALS:\n{proposals_txt}\n\n"
        f"Resolve conflicts and pick the BEST final plan. "
        f"Weight '{preference.value}' most heavily. "
        f"Final indices must be valid (0–{len(data.transport_options)-1} for transport, "
        f"0–{len(data.hotel_options)-1} for hotel)."
    )


def _heuristic_resolve(
    proposals: List[AgentProposal],
    data: ScrapedData,
    budget: float,
    nights: int,
    preference: Preference,
) -> Dict[str, Any]:
    """
    Pure-Python conflict resolution when LLM is unavailable.
    Weights proposals by user preference.
    """
    weight_map = {
        Preference.CHEAP: {"budget_agent": 3, "time_agent": 1, "comfort_agent": 1},
        Preference.FAST: {"budget_agent": 1, "time_agent": 3, "comfort_agent": 1},
        Preference.COMFORT: {"budget_agent": 1, "time_agent": 1, "comfort_agent": 3},
    }
    weights = weight_map[preference]

    scored = sorted(
        proposals,
        key=lambda p: weights.get(p.agent_name, 1) * p.confidence,
        reverse=True,
    )
    winner = scored[0]

    # Validate indices
    t_idx = next(
        (i for i, t in enumerate(data.transport_options)
         if t.operator == winner.chosen_transport.operator),
        0,
    )
    h_idx = next(
        (i for i, h in enumerate(data.hotel_options)
         if h.name == winner.chosen_hotel.name),
        0,
    )

    rejected = [
        {
            "agent": p.agent_name,
            "transport": p.chosen_transport.operator,
            "hotel": p.chosen_hotel.name,
            "reason_rejected": f"Lower weighted score ({weights.get(p.agent_name,1) * p.confidence:.2f}) "
                               f"vs winner ({weights.get(winner.agent_name,1) * winner.confidence:.2f})",
        }
        for p in scored[1:]
    ]

    # Check if all agents agreed on transport
    transport_set = {p.chosen_transport.operator for p in proposals}
    conflicts = []
    if len(transport_set) > 1:
        conflicts.append({
            "conflicting_agents": [p.agent_name for p in proposals],
            "conflict_description": f"Agents disagreed on transport: {transport_set}",
            "resolution": f"Preference '{preference.value}' → selected {winner.agent_name}'s choice: "
                          f"{winner.chosen_transport.operator}",
        })

    # Trade-off scores (heuristic)
    chosen_t = data.transport_options[t_idx]
    chosen_h = data.hotel_options[h_idx]
    total = chosen_t.price_inr + chosen_h.price_per_night_inr * nights
    max_price = max(t.price_inr for t in data.transport_options) + \
                max(h.price_per_night_inr for h in data.hotel_options) * nights
    min_dur = min(t.duration_hours for t in data.transport_options)
    max_dur = max(t.duration_hours for t in data.transport_options)

    cost_score = 10 * (1 - total / (budget + 1))
    cost_score = max(0, min(10, cost_score))
    dur_range = max_dur - min_dur or 1
    time_score = 10 * (1 - (chosen_t.duration_hours - min_dur) / dur_range)
    comfort_score = (chosen_t.comfort_score + chosen_h.comfort_score) / 2

    return {
        "final_transport_index": t_idx,
        "final_hotel_index": h_idx,
        "total_cost": total,
        "reasoning": (
            f"[Heuristic] Preference='{preference.value}'. "
            f"Winner: {winner.agent_name} (weighted score highest). "
            f"Transport: {chosen_t.operator} (₹{chosen_t.price_inr:.0f}, "
            f"{chosen_t.duration_hours:.1f}h). "
            f"Hotel: {chosen_h.name} ({chosen_h.stars}★)."
        ),
        "conflicts": conflicts,
        "rejected_options": rejected,
        "trade_offs": {
            "cost_score": round(cost_score, 1),
            "time_score": round(time_score, 1),
            "comfort_score": round(comfort_score, 1),
            "overall_score": round((cost_score + time_score + comfort_score) / 3, 1),
            "summary": f"Cost ₹{total:.0f} | {chosen_t.duration_hours:.1f}h travel | "
                       f"Comfort {comfort_score:.1f}/10",
        },
        "confidence": winner.confidence,
    }


class ManagerAgent:
    name = "manager_agent"

    def decide(
        self,
        proposals: List[AgentProposal],
        data: ScrapedData,
        budget: float,
        nights: int,
        preference: Preference,
        request_id: str,
        replan_count: int = 0,
    ) -> TripPlan:
        log.info(f"[ManagerAgent] Resolving {len(proposals)} proposals …")

        try:
            user_msg = _build_user_message(proposals, data, budget, nights, preference)
            result = call_llm_json(SYSTEM_PROMPT, user_msg)
        except Exception as exc:
            log.warning(f"[ManagerAgent] LLM failed ({exc}); using heuristic resolver.")
            result = _heuristic_resolve(proposals, data, budget, nights, preference)

        # ── Extract final choices ─────────────────────────────────────────────
        t_idx = min(int(result.get("final_transport_index", 0)), len(data.transport_options) - 1)
        h_idx = min(int(result.get("final_hotel_index", 0)), len(data.hotel_options) - 1)
        t_idx = max(0, t_idx)
        h_idx = max(0, h_idx)

        chosen_t = data.transport_options[t_idx]
        chosen_h = data.hotel_options[h_idx]
        total = float(result.get(
            "total_cost",
            chosen_t.price_inr + chosen_h.price_per_night_inr * nights
        ))

        # ── Conflicts ─────────────────────────────────────────────────────────
        conflict_records: List[ConflictRecord] = []
        for c in result.get("conflicts", []):
            try:
                conflict_records.append(ConflictRecord(
                    conflicting_agents=c.get("conflicting_agents", []),
                    conflict_description=c.get("conflict_description", ""),
                    resolution=c.get("resolution", ""),
                ))
            except Exception:
                pass

        # ── Trade-offs ────────────────────────────────────────────────────────
        trade_offs: Dict[str, Any] = result.get("trade_offs", {})

        # ── Validation placeholder (real validation in validator.py) ──────────
        validation = ValidationResult(
            passed=total <= budget,
            budget_used=total,
            budget_limit=budget,
            constraint_checks={"within_budget": total <= budget},
            failure_reasons=[] if total <= budget else [
                f"Total ₹{total:.0f} exceeds budget ₹{budget:.0f}"
            ],
        )

        log.info(
            f"[ManagerAgent] Decision: {chosen_t.operator} + {chosen_h.name} "
            f"= ₹{total:.0f} | Valid={validation.passed}"
        )

        return TripPlan(
            request_id=request_id,
            source_city=data.source_city,
            destination_city=data.destination_city,
            preference=preference,
            budget_inr=budget,
            chosen_transport=chosen_t,
            chosen_hotel=chosen_h,
            nights=nights,
            total_cost=total,
            reasoning=result.get("reasoning", "Manager decision."),
            trade_offs=trade_offs,
            conflicts=conflict_records,
            rejected_options=result.get("rejected_options", []),
            validation=validation,
            replan_count=replan_count,
            agent_proposals=proposals,
        )
