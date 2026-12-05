"""OpenWeatherMap API client and response parsers."""

from collections import defaultdict
from datetime import datetime, timedelta, timezone
import json
from typing import Any, Dict, List, Optional
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from weather_app.india_locations import resolve_city_query
from weather_app.models import (
    CurrentWeather,
    DailySummary,
    ForecastItem,
    WeatherReport,
)

BASE_URL = "https://api.openweathermap.org/data/2.5"
DEFAULT_TIMEOUT_SECONDS = 12


class OpenWeatherError(Exception):
    """Raised when an OpenWeather API request fails or returns invalid data."""


def degrees_to_compass(degrees: Optional[int]) -> str:
    """Convert wind direction in degrees (0-360) to a 16-point compass label."""
    if degrees is None:
        return "N/A"
    directions = [
        "N", "NNE", "NE", "ENE",
        "E", "ESE", "SE", "SSE",
        "S", "SSW", "SW", "WSW",
        "W", "WNW", "NW", "NNW",
    ]
    index = round((degrees % 360) / 22.5) % 16
    return directions[index]


def format_local_time(utc_timestamp: int, timezone_offset_seconds: int, fmt: str = "%I:%M %p") -> str:
    """Format a UTC UNIX timestamp into the city's local time."""
    tz = timezone(timedelta(seconds=timezone_offset_seconds))
    dt = datetime.fromtimestamp(utc_timestamp, tz=timezone.utc).astimezone(tz)
    return dt.strftime(fmt).lstrip("0") if fmt.startswith("%I") else dt.strftime(fmt)


def format_utc_offset(timezone_offset_seconds: int) -> str:
    """Format a timezone offset in seconds as UTC+HH:MM or UTC-HH:MM."""
    sign = "+" if timezone_offset_seconds >= 0 else "-"
    total_minutes = abs(timezone_offset_seconds) // 60
    hours, minutes = divmod(total_minutes, 60)
    return f"UTC{sign}{hours:02d}:{minutes:02d}"


def format_daylight_duration(sunrise_utc: int, sunset_utc: int) -> str:
    """Return human-readable daylight duration between sunrise and sunset."""
    if sunset_utc <= sunrise_utc:
        return "N/A"
    total_minutes = (sunset_utc - sunrise_utc) // 60
    hours, minutes = divmod(total_minutes, 60)
    return f"{hours}h {minutes:02d}m"


def get_weather_glyph(icon_code: str, condition_main: str = "") -> str:
    """Map an OpenWeather icon code or condition to a Unicode weather symbol."""
    prefix = (icon_code or "")[:2]
    is_night = (icon_code or "").endswith("n")
    mapping = {
        "01": "🌙" if is_night else "☀️",
        "02": "☁️" if is_night else "⛅",
        "03": "☁️",
        "04": "☁️",
        "09": "🌧️",
        "10": "🌦️" if not is_night else "🌧️",
        "11": "⛈️",
        "13": "❄️",
        "50": "🌫️",
    }
    if prefix in mapping:
        return mapping[prefix]
    cond = condition_main.lower()
    if "thunder" in cond:
        return "⛈️"
    if "rain" in cond or "drizzle" in cond:
        return "🌧️"
    if "snow" in cond:
        return "❄️"
    if "cloud" in cond:
        return "☁️"
    if "clear" in cond:
        return "☀️"
    return "🌤️"


class OpenWeatherClient:
    """Client for OpenWeatherMap Current Weather and 5-Day/3-Hour Forecast APIs."""

    def __init__(self, timeout: int = DEFAULT_TIMEOUT_SECONDS) -> None:
        self.timeout = timeout

    def _request_json(self, endpoint: str, params: Dict[str, Any]) -> Dict[str, Any]:
        """Perform a GET request and return parsed JSON."""
        query = urlencode(params)
        url = f"{BASE_URL}/{endpoint}?{query}"
        req = Request(url, headers={"User-Agent": "SkyCastWeatherApp/1.0"})
        try:
            with urlopen(req, timeout=self.timeout) as resp:
                raw = resp.read().decode("utf-8")
                return json.loads(raw)
        except HTTPError as exc:
            error_msg = self._extract_api_error_message(exc)
            if exc.code == 401:
                raise OpenWeatherError(
                    "Invalid OpenWeather API key (401). Please verify your API key and ensure it is activated."
                ) from exc
            if exc.code == 404:
                raise OpenWeatherError(
                    f"City not found (404). Check the spelling or try 'City, CountryCode' (e.g. 'Paris, FR')."
                ) from exc
            if exc.code == 429:
                raise OpenWeatherError(
                    "API rate limit exceeded (429). Please wait a minute and try again."
                ) from exc
            raise OpenWeatherError(
                f"OpenWeather API returned HTTP {exc.code}: {error_msg}"
            ) from exc
        except URLError as exc:
            raise OpenWeatherError(
                f"Network error while contacting OpenWeatherMap: {exc.reason}"
            ) from exc
        except TimeoutError as exc:
            raise OpenWeatherError(
                "Request timed out while contacting OpenWeatherMap. Please try again."
            ) from exc
        except json.JSONDecodeError as exc:
            raise OpenWeatherError(
                "Received malformed JSON from OpenWeatherMap."
            ) from exc

    @staticmethod
    def _extract_api_error_message(exc: HTTPError) -> str:
        try:
            body = exc.read().decode("utf-8", errors="replace")
            parsed = json.loads(body)
            if isinstance(parsed, dict) and "message" in parsed:
                return str(parsed["message"])
        except Exception:
            pass
        return exc.reason or "Unknown HTTP error"

    def fetch_weather_report(
        self,
        city: str,
        api_key: str,
        units: str = "metric",
    ) -> WeatherReport:
        """Fetch both current weather and 5-day/3-hour forecast for a city."""
        clean_city = resolve_city_query(city)
        clean_key = api_key.strip()
        if not clean_city:
            raise OpenWeatherError("Please select or enter a city name.")
        if not clean_key:
            raise OpenWeatherError(
                "Please enter your OpenWeather API key before searching."
            )
        if units not in ("metric", "imperial"):
            units = "metric"

        params = {
            "q": clean_city,
            "appid": clean_key,
            "units": units,
        }
        current_payload = self._request_json("weather", params)
        forecast_payload = self._request_json("forecast", params)

        current = parse_current_weather(current_payload)
        hourly = parse_forecast_items(forecast_payload)
        daily = aggregate_daily_forecasts(hourly, current.timezone_offset)

        return WeatherReport(
            current=current,
            hourly_forecasts=hourly,
            daily_forecasts=daily,
            units=units,
        )


def parse_current_weather(data: Dict[str, Any]) -> CurrentWeather:
    """Parse OpenWeather /data/2.5/weather JSON into CurrentWeather."""
    try:
        weather_list = data.get("weather") or [{}]
        weather_info = weather_list[0]
        main = data["main"]
        wind = data.get("wind", {})
        clouds = data.get("clouds", {})
        sys_info = data.get("sys", {})
        coord = data.get("coord", {})
        rain = data.get("rain", {})
        snow = data.get("snow", {})

        return CurrentWeather(
            city=str(data.get("name", "Unknown")),
            country=str(sys_info.get("country", "")),
            latitude=float(coord.get("lat", 0.0)),
            longitude=float(coord.get("lon", 0.0)),
            temperature=float(main["temp"]),
            feels_like=float(main.get("feels_like", main["temp"])),
            temp_min=float(main.get("temp_min", main["temp"])),
            temp_max=float(main.get("temp_max", main["temp"])),
            pressure=int(main.get("pressure", 0)),
            humidity=int(main.get("humidity", 0)),
            visibility_meters=int(data["visibility"]) if data.get("visibility") is not None else None,
            wind_speed=float(wind.get("speed", 0.0)),
            wind_deg=int(wind["deg"]) if wind.get("deg") is not None else None,
            wind_gust=float(wind["gust"]) if wind.get("gust") is not None else None,
            clouds_pct=int(clouds.get("all", 0)),
            condition_main=str(weather_info.get("main", "Unknown")),
            condition_description=str(weather_info.get("description", "N/A")).title(),
            icon_code=str(weather_info.get("icon", "01d")),
            sunrise_utc=int(sys_info.get("sunrise", 0)),
            sunset_utc=int(sys_info.get("sunset", 0)),
            timezone_offset=int(data.get("timezone", 0)),
            observed_utc=int(data.get("dt", 0)),
            sea_level=int(main["sea_level"]) if main.get("sea_level") is not None else None,
            ground_level=int(main["grnd_level"]) if main.get("grnd_level") is not None else None,
            rain_1h_mm=float(rain["1h"]) if rain.get("1h") is not None else None,
            snow_1h_mm=float(snow["1h"]) if snow.get("1h") is not None else None,
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise OpenWeatherError(f"Unexpected current weather response format: {exc}") from exc


def parse_forecast_items(data: Dict[str, Any]) -> List[ForecastItem]:
    """Parse OpenWeather /data/2.5/forecast JSON into a list of ForecastItem."""
    items: List[ForecastItem] = []
    raw_list = data.get("list")
    if not isinstance(raw_list, list):
        return items

    for entry in raw_list:
        try:
            weather_info = (entry.get("weather") or [{}])[0]
            main = entry["main"]
            wind = entry.get("wind", {})
            clouds = entry.get("clouds", {})
            rain = entry.get("rain", {})
            snow = entry.get("snow", {})
            items.append(
                ForecastItem(
                    dt_utc=int(entry["dt"]),
                    temperature=float(main["temp"]),
                    feels_like=float(main.get("feels_like", main["temp"])),
                    temp_min=float(main.get("temp_min", main["temp"])),
                    temp_max=float(main.get("temp_max", main["temp"])),
                    pressure=int(main.get("pressure", 0)),
                    humidity=int(main.get("humidity", 0)),
                    wind_speed=float(wind.get("speed", 0.0)),
                    wind_deg=int(wind["deg"]) if wind.get("deg") is not None else None,
                    clouds_pct=int(clouds.get("all", 0)),
                    pop=float(entry.get("pop", 0.0)),
                    condition_main=str(weather_info.get("main", "Unknown")),
                    condition_description=str(weather_info.get("description", "N/A")).title(),
                    icon_code=str(weather_info.get("icon", "01d")),
                    rain_3h_mm=float(rain["3h"]) if rain.get("3h") is not None else None,
                    snow_3h_mm=float(snow["3h"]) if snow.get("3h") is not None else None,
                )
            )
        except (KeyError, TypeError, ValueError):
            continue
    return items


def aggregate_daily_forecasts(
    items: List[ForecastItem],
    timezone_offset: int,
) -> List[DailySummary]:
    """Group 3-hour forecast items into daily summaries in the city's local timezone."""
    if not items:
        return []

    tz = timezone(timedelta(seconds=timezone_offset))
    grouped: Dict[str, List[ForecastItem]] = defaultdict(list)

    for item in items:
        local_dt = datetime.fromtimestamp(item.dt_utc, tz=timezone.utc).astimezone(tz)
        date_key = local_dt.strftime("%Y-%m-%d")
        grouped[date_key].append(item)

    now_local = datetime.now(tz=timezone.utc).astimezone(tz).date()
    summaries: List[DailySummary] = []

    for date_key in sorted(grouped.keys()):
        day_items = grouped[date_key]
        local_date = datetime.strptime(date_key, "%Y-%m-%d").date()
        if local_date == now_local:
            day_label = f"Today ({local_date.strftime('%b %d')})"
        elif local_date == now_local + timedelta(days=1):
            day_label = f"Tomorrow ({local_date.strftime('%b %d')})"
        else:
            day_label = local_date.strftime("%a, %b %d")

        # Choose representative midday item (closest to 12:00 local) for condition & icon
        rep_item = min(
            day_items,
            key=lambda it: abs(
                datetime.fromtimestamp(it.dt_utc, tz=timezone.utc).astimezone(tz).hour - 12
            ),
        )

        temp_min = min(it.temp_min for it in day_items)
        temp_max = max(it.temp_max for it in day_items)
        avg_humidity = round(sum(it.humidity for it in day_items) / len(day_items))
        max_pop_pct = round(max(it.pop for it in day_items) * 100)
        avg_wind = round(sum(it.wind_speed for it in day_items) / len(day_items), 1)

        summaries.append(
            DailySummary(
                date_key=date_key,
                day_label=day_label,
                temp_min=temp_min,
                temp_max=temp_max,
                condition_main=rep_item.condition_main,
                condition_description=rep_item.condition_description,
                icon_code=rep_item.icon_code,
                avg_humidity=avg_humidity,
                max_pop_pct=max_pop_pct,
                avg_wind_speed=avg_wind,
                hourly_items=day_items,
            )
        )

    return summaries[:6]


def create_sample_weather_report(city: str = "New Delhi, IN", units: str = "metric") -> WeatherReport:
    """Create a realistic sample WeatherReport for UI preview when no API key is set yet."""
    now_utc = int(datetime.now(tz=timezone.utc).timestamp())
    tz_offset = 19800  # +05:30
    is_imperial = units == "imperial"
    temp = 79.0 if is_imperial else 26.1
    feels = 81.5 if is_imperial else 27.5
    wind = 8.5 if is_imperial else 3.8

    city_name = city.split(",")[0].strip() or "New Delhi"
    country = city.split(",")[1].strip() if "," in city else "IN"

    current = CurrentWeather(
        city=city_name,
        country=country,
        latitude=28.6139,
        longitude=77.2090,
        temperature=temp,
        feels_like=feels,
        temp_min=temp - 3.0,
        temp_max=temp + 4.0,
        pressure=1014,
        humidity=54,
        visibility_meters=8000,
        wind_speed=wind,
        wind_deg=315,
        wind_gust=wind + 2.2,
        clouds_pct=20,
        condition_main="Clear",
        condition_description="Partly Cloudy (Sample Preview)",
        icon_code="02d",
        sunrise_utc=now_utc - 18000,
        sunset_utc=now_utc + 21600,
        timezone_offset=tz_offset,
        observed_utc=now_utc,
        sea_level=1014,
        ground_level=990,
    )

    sample_conditions = [
        ("Clear", "Clear Sky", "01d", 0.0, 0.0),
        ("Clouds", "Few Clouds", "02d", 0.1, 1.0),
        ("Clouds", "Scattered Clouds", "03n", 0.15, -2.5),
        ("Clear", "Clear Night", "01n", 0.05, -4.5),
        ("Rain", "Light Rain", "10d", 0.65, -1.5),
        ("Clouds", "Broken Clouds", "04d", 0.25, 2.0),
        ("Thunderstorm", "Scattered Storms", "11d", 0.8, 0.5),
        ("Clear", "Sunny", "01d", 0.0, 3.0),
    ]

    hourly: List[ForecastItem] = []
    for idx in range(40):
        cond_main, cond_desc, icon, pop, delta = sample_conditions[idx % len(sample_conditions)]
        t_val = round(temp + delta, 1)
        hourly.append(
            ForecastItem(
                dt_utc=now_utc + (idx + 1) * 10800,
                temperature=t_val,
                feels_like=t_val + 1.0,
                temp_min=t_val - 1.5,
                temp_max=t_val + 1.5,
                pressure=1012 + (idx % 5),
                humidity=50 + (idx % 20),
                wind_speed=wind,
                wind_deg=(300 + idx * 15) % 360,
                clouds_pct=20 + (idx % 60),
                pop=pop,
                condition_main=cond_main,
                condition_description=cond_desc,
                icon_code=icon,
            )
        )

    daily = aggregate_daily_forecasts(hourly, tz_offset)
    return WeatherReport(
        current=current,
        hourly_forecasts=hourly,
        daily_forecasts=daily,
        units=units,
    )
