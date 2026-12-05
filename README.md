# SkyCast — India & Global Weather Forecasting App

An interactive Python desktop weather forecasting application built with `tkinter` and the **OpenWeatherMap API** (zero third-party package dependencies required).

## Features

- **All Indian States & Cities Search**:
  - **Select State / UT**: Dropdown listing `All States & UTs (India)`, all **28 States & 8 Union Territories**, and `International Cities`.
  - **Select or Type City**: Searchable dropdown with a crisp `▼` arrow button and live type-to-filter across 250+ Indian cities (or type any city worldwide).
  - **Search Weather Button**: Fetches complete weather details asynchronously without freezing the UI.
- **Clean Header & API Key Dialog**:
  - No exposed secret key bar at the top—configure your OpenWeatherMap API key anytime via the **⚙ API Key** button in the header (or via `.env` / `OPENWEATHER_API_KEY`).
- **Smooth Middle-Section Scrolling**:
  - Fixed header, search bar, and footer with a scrollable middle weather dashboard supporting mousewheel, trackpad, and scrollbar navigation.
- **Complete Weather Details & Forecasts**:
  - Hero weather card with vector condition badge, city local time, feels-like, and day range.
  - 8-card metrics grid: Humidity, Wind (speed, compass direction, degrees, gusts), Pressure, Visibility, Cloudiness, Sunrise/Sunset + daylight duration, Coordinates & UTC offset, and Precipitation.
  - Next 24 hours (3-hour intervals) and interactive 5-day forecast (click any day for its 3-hour breakdown).
  - Metric (`°C`) / Imperial (`°F`) unit toggle.

## Running the App

```powershell
python main.py
```

### Providing Your OpenWeather API Key

Choose any of the following methods:
1. **In the UI**: Click **⚙ API Key** in the top-right header, paste your key, and click **Save Key**.
2. **`.env` file**: Copy `.env.example` to `.env` and set `OPENWEATHER_API_KEY=...`.
3. **Environment variable**:
   ```powershell
   $env:OPENWEATHER_API_KEY = "your_api_key"
   python main.py
   ```

## Running Tests

```powershell
python -m unittest discover -s tests -v
```
