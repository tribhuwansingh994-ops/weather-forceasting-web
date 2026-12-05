"""Data models for current weather and forecast data."""

from dataclasses import dataclass, field
from typing import List, Optional


@dataclass(frozen=True)
class CurrentWeather:
    """Complete current weather snapshot for a city."""

    city: str
    country: str
    latitude: float
    longitude: float
    temperature: float
    feels_like: float
    temp_min: float
    temp_max: float
    pressure: int
    humidity: int
    visibility_meters: Optional[int]
    wind_speed: float
    wind_deg: Optional[int]
    wind_gust: Optional[float]
    clouds_pct: int
    condition_main: str
    condition_description: str
    icon_code: str
    sunrise_utc: int
    sunset_utc: int
    timezone_offset: int
    observed_utc: int
    sea_level: Optional[int] = None
    ground_level: Optional[int] = None
    rain_1h_mm: Optional[float] = None
    snow_1h_mm: Optional[float] = None


@dataclass(frozen=True)
class ForecastItem:
    """Single 3-hour forecast interval from OpenWeather."""

    dt_utc: int
    temperature: float
    feels_like: float
    temp_min: float
    temp_max: float
    pressure: int
    humidity: int
    wind_speed: float
    wind_deg: Optional[int]
    clouds_pct: int
    pop: float  # Probability of precipitation (0.0 to 1.0)
    condition_main: str
    condition_description: str
    icon_code: str
    rain_3h_mm: Optional[float] = None
    snow_3h_mm: Optional[float] = None


@dataclass
class DailySummary:
    """Aggregated daily forecast derived from 3-hour intervals."""

    date_key: str
    day_label: str
    temp_min: float
    temp_max: float
    condition_main: str
    condition_description: str
    icon_code: str
    avg_humidity: int
    max_pop_pct: int
    avg_wind_speed: float
    hourly_items: List[ForecastItem] = field(default_factory=list)


@dataclass
class WeatherReport:
    """Combined current weather and multi-day forecast report."""

    current: CurrentWeather
    hourly_forecasts: List[ForecastItem]
    daily_forecasts: List[DailySummary]
    units: str = "metric"  # "metric" or "imperial"
