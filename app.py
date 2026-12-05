"""WSGI web application entry point for Render and local web hosting."""

from dataclasses import asdict
import json
import os
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Tuple
from urllib.parse import parse_qs
from wsgiref.simple_server import make_server

from weather_app.api import (
    OpenWeatherClient,
    OpenWeatherError,
    create_sample_weather_report,
    degrees_to_compass,
    format_daylight_duration,
    format_local_time,
    format_utc_offset,
)
from weather_app.config import parse_env_file
from weather_app.india_locations import (
    ALL_STATES_OPTION,
    INDIA_STATES_AND_CITIES,
    INTERNATIONAL_CITIES,
    INTERNATIONAL_OPTION,
    get_all_states,
)
from weather_app.models import WeatherReport

WEB_DIR = Path(__file__).resolve().parent / "web"
ROOT_DIR = Path(__file__).resolve().parent

MIME_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
}


def _get_server_api_key() -> str:
    env_key = os.environ.get("OPENWEATHER_API_KEY", "").strip()
    if env_key:
        return env_key
    dot_env = parse_env_file(ROOT_DIR / ".env")
    return dot_env.get("OPENWEATHER_API_KEY", "").strip()


def serialize_weather_report(report: WeatherReport) -> Dict[str, Any]:
    """Convert WeatherReport into a JSON-ready dict with formatted display fields."""
    c = report.current
    tz = c.timezone_offset
    hourly_out: List[Dict[str, Any]] = []
    for item in report.hourly_forecasts:
        item_dict = asdict(item)
        item_dict["local_time"] = format_local_time(item.dt_utc, tz, "%I %p")
        item_dict["pop_pct"] = round(item.pop * 100)
        hourly_out.append(item_dict)

    daily_out: List[Dict[str, Any]] = []
    for day in report.daily_forecasts:
        day_hourly = []
        for item in day.hourly_items:
            d_item = asdict(item)
            d_item["local_time"] = format_local_time(item.dt_utc, tz, "%I %p")
            d_item["pop_pct"] = round(item.pop * 100)
            day_hourly.append(d_item)
        daily_out.append(
            {
                "date_key": day.date_key,
                "day_label": day.day_label,
                "temp_min": day.temp_min,
                "temp_max": day.temp_max,
                "condition_main": day.condition_main,
                "condition_description": day.condition_description,
                "icon_code": day.icon_code,
                "avg_humidity": day.avg_humidity,
                "max_pop_pct": day.max_pop_pct,
                "avg_wind_speed": day.avg_wind_speed,
                "hourly_items": day_hourly,
            }
        )

    current_dict = asdict(c)
    current_dict["observed_local"] = format_local_time(c.observed_utc, tz, "%a, %b %d • %I:%M %p")
    current_dict["sunrise_local"] = format_local_time(c.sunrise_utc, tz) if c.sunrise_utc else "N/A"
    current_dict["sunset_local"] = format_local_time(c.sunset_utc, tz) if c.sunset_utc else "N/A"
    current_dict["daylight_duration"] = format_daylight_duration(c.sunrise_utc, c.sunset_utc)
    current_dict["utc_offset_label"] = format_utc_offset(tz)
    current_dict["wind_compass"] = degrees_to_compass(c.wind_deg)

    return {
        "units": report.units,
        "current": current_dict,
        "hourly_forecasts": hourly_out,
        "daily_forecasts": daily_out,
    }


def _json_response(
    start_response: Callable[..., Any],
    status: str,
    payload: Dict[str, Any],
) -> List[bytes]:
    body = json.dumps(payload).encode("utf-8")
    headers = [
        ("Content-Type", "application/json; charset=utf-8"),
        ("Content-Length", str(len(body))),
        ("Cache-Control", "no-store"),
    ]
    start_response(status, headers)
    return [body]


def _file_response(
    start_response: Callable[..., Any],
    file_path: Path,
) -> List[bytes]:
    if not file_path.is_file():
        return _json_response(start_response, "404 Not Found", {"error": "Not found"})
    content = file_path.read_bytes()
    content_type = MIME_TYPES.get(file_path.suffix.lower(), "application/octet-stream")
    headers = [
        ("Content-Type", content_type),
        ("Content-Length", str(len(content))),
    ]
    start_response("200 OK", headers)
    return [content]


def _read_json_body(environ: Dict[str, Any]) -> Dict[str, Any]:
    try:
        length = int(environ.get("CONTENT_LENGTH") or 0)
    except ValueError:
        length = 0
    if length <= 0:
        return {}
    raw = environ["wsgi.input"].read(length)
    if not raw:
        return {}
    parsed = json.loads(raw.decode("utf-8"))
    return parsed if isinstance(parsed, dict) else {}


def create_app(client: OpenWeatherClient | None = None) -> Callable[..., Iterable[bytes]]:
    """Create the SkyCast WSGI application."""
    weather_client = client or OpenWeatherClient()

    def wsgi_app(environ: Dict[str, Any], start_response: Callable[..., Any]) -> Iterable[bytes]:
        method = environ.get("REQUEST_METHOD", "GET").upper()
        path = environ.get("PATH_INFO", "/")
        query = parse_qs(environ.get("QUERY_STRING", ""))

        if method == "GET" and path == "/":
            return _file_response(start_response, WEB_DIR / "index.html")

        if method == "GET" and path.startswith("/static/"):
            rel_name = path[len("/static/"):].lstrip("/")
            candidate = (WEB_DIR / rel_name).resolve()
            if WEB_DIR.resolve() not in candidate.parents:
                return _json_response(start_response, "403 Forbidden", {"error": "Forbidden"})
            return _file_response(start_response, candidate)

        if method == "GET" and path == "/health":
            return _json_response(start_response, "200 OK", {"status": "ok"})

        if method == "GET" and path == "/api/config":
            return _json_response(
                start_response,
                "200 OK",
                {"has_server_api_key": bool(_get_server_api_key())},
            )

        if method == "GET" and path == "/api/locations":
            return _json_response(
                start_response,
                "200 OK",
                {
                    "states": get_all_states(),
                    "all_states_option": ALL_STATES_OPTION,
                    "international_option": INTERNATIONAL_OPTION,
                    "india_states": INDIA_STATES_AND_CITIES,
                    "international_cities": [
                        {"city": city, "country": country}
                        for city, country in INTERNATIONAL_CITIES
                    ],
                },
            )

        if method == "GET" and path == "/api/sample":
            city = (query.get("city") or ["New Delhi"])[0]
            units = (query.get("units") or ["metric"])[0]
            if units not in ("metric", "imperial"):
                units = "metric"
            clean_city = city.split("—")[0].strip() or "New Delhi"
            report = create_sample_weather_report(city=f"{clean_city}, IN", units=units)
            return _json_response(start_response, "200 OK", serialize_weather_report(report))

        if path == "/api/weather" and method in ("GET", "POST"):
            try:
                if method == "POST":
                    payload = _read_json_body(environ)
                    city = str(payload.get("city", "")).strip()
                    units = str(payload.get("units", "metric")).strip().lower()
                    user_key = str(payload.get("api_key", "")).strip()
                else:
                    city = (query.get("city") or [""])[0].strip()
                    units = (query.get("units") or ["metric"])[0].strip().lower()
                    user_key = (query.get("api_key") or [""])[0].strip()
            except (ValueError, json.JSONDecodeError):
                return _json_response(
                    start_response,
                    "400 Bad Request",
                    {"error": "Invalid JSON request body."},
                )

            api_key = user_key or _get_server_api_key()
            if not city:
                return _json_response(
                    start_response,
                    "400 Bad Request",
                    {"error": "Please select or enter a city name."},
                )
            if not api_key:
                return _json_response(
                    start_response,
                    "400 Bad Request",
                    {
                        "error": "OpenWeather API key is required. Click 'API Key' in the header or configure OPENWEATHER_API_KEY on Render.",
                        "code": "API_KEY_REQUIRED",
                    },
                )

            try:
                report = weather_client.fetch_weather_report(city, api_key, units=units)
            except OpenWeatherError as exc:
                return _json_response(
                    start_response,
                    "400 Bad Request",
                    {"error": str(exc)},
                )

            return _json_response(start_response, "200 OK", serialize_weather_report(report))

        return _json_response(start_response, "404 Not Found", {"error": "Endpoint not found"})

    return wsgi_app


app = create_app()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "10000"))
    print(f"SkyCast web server running on http://0.0.0.0:{port}")
    with make_server("0.0.0.0", port, app) as httpd:
        httpd.serve_forever()
