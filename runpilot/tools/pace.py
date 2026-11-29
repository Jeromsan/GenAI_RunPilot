"""Pace arithmetic independent of the language model."""

import math


def calculate_pace(distance_km: float, duration_seconds: float) -> dict[str, float | str]:
    for name, value in (("distance_km", distance_km), ("duration_seconds", duration_seconds)):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
            raise ValueError(f"{name} must be a positive finite number")
    if distance_km > 1000 or duration_seconds > 7 * 24 * 3600:
        raise ValueError("distance or duration exceeds supported range")
    seconds = duration_seconds / distance_km
    rounded = round(seconds)
    return {"pace_seconds_per_km": seconds,
            "pace_min_per_km": f"{rounded // 60}:{rounded % 60:02d}",
            "speed_km_h": 3600 * distance_km / duration_seconds}
