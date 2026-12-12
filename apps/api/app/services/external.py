"""Free outside data: public holidays (Nager.Date) and weather (Open-Meteo).

Both are optional inputs. If a service is down, the forecast continues without that
adjustment and says so. Results are cached in memory for a few hours.
"""

import time
from datetime import date

import httpx

_cache: dict[str, tuple[float, object]] = {}
TTL_SECONDS = 6 * 60 * 60


STALE_OK_SECONDS = 48 * 60 * 60  # if a service is down, a forecast up to 2 days old still helps


def _cached(key: str, fetch):
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < TTL_SECONDS:
        return hit[1]
    last_error: Exception | None = None
    for attempt in range(2):  # one quick retry: free services sometimes drop a request
        try:
            value = fetch()
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            time.sleep(0.5 * (attempt + 1))
            continue
        _cache[key] = (time.time(), value)
        return value
    if hit and time.time() - hit[0] < STALE_OK_SECONDS:
        return hit[1]  # the last good answer
    raise last_error  # type: ignore[misc]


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
        signals.notes.append("Holiday calendar unreachable now; no holiday adjustment today.")
    try:
        signals.rain = rain_chance(restaurant.latitude, restaurant.longitude, restaurant.timezone)
    except Exception:
        signals.notes.append("Weather forecast unreachable right now, so no rain adjustment today.")
    return signals
