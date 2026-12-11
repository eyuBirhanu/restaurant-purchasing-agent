"""Free outside data: public holidays (Nager.Date) and weather (Open-Meteo).

Both are optional inputs. If a service is down, the forecast continues without that
adjustment and says so. Results are cached in memory for a few hours.
"""

import time
from datetime import date

import httpx

_cache: dict[str, tuple[float, object]] = {}
TTL_SECONDS = 6 * 60 * 60


def _cached(key: str, fetch):
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < TTL_SECONDS:
        return hit[1]
    value = fetch()
    _cache[key] = (time.time(), value)
    return value


def public_holidays(country_code: str, year: int) -> dict[date, str]:
    """{date: name}. Source: https://date.nager.at (free, no key)."""

    def fetch():
        url = f"https://date.nager.at/api/v3/PublicHolidays/{year}/{country_code}"
        response = httpx.get(url, timeout=8)
        response.raise_for_status()
        return {date.fromisoformat(h["date"]): h["name"] for h in response.json()}

    return _cached(f"holidays:{country_code}:{year}", fetch)


def rain_chance(latitude: float, longitude: float, timezone: str) -> dict[date, int]:
    """{date: max precipitation probability %} for the next 7 days. Source: open-meteo.com."""

    def fetch():
        response = httpx.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": latitude,
                "longitude": longitude,
                "timezone": timezone,
                "daily": "precipitation_probability_max",
                "forecast_days": 7,
            },
            timeout=8,
        )
        response.raise_for_status()
        daily = response.json()["daily"]
        return {
            date.fromisoformat(d): int(p or 0)
            for d, p in zip(daily["time"], daily["precipitation_probability_max"], strict=False)
        }

    return _cached(f"rain:{latitude}:{longitude}", fetch)


class Signals:
    """What the forecast knows about the coming days. Tests pass a fixed instance."""

    def __init__(
        self,
        holidays: dict[date, str] | None = None,
        rain: dict[date, int] | None = None,
        notes: list[str] | None = None,
    ):
        self.holidays = holidays or {}
        self.rain = rain or {}
        self.notes = notes or []


def live_signals(restaurant, start: date, end: date) -> Signals:
    signals = Signals()
    try:
        for year in {start.year, end.year}:
            signals.holidays.update(public_holidays(restaurant.country_code, year))
    except Exception:
        signals.notes.append("Holiday data unavailable; no holiday adjustment applied.")
    try:
        signals.rain = rain_chance(restaurant.latitude, restaurant.longitude, restaurant.timezone)
    except Exception:
        signals.notes.append("Weather data unavailable; no weather adjustment applied.")
    return signals
