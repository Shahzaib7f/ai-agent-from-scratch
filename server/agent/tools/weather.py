import json
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen

from pydantic import BaseModel, Field

from agent.tools.tool import Tool


class WeatherArgs(BaseModel):
    location: str = Field(
        min_length=2,
        description="City and, if needed, state or province and country, e.g. 'Lahore, Pakistan'.",
    )


WEATHER_CODES = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    56: "Light freezing drizzle",
    57: "Dense freezing drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    66: "Light freezing rain",
    67: "Heavy freezing rain",
    71: "Slight snow",
    73: "Moderate snow",
    75: "Heavy snow",
    77: "Snow grains",
    80: "Slight rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    85: "Slight snow showers",
    86: "Heavy snow showers",
    95: "Thunderstorm",
    96: "Thunderstorm with slight hail",
    99: "Thunderstorm with heavy hail",
}


def _get_json(url: str) -> dict:
    try:
        with urlopen(url, timeout=10) as response:
            body = response.read()
    except HTTPError as error:
        raise RuntimeError(f"Weather service returned HTTP {error.code}.") from error
    except (URLError, TimeoutError) as error:
        raise RuntimeError("Could not reach the weather service.") from error

    try:
        data = json.loads(body)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise RuntimeError("Weather service returned an invalid response.") from error

    if not isinstance(data, dict):
        raise RuntimeError("Weather service returned an invalid response.")
    return data


def _location_label(result: dict) -> str:
    parts = [result.get("name"), result.get("admin1"), result.get("country")]
    return ", ".join(part for part in parts if isinstance(part, str) and part)


def _resolve_location(results: list, requested: str) -> dict | None:
    query_parts = [part.strip().casefold() for part in requested.split(",") if part.strip()]
    if not query_parts:
        return None

    exact_name_matches = [
        result
        for result in results
        if str(result.get("name", "")).casefold() == query_parts[0]
    ]
    candidates = exact_name_matches or results

    def matches_qualifiers(result: dict) -> bool:
        searchable = " ".join(
            str(result.get(key, "")).casefold()
            for key in ("name", "admin1", "country", "country_code")
        )
        return all(part in searchable for part in query_parts[1:])

    matching = [result for result in candidates if matches_qualifiers(result)]
    if not exact_name_matches and not query_parts[1:] and len(results) == 1:
        matching = results

    # Open-Meteo can return duplicate entries for the same city/region/country
    # (e.g. a town and a smaller local place with the exact same label). Keep
    # the top-ranked entry per unique label so unambiguous cities resolve.
    unique_matches: list[dict] = []
    seen_labels: set[str] = set()
    for result in matching:
        label = _location_label(result).casefold()
        if label not in seen_labels:
            seen_labels.add(label)
            unique_matches.append(result)

    return unique_matches[0] if len(unique_matches) == 1 else None


def get_weather(args: WeatherArgs) -> str:
    location = args.location.strip()
    if not location:
        return "Weather lookup failed: provide a city or location."

    try:
        geocoding_query = urlencode(
            {"name": location, "count": 10, "language": "en", "format": "json"}
        )
        geocoding = _get_json(
            f"https://geocoding-api.open-meteo.com/v1/search?{geocoding_query}"
        )
        results = geocoding.get("results", [])
        if not isinstance(results, list):
            raise RuntimeError("Location service returned an invalid response.")
        results = [result for result in results if isinstance(result, dict)]
        if not results:
            return f"Could not find a location for '{location}'. Include its region or country."

        place = _resolve_location(results, location)
        if place is None:
            choices = "; ".join(
                _location_label(result)
                for result in results[:5]
                if isinstance(result, dict) and _location_label(result)
            )
            return (
                f"'{location}' is ambiguous. Please specify a region or country."
                + (f" Possible matches: {choices}." if choices else "")
            )

        latitude = place.get("latitude")
        longitude = place.get("longitude")
        if not isinstance(latitude, (int, float)) or not isinstance(
            longitude, (int, float)
        ):
            raise RuntimeError("Location service did not return valid coordinates.")

        forecast_query = urlencode(
            {
                "latitude": latitude,
                "longitude": longitude,
                "current": (
                    "temperature_2m,relative_humidity_2m,apparent_temperature,"
                    "precipitation,weather_code,wind_speed_10m"
                ),
                "timezone": "auto",
                "temperature_unit": "celsius",
                "wind_speed_unit": "kmh",
                "precipitation_unit": "mm",
            }
        )
        forecast = _get_json(
            f"https://api.open-meteo.com/v1/forecast?{forecast_query}"
        )
        current = forecast.get("current")
        if not isinstance(current, dict):
            raise RuntimeError("Weather service did not return current conditions.")

        code = current.get("weather_code")
        if not isinstance(code, int):
            raise RuntimeError("Weather service returned an invalid weather code.")
        values = (
            current.get("temperature_2m"),
            current.get("apparent_temperature"),
            current.get("relative_humidity_2m"),
            current.get("wind_speed_10m"),
            current.get("precipitation"),
        )
        if not all(isinstance(value, (int, float)) for value in values):
            raise RuntimeError("Weather service returned incomplete current conditions.")

        temperature, feels_like, humidity, wind, precipitation = values
        condition = WEATHER_CODES.get(code, f"Unknown weather condition (code {code})")
        timestamp = current.get("time")
        timezone = forecast.get("timezone")
        if not isinstance(timestamp, str) or not isinstance(timezone, str):
            raise RuntimeError("Weather service did not return a local observation time.")

        return (
            f"Open-Meteo current conditions for {_location_label(place)} at "
            f"{timestamp} ({timezone}): {condition}, {temperature:.1f} C "
            f"(feels like {feels_like:.1f} C), humidity {humidity:.0f}%, "
            f"wind {wind:.1f} km/h, precipitation {precipitation:.1f} mm."
        )
    except RuntimeError as error:
        return f"Weather lookup failed: {error}"


weather_tool = Tool(
    name="get_weather",
    description=(
        "Look up current weather conditions for a city. Provide the city and, when "
        "needed to distinguish it, its state or province and country. Do not guess "
        "the location or weather."
    ),
    args=WeatherArgs,
    execute=get_weather,
)
