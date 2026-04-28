"""
Shared Pydantic data models used across all agents, tools, and the API.
"""
from __future__ import annotations
from enum import Enum
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field, validator


# ── Enums ─────────────────────────────────────────────────────────────────────

class Preference(str, Enum):
    CHEAP = "cheap"
    FAST = "fast"
    COMFORT = "comfort"


class TransportMode(str, Enum):
    FLIGHT = "flight"
    TRAIN = "train"
    BUS = "bus"


# ── Raw travel options returned by scrapers ───────────────────────────────────

class TransportOption(BaseModel):
    mode: TransportMode
    operator: str                          # airline / railway / bus company
    departure: str                         # "HH:MM"
    arrival: str                           # "HH:MM"
    duration_hours: float
    price_inr: float
    comfort_score: float = Field(..., ge=0, le=10)   # 0-10
    source: str = "scraped"                # data provenance


class HotelOption(BaseModel):
    name: str
    stars: int = Field(..., ge=1, le=5)
    price_per_night_inr: float
    comfort_score: float = Field(..., ge=0, le=10)
    location_note: str = ""
    source: str = "scraped"


class ScrapedData(BaseModel):
    source_city: str
    destination_city: str
    transport_options: List[TransportOption] = []
    hotel_options: List[HotelOption] = []
    scrape_success: bool = True
    fallback_used: bool = False


# ── Agent proposal ────────────────────────────────────────────────────────────

class AgentProposal(BaseModel):
    agent_name: str
    chosen_transport: TransportOption
    chosen_hotel: HotelOption
    nights: int = 1
    total_cost: float
    reasoning: str
    confidence: float = Field(..., ge=0.0, le=1.0)


# ── Conflict resolution record ────────────────────────────────────────────────

class ConflictRecord(BaseModel):
    conflicting_agents: List[str]
    conflict_description: str
    resolution: str
    resolved_by: str = "manager"


# ── Validation result ─────────────────────────────────────────────────────────

class ValidationResult(BaseModel):
    passed: bool
    budget_used: float
    budget_limit: float
    constraint_checks: Dict[str, bool] = {}
    failure_reasons: List[str] = []


# ── Final output ──────────────────────────────────────────────────────────────

class TripPlan(BaseModel):
    request_id: str
    source_city: str
    destination_city: str
    preference: Preference
    budget_inr: float
    chosen_transport: TransportOption
    chosen_hotel: HotelOption
    nights: int
    total_cost: float
    reasoning: str
    trade_offs: Dict[str, Any]
    conflicts: List[ConflictRecord] = []
    rejected_options: List[Dict[str, Any]] = []
    validation: ValidationResult
    replan_count: int = 0
    agent_proposals: List[AgentProposal] = []


# ── API request / response ────────────────────────────────────────────────────

class TripRequest(BaseModel):
    source_city: str = Field(..., min_length=2)
    destination_city: str = Field(..., min_length=2)
    budget_inr: float = Field(..., gt=0)
    preference: Preference
    nights: int = Field(default=1, ge=1, le=30)

    @validator("source_city", "destination_city")
    def strip_and_title(cls, v: str) -> str:
        return v.strip().title()


class TripResponse(BaseModel):
    success: bool
    message: str
    plan: Optional[TripPlan] = None
    errors: List[str] = []
