"""
Core configuration module — loads all environment variables and app settings.
"""
import os
from dotenv import load_dotenv

load_dotenv()

# ── LLM ──────────────────────────────────────────────────────────────────────
GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL: str = "gemini-1.5-flash"          # lightweight, 8 GB RAM friendly

# ── App ───────────────────────────────────────────────────────────────────────
APP_ENV: str = os.getenv("APP_ENV", "development")
LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")

# ── Scraper ───────────────────────────────────────────────────────────────────
REQUEST_TIMEOUT: int = 15          # seconds per HTTP request
SCRAPE_DELAY_MIN: float = 1.0      # min sleep between requests (politeness)
SCRAPE_DELAY_MAX: float = 2.5
MAX_RETRIES: int = 3

# ── Planning ──────────────────────────────────────────────────────────────────
MAX_REPLAN_ATTEMPTS: int = 3       # self-correction loop ceiling
BUDGET_SAFETY_MARGIN: float = 0.05 # 5 % cushion for validation

# ── Cache ─────────────────────────────────────────────────────────────────────
CACHE_TTL_SECONDS: int = 3600      # 1 hour
