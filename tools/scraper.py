"""
Web scraper tool.

Attempts to fetch live travel data from MakeMyTrip / Ixigo / Paytm Travel
using requests + BeautifulSoup with realistic headers and polite delays.

Falls back to cached data (utils/fallback_data.py) if scraping fails
so the system NEVER crashes.
"""
from __future__ import annotations

import random
import time
from typing import List

import requests
from bs4 import BeautifulSoup
from tenacity import retry, stop_after_attempt, wait_exponential

from core.config import REQUEST_TIMEOUT, SCRAPE_DELAY_MIN, SCRAPE_DELAY_MAX, MAX_RETRIES
from core.models import ScrapedData, TransportOption, TransportMode, HotelOption
from utils.fallback_data import get_fallback
from utils.logger import get_logger

log = get_logger("scraper")

# ── Realistic browser headers ──────────────────────────────────────────────────
_HEADERS_POOL = [
    {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "en-IN,en;q=0.9",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    },
    {
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/605.1.15 (KHTML, like Gecko) "
            "Version/17.4 Safari/605.1.15"
        ),
        "Accept-Language": "en-US,en;q=0.9",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    },
]

# City name → IATA code (for flights)
_IATA: dict[str, str] = {
    "Delhi": "DEL", "Mumbai": "BOM", "Bangalore": "BLR",
    "Chennai": "MAA", "Kolkata": "CCU", "Hyderabad": "HYD",
    "Goa": "GOI", "Pune": "PNQ", "Ahmedabad": "AMD",
    "Jaipur": "JAI", "Lucknow": "LKO", "Kochi": "COK",
}

# ── Polite delay between requests ─────────────────────────────────────────────

def _polite_sleep() -> None:
    time.sleep(random.uniform(SCRAPE_DELAY_MIN, SCRAPE_DELAY_MAX))


def _get_headers() -> dict:
    return random.choice(_HEADERS_POOL)


# ── Individual scrape functions ────────────────────────────────────────────────

@retry(stop=stop_after_attempt(MAX_RETRIES), wait=wait_exponential(multiplier=1, min=2, max=8))
def _scrape_ixigo_trains(source: str, destination: str) -> List[TransportOption]:
    """
    Scrape Ixigo train listings between two cities.
    Returns a list of TransportOption or raises on failure.
    """
    src_code = source.upper().replace(" ", "_")
    dst_code = destination.upper().replace(" ", "_")
    url = f"https://www.ixigo.com/trains/search/{src_code}/{dst_code}/GENERAL"

    log.info(f"[scraper] Fetching trains: {url}")
    resp = requests.get(url, headers=_get_headers(), timeout=REQUEST_TIMEOUT)
    resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "lxml")
    options: List[TransportOption] = []

    # Ixigo renders results via JS; grab static SSR data if present
    # Look for structured data patterns
    train_cards = soup.select(".train-card, .c-listing-card, [data-testid='train-card']")

    for card in train_cards[:5]:
        try:
            name_el = card.select_one(".train-name, .c-train-name, h3")
            dep_el = card.select_one(".dep-time, .departure-time")
            arr_el = card.select_one(".arr-time, .arrival-time")
            dur_el = card.select_one(".duration, .travel-time")
            price_el = card.select_one(".price, .fare, .c-price")

            name = name_el.get_text(strip=True) if name_el else "Indian Railways"
            dep = dep_el.get_text(strip=True) if dep_el else "12:00"
            arr = arr_el.get_text(strip=True) if arr_el else "20:00"
            dur_text = dur_el.get_text(strip=True) if dur_el else "8h"
            price_text = price_el.get_text(strip=True) if price_el else "1500"

            # Parse duration string like "8h 30m" → float hours
            dur_h = _parse_duration(dur_text)

            # Parse price — strip non-numeric chars except decimal point
            price = float("".join(c for c in price_text if c.isdigit() or c == ".") or "1500")
            if price < 100:
                price *= 100  # sometimes shown in hundreds

            options.append(TransportOption(
                mode=TransportMode.TRAIN,
                operator=name,
                departure=dep,
                arrival=arr,
                duration_hours=dur_h,
                price_inr=price,
                comfort_score=6.0,
                source="ixigo_live",
            ))
        except Exception as e:
            log.warning(f"[scraper] Train card parse error: {e}")
            continue

    log.info(f"[scraper] Parsed {len(options)} train(s) from Ixigo")
    return options


@retry(stop=stop_after_attempt(MAX_RETRIES), wait=wait_exponential(multiplier=1, min=2, max=8))
def _scrape_mmt_flights(source: str, destination: str) -> List[TransportOption]:
    """
    Scrape MakeMyTrip domestic flight listings.
    MMT is JS-heavy; we parse any SSR JSON blobs embedded in the page.
    """
    src_iata = _IATA.get(source, source[:3].upper())
    dst_iata = _IATA.get(destination, destination[:3].upper())

    from datetime import date, timedelta
    travel_date = (date.today() + timedelta(days=7)).strftime("%m%d%Y")
    url = (
        f"https://www.makemytrip.com/flight/search?"
        f"itinerary={src_iata}-{dst_iata}-{travel_date}"
        f"&tripType=O&paxType=A-1_C-0_I-0&intl=false&cabinClass=E&ccde=IN&lang=eng"
    )

    log.info(f"[scraper] Fetching flights: {url}")
    resp = requests.get(url, headers=_get_headers(), timeout=REQUEST_TIMEOUT)
    resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "lxml")
    options: List[TransportOption] = []

    # Look for price/duration spans that MMT embeds in static markup
    flight_rows = soup.select(".listingCard, .flight-card, [data-testid='flight-card']")

    for row in flight_rows[:5]:
        try:
            airline_el = row.select_one(".airline-name, .airlineName")
            dep_el = row.select_one(".depart-time, .departureTime")
            arr_el = row.select_one(".reach-time, .arrivalTime")
            dur_el = row.select_one(".duration-text, .travelDuration")
            price_el = row.select_one(".price-text, .actual-price, .priceSection")

            airline = airline_el.get_text(strip=True) if airline_el else "IndiGo"
            dep = dep_el.get_text(strip=True) if dep_el else "08:00"
            arr = arr_el.get_text(strip=True) if arr_el else "10:30"
            dur_text = dur_el.get_text(strip=True) if dur_el else "2h 30m"
            price_text = price_el.get_text(strip=True) if price_el else "4500"

            dur_h = _parse_duration(dur_text)
            price = float("".join(c for c in price_text if c.isdigit() or c == ".") or "4500")
            if price < 500:
                price *= 1000

            options.append(TransportOption(
                mode=TransportMode.FLIGHT,
                operator=airline,
                departure=dep,
                arrival=arr,
                duration_hours=dur_h,
                price_inr=price,
                comfort_score=6.5,
                source="mmt_live",
            ))
        except Exception as e:
            log.warning(f"[scraper] Flight card parse error: {e}")
            continue

    log.info(f"[scraper] Parsed {len(options)} flight(s) from MMT")
    return options


@retry(stop=stop_after_attempt(MAX_RETRIES), wait=wait_exponential(multiplier=1, min=2, max=8))
def _scrape_hotels(destination: str) -> List[HotelOption]:
    """
    Scrape hotel listings for the destination city from OYO / MakeMyTrip hotels.
    """
    city_slug = destination.lower().replace(" ", "-")
    url = f"https://www.oyorooms.com/hotels-in-{city_slug}/"

    log.info(f"[scraper] Fetching hotels: {url}")
    resp = requests.get(url, headers=_get_headers(), timeout=REQUEST_TIMEOUT)
    resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "lxml")
    options: List[HotelOption] = []

    hotel_cards = soup.select(".hotelCard, .hotel-card, [data-testid='hotel-card'], .listingHotel")

    for card in hotel_cards[:5]:
        try:
            name_el = card.select_one(".hotelName, .hotel-name, h2, h3")
            price_el = card.select_one(".finalPrice, .discountedPrice, .price")
            stars_el = card.select_one(".starRating, .stars, [data-stars]")

            name = name_el.get_text(strip=True) if name_el else "City Hotel"
            price_text = price_el.get_text(strip=True) if price_el else "1500"
            stars_text = stars_el.get_text(strip=True) if stars_el else "3"

            price = float("".join(c for c in price_text if c.isdigit() or c == ".") or "1500")
            try:
                stars = int("".join(c for c in stars_text if c.isdigit())[:1] or "3")
                stars = max(1, min(5, stars))
            except ValueError:
                stars = 3

            comfort = _stars_to_comfort(stars)

            options.append(HotelOption(
                name=name,
                stars=stars,
                price_per_night_inr=price,
                comfort_score=comfort,
                source="oyo_live",
            ))
        except Exception as e:
            log.warning(f"[scraper] Hotel card parse error: {e}")
            continue

    log.info(f"[scraper] Parsed {len(options)} hotel(s) from OYO")
    return options


# ── Helpers ───────────────────────────────────────────────────────────────────

def _parse_duration(text: str) -> float:
    """Convert '2h 30m', '2:30', '150 min' etc. to float hours."""
    text = text.strip().lower()
    hours = 0.0
    minutes = 0.0

    if "h" in text and "m" in text:
        parts = text.replace("hr", "h").replace("min", "m").split("h")
        try:
            hours = float(parts[0].strip())
            minutes = float(parts[1].replace("m", "").strip())
        except (ValueError, IndexError):
            pass
    elif "h" in text:
        try:
            hours = float(text.replace("h", "").replace("hr", "").strip())
        except ValueError:
            hours = 2.0
    elif "m" in text:
        try:
            minutes = float(text.replace("m", "").replace("min", "").strip())
        except ValueError:
            minutes = 120.0
    elif ":" in text:
        parts = text.split(":")
        try:
            hours = float(parts[0])
            minutes = float(parts[1])
        except (ValueError, IndexError):
            hours = 2.0
    else:
        try:
            hours = float(text)
        except ValueError:
            hours = 2.0

    return hours + minutes / 60.0


def _stars_to_comfort(stars: int) -> float:
    mapping = {1: 3.0, 2: 4.5, 3: 6.0, 4: 7.8, 5: 9.2}
    return mapping.get(stars, 6.0)


# ── Public interface ───────────────────────────────────────────────────────────

def scrape_travel_data(source: str, destination: str) -> ScrapedData:
    """
    Orchestrate all scrapers. On any failure, merge with fallback data
    so the system always returns valid options.
    """
    fallback = get_fallback(source, destination)
    transport_options: List[TransportOption] = []
    hotel_options: List[HotelOption] = []
    scrape_success = True

    # ── Flights ───────────────────────────────────────────────────────────────
    try:
        _polite_sleep()
        flights = _scrape_mmt_flights(source, destination)
        if flights:
            transport_options.extend(flights)
            log.info(f"[scraper] Live flights acquired: {len(flights)}")
        else:
            log.warning("[scraper] No live flights parsed; using fallback flights")
            transport_options.extend(
                [o for o in fallback.transport_options if o.mode == TransportMode.FLIGHT]
            )
            scrape_success = False
    except Exception as exc:
        log.error(f"[scraper] Flight scrape failed: {exc}; using fallback")
        transport_options.extend(
            [o for o in fallback.transport_options if o.mode == TransportMode.FLIGHT]
        )
        scrape_success = False

    # ── Trains ────────────────────────────────────────────────────────────────
    try:
        _polite_sleep()
        trains = _scrape_ixigo_trains(source, destination)
        if trains:
            transport_options.extend(trains)
            log.info(f"[scraper] Live trains acquired: {len(trains)}")
        else:
            log.warning("[scraper] No live trains parsed; using fallback trains")
            transport_options.extend(
                [o for o in fallback.transport_options if o.mode == TransportMode.TRAIN]
            )
            scrape_success = False
    except Exception as exc:
        log.error(f"[scraper] Train scrape failed: {exc}; using fallback")
        transport_options.extend(
            [o for o in fallback.transport_options if o.mode == TransportMode.TRAIN]
        )
        scrape_success = False

    # Always include bus options from fallback (no reliable bus scraper)
    transport_options.extend(
        [o for o in fallback.transport_options if o.mode == TransportMode.BUS]
    )

    # ── Hotels ────────────────────────────────────────────────────────────────
    try:
        _polite_sleep()
        hotels = _scrape_hotels(destination)
        if hotels:
            hotel_options.extend(hotels)
            log.info(f"[scraper] Live hotels acquired: {len(hotels)}")
        else:
            log.warning("[scraper] No live hotels parsed; using fallback hotels")
            hotel_options.extend(fallback.hotel_options)
            scrape_success = False
    except Exception as exc:
        log.error(f"[scraper] Hotel scrape failed: {exc}; using fallback")
        hotel_options.extend(fallback.hotel_options)
        scrape_success = False

    # Deduplicate by operator+mode
    seen_transport: set[str] = set()
    unique_transport: List[TransportOption] = []
    for t in transport_options:
        key = f"{t.mode}_{t.operator}_{t.price_inr}"
        if key not in seen_transport:
            seen_transport.add(key)
            unique_transport.append(t)

    seen_hotels: set[str] = set()
    unique_hotels: List[HotelOption] = []
    for h in hotel_options:
        key = f"{h.name}_{h.price_per_night_inr}"
        if key not in seen_hotels:
            seen_hotels.add(key)
            unique_hotels.append(h)

    return ScrapedData(
        source_city=source,
        destination_city=destination,
        transport_options=unique_transport,
        hotel_options=unique_hotels,
        scrape_success=scrape_success,
        fallback_used=not scrape_success,
    )
