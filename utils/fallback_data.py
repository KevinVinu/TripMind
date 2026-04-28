"""
Fallback cached travel data — used when live scraping fails completely.
All prices are realistic INR estimates for 2024-25.
"""
from core.models import ScrapedData, TransportOption, HotelOption, TransportMode

FALLBACK_DB: dict[str, ScrapedData] = {

    # ── Delhi → Mumbai ────────────────────────────────────────────────────────
    "delhi_mumbai": ScrapedData(
        source_city="Delhi",
        destination_city="Mumbai",
        scrape_success=False,
        fallback_used=True,
        transport_options=[
            TransportOption(mode=TransportMode.FLIGHT, operator="IndiGo",
                            departure="06:00", arrival="08:15", duration_hours=2.25,
                            price_inr=4200, comfort_score=6.5, source="fallback"),
            TransportOption(mode=TransportMode.FLIGHT, operator="Air India",
                            departure="10:30", arrival="12:50", duration_hours=2.33,
                            price_inr=6800, comfort_score=7.5, source="fallback"),
            TransportOption(mode=TransportMode.TRAIN, operator="Rajdhani Express",
                            departure="16:35", arrival="08:35+1", duration_hours=16.0,
                            price_inr=1850, comfort_score=6.0, source="fallback"),
            TransportOption(mode=TransportMode.TRAIN, operator="Duronto Express",
                            departure="11:00", arrival="04:30+1", duration_hours=17.5,
                            price_inr=1600, comfort_score=5.5, source="fallback"),
            TransportOption(mode=TransportMode.BUS, operator="Neeta Travels",
                            departure="18:00", arrival="16:00+1", duration_hours=22.0,
                            price_inr=900, comfort_score=3.5, source="fallback"),
        ],
        hotel_options=[
            HotelOption(name="Budget Inn Colaba", stars=2, price_per_night_inr=1200,
                        comfort_score=4.0, location_note="Colaba, South Mumbai", source="fallback"),
            HotelOption(name="Midway Suites Andheri", stars=3, price_per_night_inr=2800,
                        comfort_score=6.5, location_note="Andheri West, near airport", source="fallback"),
            HotelOption(name="The Oberoi Mumbai", stars=5, price_per_night_inr=14000,
                        comfort_score=9.5, location_note="Nariman Point, sea-facing", source="fallback"),
        ],
    ),

    # ── Mumbai → Delhi ────────────────────────────────────────────────────────
    "mumbai_delhi": ScrapedData(
        source_city="Mumbai",
        destination_city="Delhi",
        scrape_success=False,
        fallback_used=True,
        transport_options=[
            TransportOption(mode=TransportMode.FLIGHT, operator="SpiceJet",
                            departure="07:00", arrival="09:20", duration_hours=2.33,
                            price_inr=3900, comfort_score=6.0, source="fallback"),
            TransportOption(mode=TransportMode.FLIGHT, operator="Vistara",
                            departure="14:00", arrival="16:20", duration_hours=2.33,
                            price_inr=7500, comfort_score=8.0, source="fallback"),
            TransportOption(mode=TransportMode.TRAIN, operator="August Kranti Rajdhani",
                            departure="17:40", arrival="10:55+1", duration_hours=17.25,
                            price_inr=1750, comfort_score=6.0, source="fallback"),
            TransportOption(mode=TransportMode.BUS, operator="SRS Travels",
                            departure="19:00", arrival="17:00+1", duration_hours=22.0,
                            price_inr=850, comfort_score=3.0, source="fallback"),
        ],
        hotel_options=[
            HotelOption(name="New Delhi Budget Stay", stars=2, price_per_night_inr=1000,
                        comfort_score=3.5, location_note="Paharganj, Central Delhi", source="fallback"),
            HotelOption(name="Lemon Tree Aerocity", stars=4, price_per_night_inr=5500,
                        comfort_score=7.5, location_note="Aerocity, near IGI Airport", source="fallback"),
            HotelOption(name="The Leela Palace", stars=5, price_per_night_inr=18000,
                        comfort_score=9.8, location_note="Chanakyapuri, Diplomatic Enclave", source="fallback"),
        ],
    ),

    # ── Delhi → Bangalore ─────────────────────────────────────────────────────
    "delhi_bangalore": ScrapedData(
        source_city="Delhi",
        destination_city="Bangalore",
        scrape_success=False,
        fallback_used=True,
        transport_options=[
            TransportOption(mode=TransportMode.FLIGHT, operator="IndiGo",
                            departure="06:30", arrival="09:15", duration_hours=2.75,
                            price_inr=5100, comfort_score=6.5, source="fallback"),
            TransportOption(mode=TransportMode.FLIGHT, operator="Air India",
                            departure="13:00", arrival="15:50", duration_hours=2.83,
                            price_inr=8200, comfort_score=7.8, source="fallback"),
            TransportOption(mode=TransportMode.TRAIN, operator="Rajdhani Express",
                            departure="20:30", arrival="05:00+2", duration_hours=32.5,
                            price_inr=2300, comfort_score=6.0, source="fallback"),
        ],
        hotel_options=[
            HotelOption(name="Zostel Bangalore", stars=1, price_per_night_inr=700,
                        comfort_score=4.0, location_note="Indiranagar, party zone", source="fallback"),
            HotelOption(name="Ibis Bangalore Techpark", stars=3, price_per_night_inr=3200,
                        comfort_score=6.5, location_note="Whitefield, IT hub", source="fallback"),
            HotelOption(name="ITC Windsor", stars=5, price_per_night_inr=12000,
                        comfort_score=9.2, location_note="Golf Course Road, premium", source="fallback"),
        ],
    ),

    # ── Bangalore → Delhi ─────────────────────────────────────────────────────
    "bangalore_delhi": ScrapedData(
        source_city="Bangalore",
        destination_city="Delhi",
        scrape_success=False,
        fallback_used=True,
        transport_options=[
            TransportOption(mode=TransportMode.FLIGHT, operator="GoFirst",
                            departure="05:45", arrival="08:30", duration_hours=2.75,
                            price_inr=4800, comfort_score=5.5, source="fallback"),
            TransportOption(mode=TransportMode.FLIGHT, operator="Vistara",
                            departure="11:00", arrival="13:45", duration_hours=2.75,
                            price_inr=7900, comfort_score=8.2, source="fallback"),
            TransportOption(mode=TransportMode.TRAIN, operator="Karnataka Sampark Kranti",
                            departure="08:00", arrival="05:45+2", duration_hours=45.75,
                            price_inr=2100, comfort_score=5.5, source="fallback"),
        ],
        hotel_options=[
            HotelOption(name="New Delhi Budget Stay", stars=2, price_per_night_inr=1000,
                        comfort_score=3.5, location_note="Paharganj", source="fallback"),
            HotelOption(name="Radisson Blu Paschim Vihar", stars=4, price_per_night_inr=5800,
                        comfort_score=7.8, location_note="West Delhi", source="fallback"),
        ],
    ),

    # ── Delhi → Chennai ───────────────────────────────────────────────────────
    "delhi_chennai": ScrapedData(
        source_city="Delhi",
        destination_city="Chennai",
        scrape_success=False,
        fallback_used=True,
        transport_options=[
            TransportOption(mode=TransportMode.FLIGHT, operator="IndiGo",
                            departure="06:00", arrival="09:00", duration_hours=3.0,
                            price_inr=4900, comfort_score=6.5, source="fallback"),
            TransportOption(mode=TransportMode.TRAIN, operator="Tamil Nadu Express",
                            departure="22:30", arrival="07:40+2", duration_hours=33.17,
                            price_inr=1950, comfort_score=5.8, source="fallback"),
        ],
        hotel_options=[
            HotelOption(name="Hotel Chennai Grand", stars=2, price_per_night_inr=1100,
                        comfort_score=4.0, location_note="Egmore", source="fallback"),
            HotelOption(name="Marriott Chennai", stars=5, price_per_night_inr=11000,
                        comfort_score=9.0, location_note="OMR, IT Corridor", source="fallback"),
        ],
    ),

    # ── Mumbai → Goa ─────────────────────────────────────────────────────────
    "mumbai_goa": ScrapedData(
        source_city="Mumbai",
        destination_city="Goa",
        scrape_success=False,
        fallback_used=True,
        transport_options=[
            TransportOption(mode=TransportMode.FLIGHT, operator="IndiGo",
                            departure="07:30", arrival="08:45", duration_hours=1.25,
                            price_inr=3400, comfort_score=6.5, source="fallback"),
            TransportOption(mode=TransportMode.TRAIN, operator="Mandovi Express",
                            departure="07:10", arrival="19:20", duration_hours=12.17,
                            price_inr=1200, comfort_score=6.0, source="fallback"),
            TransportOption(mode=TransportMode.BUS, operator="Paulo Travels",
                            departure="22:00", arrival="10:00+1", duration_hours=12.0,
                            price_inr=700, comfort_score=4.5, source="fallback"),
        ],
        hotel_options=[
            HotelOption(name="Zostel Goa", stars=1, price_per_night_inr=600,
                        comfort_score=4.5, location_note="Anjuna Beach", source="fallback"),
            HotelOption(name="The Leela Goa", stars=5, price_per_night_inr=15000,
                        comfort_score=9.5, location_note="Cavelossim Beach, South Goa", source="fallback"),
            HotelOption(name="Acacia Palms Resort", stars=3, price_per_night_inr=3500,
                        comfort_score=6.5, location_note="Calangute Beach", source="fallback"),
        ],
    ),
}


def get_fallback(source: str, destination: str) -> ScrapedData:
    """
    Return cached data for a route, or generate a generic fallback
    if the exact route isn't stored.
    """
    key = f"{source.lower()}_{destination.lower()}"
    if key in FALLBACK_DB:
        return FALLBACK_DB[key]

    # Generic synthetic fallback so the system never crashes
    return ScrapedData(
        source_city=source,
        destination_city=destination,
        scrape_success=False,
        fallback_used=True,
        transport_options=[
            TransportOption(mode=TransportMode.FLIGHT, operator="Generic Airlines",
                            departure="08:00", arrival="11:00", duration_hours=3.0,
                            price_inr=5000, comfort_score=6.0, source="generic_fallback"),
            TransportOption(mode=TransportMode.TRAIN, operator="Indian Railways",
                            departure="22:00", arrival="10:00+1", duration_hours=12.0,
                            price_inr=1500, comfort_score=5.5, source="generic_fallback"),
            TransportOption(mode=TransportMode.BUS, operator="State Transport",
                            departure="20:00", arrival="06:00+1", duration_hours=10.0,
                            price_inr=600, comfort_score=3.0, source="generic_fallback"),
        ],
        hotel_options=[
            HotelOption(name="Budget Guesthouse", stars=2, price_per_night_inr=800,
                        comfort_score=3.5, source="generic_fallback"),
            HotelOption(name="Standard Hotel", stars=3, price_per_night_inr=2500,
                        comfort_score=6.0, source="generic_fallback"),
            HotelOption(name="Premium Resort", stars=5, price_per_night_inr=10000,
                        comfort_score=9.0, source="generic_fallback"),
        ],
    )
