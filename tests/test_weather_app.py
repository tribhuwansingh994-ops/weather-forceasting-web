"""Unit tests for SkyCast Weather Forecasting app."""

from io import BytesIO
import json
from pathlib import Path
import tempfile
import tkinter as tk
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from app import create_app
from weather_app.api import (
    OpenWeatherClient,
    OpenWeatherError,
    aggregate_daily_forecasts,
    create_sample_weather_report,
    degrees_to_compass,
    format_daylight_duration,
    format_local_time,
    format_utc_offset,
    parse_current_weather,
    parse_forecast_items,
)
from weather_app.config import (
    AppConfig,
    add_recent_city,
    build_city_choices,
    load_config,
    save_config,
)
from weather_app.india_locations import (
    ALL_STATES_OPTION,
    INDIA_STATES_AND_CITIES,
    get_all_states,
    get_cities_for_state,
    resolve_city_query,
)
from weather_app.ui import WeatherApp


SAMPLE_CURRENT_PAYLOAD = {
    "coord": {"lon": 77.2167, "lat": 28.6667},
    "weather": [{"id": 801, "main": "Clouds", "description": "few clouds", "icon": "02d"}],
    "main": {
        "temp": 27.5,
        "feels_like": 28.2,
        "temp_min": 25.0,
        "temp_max": 30.0,
        "pressure": 1013,
        "humidity": 48,
        "sea_level": 1013,
        "grnd_level": 988,
    },
    "visibility": 9000,
    "wind": {"speed": 4.2, "deg": 270, "gust": 6.8},
    "clouds": {"all": 20},
    "dt": 1700000000,
    "sys": {"country": "IN", "sunrise": 1699978800, "sunset": 1700018400},
    "timezone": 19800,
    "name": "Delhi",
}

SAMPLE_FORECAST_PAYLOAD = {
    "list": [
        {
            "dt": 1700006400,
            "main": {
                "temp": 26.0,
                "feels_like": 26.5,
                "temp_min": 24.0,
                "temp_max": 27.0,
                "pressure": 1012,
                "humidity": 52,
            },
            "weather": [{"main": "Clear", "description": "clear sky", "icon": "01d"}],
            "clouds": {"all": 5},
            "wind": {"speed": 3.5, "deg": 280},
            "pop": 0.1,
        },
        {
            "dt": 1700092800,
            "main": {
                "temp": 22.0,
                "feels_like": 22.0,
                "temp_min": 20.0,
                "temp_max": 25.0,
                "pressure": 1015,
                "humidity": 68,
            },
            "weather": [{"main": "Rain", "description": "light rain", "icon": "10d"}],
            "clouds": {"all": 75},
            "wind": {"speed": 5.1, "deg": 310},
            "pop": 0.75,
            "rain": {"3h": 1.8},
        },
    ]
}


class _FakeHTTPResponse:
    def __init__(self, payload: dict) -> None:
        self._data = json.dumps(payload).encode("utf-8")

    def read(self) -> bytes:
        return self._data

    def __enter__(self) -> "_FakeHTTPResponse":
        return self

    def __exit__(self, *_args: object) -> None:
        return None


class TestWeatherHelpersAndParsing(unittest.TestCase):
    def test_degrees_to_compass(self) -> None:
        self.assertEqual(degrees_to_compass(0), "N")
        self.assertEqual(degrees_to_compass(90), "E")
        self.assertEqual(degrees_to_compass(225), "SW")
        self.assertEqual(degrees_to_compass(360), "N")
        self.assertEqual(degrees_to_compass(None), "N/A")

    def test_timezone_and_duration_formatting(self) -> None:
        self.assertEqual(format_utc_offset(19800), "UTC+05:30")
        self.assertEqual(format_utc_offset(-18000), "UTC-05:00")
        self.assertEqual(format_daylight_duration(1000, 1000 + 11 * 3600 + 15 * 60), "11h 15m")
        self.assertEqual(format_local_time(0, 19800, "%H:%M"), "05:30")

    def test_parse_current_weather(self) -> None:
        current = parse_current_weather(SAMPLE_CURRENT_PAYLOAD)
        self.assertEqual(current.city, "Delhi")
        self.assertEqual(current.country, "IN")
        self.assertAlmostEqual(current.temperature, 27.5)
        self.assertEqual(current.humidity, 48)
        self.assertEqual(current.wind_deg, 270)
        self.assertEqual(current.condition_description, "Few Clouds")

    def test_parse_and_aggregate_forecast(self) -> None:
        items = parse_forecast_items(SAMPLE_FORECAST_PAYLOAD)
        self.assertEqual(len(items), 2)
        self.assertEqual(items[1].rain_3h_mm, 1.8)

        daily = aggregate_daily_forecasts(items, timezone_offset=19800)
        self.assertEqual(len(daily), 2)
        self.assertEqual(daily[0].max_pop_pct, 10)
        self.assertEqual(daily[1].max_pop_pct, 75)


class TestOpenWeatherClient(unittest.TestCase):
    def test_validation_errors(self) -> None:
        client = OpenWeatherClient()
        with self.assertRaises(OpenWeatherError):
            client.fetch_weather_report("", "abc123")
        with self.assertRaises(OpenWeatherError):
            client.fetch_weather_report("London", "")

    @patch("weather_app.api.urlopen")
    def test_fetch_weather_report_success(self, mock_urlopen: object) -> None:
        mock_urlopen.side_effect = [
            _FakeHTTPResponse(SAMPLE_CURRENT_PAYLOAD),
            _FakeHTTPResponse(SAMPLE_FORECAST_PAYLOAD),
        ]
        client = OpenWeatherClient()
        report = client.fetch_weather_report("Delhi", "valid_key", units="metric")
        self.assertEqual(report.current.city, "Delhi")
        self.assertEqual(len(report.hourly_forecasts), 2)
        self.assertEqual(len(report.daily_forecasts), 2)
        self.assertEqual(report.units, "metric")

    @patch("weather_app.api.urlopen")
    def test_fetch_weather_report_404(self, mock_urlopen: object) -> None:
        body = BytesIO(b'{"cod":"404","message":"city not found"}')
        err = HTTPError(
            url="https://api.openweathermap.org/data/2.5/weather",
            code=404,
            msg="Not Found",
            hdrs=None,
            fp=body,
        )
        mock_urlopen.side_effect = err
        client = OpenWeatherClient()
        try:
            with self.assertRaises(OpenWeatherError) as ctx:
                client.fetch_weather_report("NoSuchCityXYZ", "valid_key")
            self.assertIn("404", str(ctx.exception))
        finally:
            err.close()


class TestConfigPersistence(unittest.TestCase):
    def test_save_and_load_config(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            cfg_path = tmp_dir / "config.json"
            env_path = tmp_dir / ".env"

            cfg = AppConfig(api_key="test-key-123", units="imperial", recent_cities=["Paris, FR"])
            save_config(cfg, config_path=cfg_path)

            with patch.dict("os.environ", {}, clear=False):
                loaded = load_config(config_path=cfg_path, env_path=env_path)
            self.assertEqual(loaded.api_key, "test-key-123")
            self.assertEqual(loaded.units, "imperial")
            self.assertEqual(loaded.recent_cities, ["Paris, FR"])

            # .env overrides config.json
            env_path.write_text('OPENWEATHER_API_KEY="env-override-key"\n', encoding="utf-8")
            with patch.dict("os.environ", {}, clear=False):
                loaded_env = load_config(config_path=cfg_path, env_path=env_path)
            self.assertEqual(loaded_env.api_key, "env-override-key")

    def test_recent_cities_deduplication(self) -> None:
        updated = add_recent_city(["London, GB", "Tokyo, JP"], "london, gb")
        self.assertEqual(updated, ["london, gb", "Tokyo, JP"])
        choices = build_city_choices(updated)
        self.assertEqual(choices[0], "london, gb")
        self.assertEqual(sum(1 for c in choices if c.lower() == "london, gb"), 1)


class TestIndiaLocations(unittest.TestCase):
    def test_all_states_and_uts_present(self) -> None:
        states = get_all_states()
        self.assertEqual(states[0], ALL_STATES_OPTION)
        # 28 States + 8 Union Territories = 36 regions
        self.assertEqual(len(INDIA_STATES_AND_CITIES), 36)
        self.assertIn("Maharashtra", states)
        self.assertIn("Rajasthan", states)
        self.assertIn("Delhi (NCT)", states)
        self.assertIn("Ladakh", states)

    def test_city_filtering_and_query_resolution(self) -> None:
        rj_cities = get_cities_for_state("Rajasthan")
        self.assertTrue(any(c.city == "Jaipur" for c in rj_cities))
        all_cities = get_cities_for_state(ALL_STATES_OPTION)
        self.assertGreater(len(all_cities), 200)

        self.assertEqual(resolve_city_query("Jaipur — Rajasthan"), "Jaipur,IN")
        self.assertEqual(resolve_city_query("Prayagraj — Uttar Pradesh"), "Allahabad,IN")
        self.assertEqual(resolve_city_query("London — United Kingdom"), "London,GB")
        self.assertEqual(resolve_city_query("Shimla"), "Shimla")


class TestWeatherAppUI(unittest.TestCase):
    def test_ui_renders_report_and_handles_day_selection(self) -> None:
        try:
            app = WeatherApp()
        except tk.TclError as exc:
            self.skipTest(f"Tk display unavailable: {exc}")
            return

        try:
            app.withdraw()
            report = create_sample_weather_report("London, GB", units="metric")
            app.current_report = report
            app.render_weather_report(report)
            app._select_day(0)
            self.assertEqual(app.selected_day_index, 0)
            app._select_day(0)
            self.assertIsNone(app.selected_day_index)

            # Verify state dropdown filtering updates city dropdown
            app._on_state_selected("Kerala")
            self.assertIn("Kochi — Kerala", app.city_dropdown._all_values)

            # Verify dropdown open/close cycle works cleanly
            app.city_dropdown.open_popup(show_all=True)
            self.assertTrue(app.city_dropdown.is_open)
            app.city_dropdown.close_popup()
            self.assertFalse(app.city_dropdown.is_open)

            app.update_idletasks()
        finally:
            app.destroy()


class TestWebApp(unittest.TestCase):
    @staticmethod
    def _call_wsgi(wsgi_app: object, method: str, path: str, query: str = "", body: bytes = b"") -> tuple[str, dict, bytes]:
        captured: dict = {}

        def start_response(status: str, headers: list) -> None:
            captured["status"] = status
            captured["headers"] = dict(headers)

        environ = {
            "REQUEST_METHOD": method,
            "PATH_INFO": path,
            "QUERY_STRING": query,
            "CONTENT_LENGTH": str(len(body)),
            "wsgi.input": BytesIO(body),
        }
        chunks = list(wsgi_app(environ, start_response))
        return captured["status"], captured["headers"], b"".join(chunks)

    def test_web_static_health_and_locations(self) -> None:
        wsgi_app = create_app()
        status, _, body = self._call_wsgi(wsgi_app, "GET", "/")
        self.assertEqual(status, "200 OK")
        self.assertIn(b"SkyCast Weather", body)

        status, _, body = self._call_wsgi(wsgi_app, "GET", "/health")
        self.assertEqual(status, "200 OK")
        self.assertEqual(json.loads(body)["status"], "ok")

        status, _, body = self._call_wsgi(wsgi_app, "GET", "/api/locations")
        self.assertEqual(status, "200 OK")
        loc_data = json.loads(body)
        self.assertEqual(len(loc_data["india_states"]), 36)

    def test_web_sample_and_weather_api(self) -> None:
        wsgi_app = create_app()
        status, _, body = self._call_wsgi(wsgi_app, "GET", "/api/sample", "city=Jaipur&units=metric")
        self.assertEqual(status, "200 OK")
        sample = json.loads(body)
        self.assertEqual(sample["current"]["city"], "Jaipur")

        with patch.dict("os.environ", {"OPENWEATHER_API_KEY": ""}, clear=False):
            with patch("app._get_server_api_key", return_value=""):
                status, _, body = self._call_wsgi(
                    wsgi_app,
                    "POST",
                    "/api/weather",
                    body=json.dumps({"city": "Delhi", "units": "metric"}).encode("utf-8"),
                )
        self.assertEqual(status, "400 Bad Request")
        self.assertEqual(json.loads(body)["code"], "API_KEY_REQUIRED")

        with patch("weather_app.api.urlopen") as mock_urlopen:
            mock_urlopen.side_effect = [
                _FakeHTTPResponse(SAMPLE_CURRENT_PAYLOAD),
                _FakeHTTPResponse(SAMPLE_FORECAST_PAYLOAD),
            ]
            status, _, body = self._call_wsgi(
                wsgi_app,
                "POST",
                "/api/weather",
                body=json.dumps({"city": "Delhi", "units": "metric", "api_key": "valid_key"}).encode("utf-8"),
            )
        self.assertEqual(status, "200 OK")
        data = json.loads(body)
        self.assertEqual(data["current"]["city"], "Delhi")
        self.assertEqual(len(data["daily_forecasts"]), 2)


if __name__ == "__main__":
    unittest.main()
