# SkyCast — India & Global Weather Forecasting App

An interactive Python weather forecasting application with **both a Render-ready Web App (`app.py`) and a Tkinter Desktop App (`main.py`)**, powered by the **OpenWeatherMap API**.

## Features

- **All Indian States & Cities Search**:
  - **Select State / UT**: Dropdown listing `All States & UTs (India)`, all **28 States & 8 Union Territories**, and `International Cities`.
  - **Select or Type City**: Searchable dropdown with a crisp `▼` arrow button and live type-to-filter across 250+ Indian cities (or type any city worldwide).
  - **Search Weather Button**: Fetches complete weather details cleanly without page reloads.
- **Clean Header & API Key Dialog**:
  - No exposed secret key bar at the top—configure your OpenWeatherMap API key via **⚙ API Key** in the header, or via `OPENWEATHER_API_KEY` environment variable / `.env`.
- **Smooth Middle-Section Scrolling**:
  - Fixed header, search bar, and footer with a scrollable middle weather dashboard.
- **Complete Weather Details & Forecasts**:
  - Hero weather card, 8-card atmospheric metrics grid, Next 24 hours (3-hour intervals), clickable 5-day forecast breakdown, and `°C` / `°F` toggle.

## Running Locally

### Web App (Browser)
```powershell
python app.py
```
Then open `http://localhost:10000` in your browser.

### Desktop GUI App
```powershell
python main.py
```

## Deploying on Render

1. Push this repository to GitHub.
2. In [Render Dashboard](https://dashboard.render.com), click **New +** → **Web Service** and connect your GitHub repository.
3. Configure:
   - **Runtime**: `Python 3`
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `gunicorn app:app --bind 0.0.0.0:$PORT`
4. *(Optional)* Under **Environment Variables**, add `OPENWEATHER_API_KEY` with your OpenWeatherMap key (otherwise visitors can enter their own key via **⚙ API Key** in the web UI).
5. Click **Create Web Service**.

## Running Tests

```powershell
python -m unittest discover -s tests -v
```
