import os
from datetime import datetime
from typing import Any

import httpx
import logfire
import pytz

ow_token = os.getenv("openweathermap_token")

client = httpx.AsyncClient()

OPENWEATHERMAP_URL = "https://api.openweathermap.org/data/2.5/weather/"

WEATHER_EMOJIS = {
    "clear": "🌞",
    "rain": "🌧",
    "clouds": "⛅️",
    "snow": "❄️",
    "extreme": "⛈",
    "tornado": "🌪",
    "thunder": "⚡",
    "mist": "🌫",
    "drizzle": "🌧",
    "haze": "🌫",
    "fog": "🌫",
}


class WeatherResponseError(ValueError):
    pass


def get_timezone(city: str) -> str:
    city = city.replace(" ", "_").lower()
    if "," in city:
        city = city.split(",")[0]

    for timezone in pytz.all_timezones:
        if city in timezone.lower():
            return timezone
        elif city == "dallas":
            return "America/Chicago"

    return "UTC"


def get_sun_times(data: dict[str, Any], city: str) -> tuple:
    tz_name = get_timezone(city)
    tz = pytz.timezone(tz_name)
    sunrise = datetime.fromtimestamp(data["sunrise"], tz).strftime("%H:%M")
    sunset = datetime.fromtimestamp(data["sunset"], tz).strftime("%H:%M")
    return sunrise, sunset


async def get_klima(city_name: str = "Amsterdam,nl") -> str:
    params = {
        "q": city_name,
        "APPID": ow_token,
        "units": "metric",
    }
    r = await client.get(OPENWEATHERMAP_URL, params=params)
    msg = "No pudimos conseguir el clima"

    if r.status_code != 200:
        return msg

    data = r.json()
    if not data:
        return msg

    try:
        name = data["name"]
        conditions = data["weather"][0]
        weather = conditions["main"]
        description = conditions["description"]
        main = data["main"]
        temp, humidity = main["temp"], main["humidity"]
        temp_max, temp_min = main["temp_max"], main["temp_min"]
    except (KeyError, IndexError, TypeError) as e:
        raise WeatherResponseError("Missing or malformed weather data") from e
    if not isinstance(name, str) or not isinstance(weather, str) or not isinstance(description, str):
        raise WeatherResponseError("Expected text location and weather conditions")

    try:
        sunrise_time, sunset_time = get_sun_times(data["sys"], name)
    except (KeyError, TypeError, ValueError, OverflowError, OSError) as e:
        logfire.warn(f"error in astral time calculation: {e}")
        sunrise_time = "?"
        sunset_time = "?"

    weather = weather.lower()
    weather_emoji = WEATHER_EMOJIS.get(weather, weather)
    return (
        f"*Clima en {name}* {weather_emoji} \n"
        f"{weather.capitalize()}: {description.capitalize()}\n"
        f"Temp {temp} °C humedad {humidity}%\n"
        f"Max {temp_max} °C Min {temp_min} °C\n"
        f"Sunrise: {sunrise_time} Sunset: {sunset_time}\n"
    )
