"""
FastAPI routes — all REST endpoints for the trip planner.
"""
from __future__ import annotations

import time
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse

from core.models import TripRequest, TripResponse
from core.planner import plan_trip
from utils.logger import get_logger

log = get_logger("api.routes")
router = APIRouter()


@router.get("/health")
async def health_check():
    """Liveness probe."""
    return {"status": "ok", "service": "multi-agent-trip-planner"}


@router.post("/plan", response_model=TripResponse)
async def plan_trip_endpoint(request: TripRequest):
    """
    Main planning endpoint.

    Accepts trip parameters, orchestrates all agents,
    runs validation + self-correction, and returns final plan.
    """
    log.info(
        f"[api] POST /plan — {request.source_city} → {request.destination_city} | "
        f"₹{request.budget_inr} | {request.preference.value}"
    )
    start = time.perf_counter()

    try:
        plan = plan_trip(request)
        elapsed = time.perf_counter() - start

        return TripResponse(
            success=plan.validation.passed,
            message=(
                "Trip planned successfully."
                if plan.validation.passed
                else (
                    f"Best available plan returned — {len(plan.validation.failure_reasons)} "
                    f"constraint(s) could not be fully satisfied after "
                    f"{plan.replan_count} re-plan attempt(s)."
                )
            ),
            plan=plan,
            errors=plan.validation.failure_reasons,
        )

    except Exception as exc:
        elapsed = time.perf_counter() - start
        log.error(f"[api] /plan failed after {elapsed:.2f}s: {exc}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/routes")
async def list_supported_routes():
    """Return the list of routes with cached fallback data."""
    from utils.fallback_data import FALLBACK_DB
    routes = [
        {
            "key": k,
            "source": v.source_city,
            "destination": v.destination_city,
            "transport_count": len(v.transport_options),
            "hotel_count": len(v.hotel_options),
        }
        for k, v in FALLBACK_DB.items()
    ]
    return {"supported_routes": routes, "note": "All routes also accept generic fallback data."}
