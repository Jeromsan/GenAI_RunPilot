"""Daily weather forecast via Open-Meteo."""

import math
from datetime import date as Date, timedelta
from typing import Any

import requests


FORECAST_URL = "https://api.open-meteo.com/v1/forecast"


def get_weather(latitude: float, longitude: float, date: str, *,
                session: Any = requests, today: Date | None = None) -> dict[str, Any]:
    for name, value, limit in (("latitude", latitude, 90), ("longitude", longitude, 180)):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or abs(value) > limit:
            raise ValueError(f"{name} is out of range")
    try:
        target = Date.fromisoformat(date)
    except (TypeError, ValueError) as exc:
        raise ValueError("date must be YYYY-MM-DD") from exc
    current = today or Date.today()
    if not current <= target <= current + timedelta(days=15):
        raise ValueError("date must be within the next 16 forecast days")
    try:
        response = session.get(FORECAST_URL, params={
            "latitude": latitude, "longitude": longitude,
            "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max,weather_code",
            "timezone": "auto", "start_date": date, "end_date": date,
        }, timeout=10)
        response.raise_for_status()
        payload = response.json()
        daily = payload["daily"]
        if daily["time"] != [date]:
            raise ValueError("forecast date missing in API response")
        return {"date": date, "latitude": latitude, "longitude": longitude,
                "timezone": payload.get("timezone"),
                "temperature_min_c": daily["temperature_2m_min"][0],
                "temperature_max_c": daily["temperature_2m_max"][0],
                "precipitation_probability_max_pct": daily["precipitation_probability_max"][0],
                "weather_code": daily["weather_code"][0],
                "source": "Open-Meteo"}
    except requests.RequestException as exc:
        raise RuntimeError("Open-Meteo is unavailable") from exc
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise RuntimeError("Invalid Open-Meteo response") from exc
