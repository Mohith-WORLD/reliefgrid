from typing import Any, Dict, Tuple
import httpx

from app.config import get_settings


WMO_WEATHER_CODES: Dict[int, str] = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    80: "Slight rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    95: "Thunderstorm",
    96: "Thunderstorm with hail",
    99: "Severe thunderstorm with hail",
}


def _classify_weather_hazard(precipitation_mm: float, wind_kmh: float, weather_code: int) -> Tuple[str, str]:
    if precipitation_mm >= 15.0 or weather_code in {65, 82, 95, 96, 99} or wind_kmh >= 55.0:
        return (
            "HIGH",
            "Severe precipitation/storm signal detected. Note: Weather telemetry indicates atmospheric risk only and is combined with ground incident reports before confirming flooding.",
        )
    if precipitation_mm >= 4.0 or weather_code in {53, 55, 61, 63, 80, 81} or wind_kmh >= 35.0:
        return (
            "MODERATE",
            "Elevated rainfall/wind signal. Monitor low-lying basins alongside field incident reports.",
        )
    return (
        "LOW",
        "Mild atmospheric conditions at sensor coordinates; active flood hazard relies on ground incident reports and drainage state.",
    )


async def fetch_weather_for_location(
    latitude: float,
    longitude: float,
    simulated_override: bool = False,
) -> Dict[str, Any]:
    """
    Fetch current weather conditions from Open-Meteo (no API key required).
    Falls back cleanly to a clearly labelled simulated weather observation if unreachable.
    """
    settings = get_settings()

    if not simulated_override:
        try:
            async with httpx.AsyncClient(timeout=settings.external_api_timeout_seconds) as client:
                response = await client.get(
                    settings.open_meteo_url,
                    params={
                        "latitude": latitude,
                        "longitude": longitude,
                        "current": "temperature_2m,precipitation,rain,weather_code,wind_speed_10m",
                        "timezone": "auto",
                    },
                )
                response.raise_for_status()
                data = response.json()
                current = data.get("current", {})
                temp_c = float(current.get("temperature_2m", 28.0))
                precip_mm = float(current.get("precipitation", 0.0))
                rain_mm = float(current.get("rain", precip_mm))
                wind_kmh = float(current.get("wind_speed_10m", 12.0))
                code = int(current.get("weather_code", 3))
                condition = WMO_WEATHER_CODES.get(code, f"WMO Code {code}")
                risk_level, note = _classify_weather_hazard(precip_mm, wind_kmh, code)

                return {
                    "source": "open_meteo_live",
                    "is_simulated": False,
                    "latitude": latitude,
                    "longitude": longitude,
                    "temperature_c": temp_c,
                    "precipitation_mm": precip_mm,
                    "rain_mm": rain_mm,
                    "wind_speed_kmh": wind_kmh,
                    "weather_code": code,
                    "condition": condition,
                    "atmospheric_risk": risk_level,
                    "advisory": note,
                    "observed_at": current.get("time"),
                }
        except Exception as exc:
            fallback_reason = f"Open-Meteo unavailable ({type(exc).__name__}); using simulated monsoon telemetry."
    else:
        fallback_reason = "Simulated monsoon flood scenario telemetry active."

    # Clearly labelled simulated fallback
    precip_mm = 28.4
    wind_kmh = 46.5
    code = 82
    risk_level, note = _classify_weather_hazard(precip_mm, wind_kmh, code)
    return {
        "source": "simulated_fallback",
        "is_simulated": True,
        "latitude": latitude,
        "longitude": longitude,
        "temperature_c": 26.2,
        "precipitation_mm": precip_mm,
        "rain_mm": 28.4,
        "wind_speed_kmh": wind_kmh,
        "weather_code": code,
        "condition": WMO_WEATHER_CODES[code],
        "atmospheric_risk": risk_level,
        "advisory": f"{fallback_reason} {note}",
        "observed_at": None,
    }
