"""Current city weather from OpenWeather (metric, no GPS lookup)."""
from datetime import datetime, timezone
from math import isfinite

from .core import Skill, SkillInputError, SkillUnavailableError
from .http import get_api_key, get_json, plain_text

GEOCODE_URL = "https://api.openweathermap.org/geo/1.0/direct"
WEATHER_URL = "https://api.openweathermap.org/data/2.5/weather"


def _number(value):
    if isinstance(value, (float, int)) and not isinstance(value, bool) and isfinite(value):
        return value
    return None


def run(arguments: str) -> str:
    city = arguments.strip()
    if not city or len(city) > 120 or not city.isprintable():
        raise SkillInputError("Enter a city name, optionally with its country code.")
    key = get_api_key("OPENWEATHER_API_KEY")
    places = get_json(GEOCODE_URL, {"q": city, "limit": 1, "appid": key}, provider="OpenWeather")
    if not isinstance(places, list):
        raise SkillUnavailableError("OpenWeather returned an unexpected location response.")
    if not places:
        raise SkillUnavailableError("City not found. Try a nearby city or add its country code (e.g. Kolkata,IN).")
    place = places[0]
    if not isinstance(place, dict):
        raise SkillUnavailableError("OpenWeather returned an unexpected location response.")
    lat, lon = _number(place.get("lat")), _number(place.get("lon"))
    name = plain_text(place.get("name"), 100)
    if not name or lat is None or lon is None or not -90 <= lat <= 90 or not -180 <= lon <= 180:
        raise SkillUnavailableError("OpenWeather returned incomplete location data.")
    location = ", ".join(dict.fromkeys(part for part in (
        name, plain_text(place.get("state"), 100), plain_text(place.get("country"), 20)
    ) if part))
    data = get_json(WEATHER_URL, {"lat": lat, "lon": lon, "appid": key, "units": "metric", "lang": "en"},
                    provider="OpenWeather")
    if not isinstance(data, dict):
        raise SkillUnavailableError("OpenWeather returned an unexpected weather response.")
    main, conditions = data.get("main"), data.get("weather")
    if not isinstance(main, dict) or not isinstance(conditions, list) or not conditions or not isinstance(conditions[0], dict):
        raise SkillUnavailableError("OpenWeather returned incomplete weather data.")
    temp = _number(main.get("temp"))
    description = plain_text(conditions[0].get("description"), 100)
    if temp is None or not description:
        raise SkillUnavailableError("OpenWeather returned incomplete weather data.")

    lines = [f"Current weather — {location}", f"  Temperature: {temp:g} °C", f"  Conditions: {description}"]
    feels = _number(main.get("feels_like"))
    humidity = _number(main.get("humidity"))
    wind = data.get("wind")
    speed = _number(wind.get("speed")) if isinstance(wind, dict) else None
    if feels is not None:
        lines.append(f"  Feels like: {feels:g} °C")
    if humidity is not None and 0 <= humidity <= 100:
        lines.append(f"  Humidity: {humidity:g}%")
    if speed is not None and speed >= 0:
        lines.append(f"  Wind: {speed:.1f} m/s ({speed * 3.6:.1f} km/h)")
    timestamp = _number(data.get("dt"))
    if timestamp is not None:
        try:
            observed = datetime.fromtimestamp(timestamp, timezone.utc)
            lines.append(f"  Data time: {observed:%Y-%m-%d %H:%M} UTC")
        except (ValueError, OverflowError, OSError):
            pass
    lines.append("Source: OpenWeather — https://openweathermap.org/")
    return "\n".join(lines)


SKILL = Skill(
    name="weather",
    description="Current weather by city: temperature, conditions, humidity and wind.",
    usage="weather <city[,country]>",
    handler=run,
)
