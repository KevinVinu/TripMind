"""
LLM tool — thin wrapper around Google Gemini.

Each agent calls this with its own system prompt so each agent
has genuinely separate reasoning logic — no single monolithic call.
"""
from __future__ import annotations

import json
import re
from typing import Any

import google.generativeai as genai
from tenacity import retry, stop_after_attempt, wait_exponential

from core.config import GEMINI_API_KEY, GEMINI_MODEL
from utils.logger import get_logger

log = get_logger("llm_client")

# Configure once at import time
if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)
else:
    log.warning("[llm] GEMINI_API_KEY not set — LLM calls will fail gracefully.")

_model = genai.GenerativeModel(GEMINI_MODEL) if GEMINI_API_KEY else None


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
def call_llm(system_prompt: str, user_message: str) -> str:
    """
    Send a prompt to Gemini and return the raw text response.
    Raises on failure after retries — callers must handle.
    """
    if _model is None:
        raise RuntimeError("LLM model not initialised — check GEMINI_API_KEY.")

    full_prompt = f"{system_prompt}\n\n---\n\n{user_message}"
    log.debug(f"[llm] Sending prompt ({len(full_prompt)} chars)")

    response = _model.generate_content(full_prompt)
    text = response.text.strip()
    log.debug(f"[llm] Response ({len(text)} chars)")
    return text


def call_llm_json(system_prompt: str, user_message: str) -> dict[str, Any]:
    """
    Call LLM and parse JSON from the response.
    Tries several extraction strategies before giving up.
    """
    raw = call_llm(system_prompt, user_message)

    # Strategy 1: entire response is valid JSON
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass

    # Strategy 2: extract first JSON object/array from markdown code block
    match = re.search(r"```(?:json)?\s*(\{.*?\}|\[.*?\])\s*```", raw, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            pass

    # Strategy 3: greedy search for outermost { } block
    match = re.search(r"\{.*\}", raw, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            pass

    log.error(f"[llm] Could not parse JSON from response: {raw[:300]}")
    raise ValueError(f"LLM did not return valid JSON. Raw: {raw[:200]}")
