"""Time-of-day and weather suggestions (bonus). Weather comes from Open-Meteo (free, no key).

If the weather service cannot be reached, suggestions fall back to the time of day alone.
"""

import time
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

from app.core.config import settings
from app.core.constants import CITY_CENTRES

IST = timezone(timedelta(hours=5, minutes=30))  # every supported city is on India time
WEATHER_TTL = 1800  # seconds a good answer is reused
FAILURE_TTL = 300  # seconds before a failed lookup is retried
_cache: dict[str, tuple[float, dict[str, Any] | None]] = {}


def now_ist() -> datetime:
    return datetime.now(IST)


def daypart(now: datetime) -> str:
    hour = now.hour
    if 5 <= hour < 11:
        return "breakfast"
    if 11 <= hour < 15:
        return "lunch"
    if 15 <= hour < 18:
        return "snack time"
    if 18 <= hour < 23:
        return "dinner"
    return "late night"


def sky_from_code(code: int) -> str:
    """WMO weather code -> a word."""
    if code in (45, 48):
        return "foggy"
    if 51 <= code <= 67 or 80 <= code <= 82 or code >= 95:
        return "rainy"
    if 71 <= code <= 77 or code in (85, 86):
        return "snowy"
    if code in (0, 1):
        return "clear"
    return "cloudy"


async def get_weather(city: str) -> dict[str, Any] | None:
    """{"temp_c": 24.0, "sky": "rainy"} or None. Never raises."""
    if not settings.weather_enabled or city not in CITY_CENTRES:
        return None
    hit = _cache.get(city)
    if hit is not None and time.monotonic() < hit[0]:
        return hit[1]
    lat, lng = CITY_CENTRES[city]
    result: dict[str, Any] | None = None
    try:
        async with httpx.AsyncClient(timeout=2.5) as client:
            r = await client.get(
                "https://api.open-meteo.com/v1/forecast",
                params={
                    "latitude": lat,
                    "longitude": lng,
                    "current": "temperature_2m,weather_code",
                },
            )
            r.raise_for_status()
            current = r.json()["current"]
            result = {
                "temp_c": float(current["temperature_2m"]),
                "sky": sky_from_code(int(current["weather_code"])),
            }
    except (httpx.HTTPError, KeyError, ValueError, TypeError):
        result = None
    ttl = WEATHER_TTL if result else FAILURE_TTL
    _cache[city] = (time.monotonic() + ttl, result)
    return result


def _ideas(part: str, weather: dict[str, Any] | None) -> list[tuple[str, str]]:
    """(chip label, what to ask Genie) pairs."""
    sky = weather["sky"] if weather else ""
    temp = weather["temp_c"] if weather else 25.0
    ideas: list[tuple[str, str]] = []
    if sky == "rainy":
        ideas.append(("Rainy-day comfort", "something hot and comforting for this rainy weather"))
    elif temp >= 33:
        ideas.append(("Beat the heat", "something cool and refreshing, it is very hot today"))
    elif temp <= 16:
        ideas.append(("Warm me up", "something warm and hearty, it is cold today"))
    by_part = {
        "breakfast": ("Breakfast", "a good breakfast"),
        "lunch": ("Lunch", "a satisfying lunch"),
        "snack time": ("Evening snack", "a tasty snack with chai"),
        "dinner": ("Dinner", "a nice dinner"),
        "late night": ("Late-night bite", "a light late-night bite"),
    }
    label, ask = by_part[part]
    ideas.append((label, ask))
    return ideas


def build_context(city: str, now: datetime, weather: dict[str, Any] | None) -> dict[str, Any]:
    part = daypart(now)
    ideas = _ideas(part, weather)
    where = f"{city}, " if city else ""
    clock = now.strftime("%I:%M %p").lstrip("0")
    if weather:
        weather_text = f" It is {weather['sky']} and {weather['temp_c']:.0f} C in {city}."
    else:
        weather_text = ""
    hint = (
        f"Local time: {clock} ({part}).{weather_text} Use this only when the user has no clear "
        f"preference: suggest food that fits the moment. Do not mention the time or weather "
        f"otherwise."
    )
    return {
        "city": city,
        "daypart": part,
        "time": f"{where}{clock}",
        "weather": weather,
        "hint": hint,
        "chips": [{"label": lab, "ask": ask} for lab, ask in ideas],
    }


async def context_for(city: str, now: datetime | None = None) -> dict[str, Any]:
    return build_context(city, now or now_ist(), await get_weather(city))
