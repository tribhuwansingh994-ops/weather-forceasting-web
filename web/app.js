const QUICK_CITIES = [
  ["New Delhi", "New Delhi — Delhi (NCT)"],
  ["Mumbai", "Mumbai — Maharashtra"],
  ["Bengaluru", "Bengaluru — Karnataka"],
  ["Jaipur", "Jaipur — Rajasthan"],
  ["Lucknow", "Lucknow — Uttar Pradesh"],
  ["Kolkata", "Kolkata — West Bengal"],
  ["Chennai", "Chennai — Tamil Nadu"],
  ["Hyderabad", "Hyderabad — Telangana"],
  ["Shimla", "Shimla — Himachal Pradesh"],
];

const state = {
  units: localStorage.getItem("skycast_units") || "metric",
  apiKey: localStorage.getItem("skycast_api_key") || "",
  hasServerApiKey: false,
  locations: null,
  currentReport: null,
  isSampleMode: false,
  selectedDayIndex: null,
  allCityLabels: [],
};

const els = {
  stateInput: document.getElementById("stateInput"),
  stateArrowBtn: document.getElementById("stateArrowBtn"),
  stateMenu: document.getElementById("stateMenu"),
  cityInput: document.getElementById("cityInput"),
  cityArrowBtn: document.getElementById("cityArrowBtn"),
  cityMenu: document.getElementById("cityMenu"),
  btnSearch: document.getElementById("btnSearch"),
  btnMetric: document.getElementById("btnMetric"),
  btnImperial: document.getElementById("btnImperial"),
  btnPreviewSample: document.getElementById("btnPreviewSample"),
  btnApiSettings: document.getElementById("btnApiSettings"),
  quickChips: document.getElementById("quickChips"),
  statusBar: document.getElementById("statusBar"),
  dashboard: document.getElementById("dashboard"),
  middleViewport: document.getElementById("middleViewport"),
  apiKeyModal: document.getElementById("apiKeyModal"),
  modalHint: document.getElementById("modalHint"),
  apiKeyInput: document.getElementById("apiKeyInput"),
  btnToggleKey: document.getElementById("btnToggleKey"),
  btnCancelKey: document.getElementById("btnCancelKey"),
  btnSaveKey: document.getElementById("btnSaveKey"),
};

function weatherGlyph(iconCode, conditionMain = "") {
  const prefix = (iconCode || "").slice(0, 2);
  const isNight = (iconCode || "").endsWith("n");
  const map = {
    "01": isNight ? "🌙" : "☀️",
    "02": isNight ? "☁️" : "⛅",
    "03": "☁️",
    "04": "☁️",
    "09": "🌧️",
    "10": isNight ? "🌧️" : "🌦️",
    "11": "⛈️",
    "13": "❄️",
    "50": "🌫️",
  };
  if (map[prefix]) return map[prefix];
  const lower = conditionMain.toLowerCase();
  if (lower.includes("thunder")) return "⛈️";
  if (lower.includes("rain") || lower.includes("drizzle")) return "🌧️";
  if (lower.includes("snow")) return "❄️";
  if (lower.includes("cloud")) return "☁️";
  return "🌤️";
}

function setStatus(message, kind = "") {
  els.statusBar.textContent = message;
  els.statusBar.className = kind ? `status-bar ${kind}` : "status-bar";
}

function refreshUnitButtons() {
  els.btnMetric.classList.toggle("active", state.units === "metric");
  els.btnImperial.classList.toggle("active", state.units === "imperial");
}

function getCitiesForState(selectedState) {
  if (!state.locations) return [];
  const {
    all_states_option,
    international_option,
    india_states,
    international_cities,
  } = state.locations;

  if (selectedState === international_option) {
    return international_cities.map((c) => `${c.city} — ${c.country}`);
  }
  if (india_states[selectedState]) {
    return india_states[selectedState].map((city) => `${city} — ${selectedState}`);
  }
  const combined = [];
  Object.keys(india_states)
    .sort()
    .forEach((st) => {
      india_states[st].forEach((city) => combined.push(`${city} — ${st}`));
    });
  return combined;
}

function populateMenu(menuEl, items, currentValue, onChoose) {
  menuEl.innerHTML = "";
  if (!items.length) {
    const empty = document.createElement("div");
    empty.className = "dropdown-item";
    empty.textContent = "No matching cities found";
    menuEl.appendChild(empty);
    return;
  }
  items.forEach((label) => {
    const item = document.createElement("div");
    item.className = "dropdown-item" + (label === currentValue ? " selected" : "");
    item.textContent = label;
    item.addEventListener("click", (e) => {
      e.stopPropagation();
      onChoose(label);
    });
    menuEl.appendChild(item);
  });
}

function closeMenus() {
  els.stateMenu.classList.add("hidden");
  els.cityMenu.classList.add("hidden");
}

function openStateMenu() {
  if (!state.locations) return;
  els.cityMenu.classList.add("hidden");
  populateMenu(els.stateMenu, state.locations.states, els.stateInput.value, (chosenState) => {
    els.stateInput.value = chosenState;
    state.allCityLabels = getCitiesForState(chosenState);
    if (state.allCityLabels.length) {
      els.cityInput.value = state.allCityLabels[0];
    }
    closeMenus();
    setStatus(
      `Showing ${state.allCityLabels.length} cities for ${chosenState}. Select a city and click Search Weather.`
    );
  });
  els.stateMenu.classList.remove("hidden");
}

function openCityMenu(filterText = "") {
  els.stateMenu.classList.add("hidden");
  const q = filterText.trim().toLowerCase();
  const filtered = q
    ? state.allCityLabels.filter((c) => c.toLowerCase().includes(q))
    : state.allCityLabels;
  populateMenu(
    els.cityMenu,
    filtered.length ? filtered : state.allCityLabels,
    els.cityInput.value,
    (chosenCity) => {
      els.cityInput.value = chosenCity;
      closeMenus();
      if (state.hasServerApiKey || state.apiKey) {
        searchWeather();
      }
    }
  );
  els.cityMenu.classList.remove("hidden");
}

function renderEmptyState() {
  els.dashboard.innerHTML = `
    <div class="card">
      <h2 style="font-size:1.25rem;margin-bottom:10px;">🇮🇳 Explore Weather Across Every Indian State &amp; City</h2>
      <p style="color:var(--text-secondary);line-height:1.6;margin-bottom:14px;">
        • Choose a State / UT (or keep All States) and pick any Indian city from the dropdown.<br/>
        • Click <strong>Search Weather</strong> to view current conditions, complete atmospheric metrics, 3-hour steps, and the 5-day forecast.<br/>
        • Manage your OpenWeatherMap API key anytime via <strong>⚙ API Key</strong> in the header.
      </p>
      <button id="emptyPreviewBtn" class="btn btn-primary" type="button">Preview UI with Sample Data</button>
    </div>
  `;
  document.getElementById("emptyPreviewBtn").addEventListener("click", loadSamplePreview);
}

function renderReport(report) {
  const c = report.current;
  const tempUnit = report.units === "imperial" ? "°F" : "°C";
  const speedUnit = report.units === "imperial" ? "mph" : "m/s";

  const visVal =
    c.visibility_meters == null
      ? "N/A"
      : report.units === "imperial"
      ? `${(c.visibility_meters / 1609.34).toFixed(1)} mi`
      : `${(c.visibility_meters / 1000).toFixed(1)} km`;

  const humidityHint = c.humidity < 30 ? "Dry air" : c.humidity <= 60 ? "Comfortable" : "Humid";
  let windSub = `Dir: ${c.wind_compass}`;
  if (c.wind_deg != null) windSub += ` (${c.wind_deg}°)`;
  if (c.wind_gust != null) windSub += ` • Gust ${c.wind_gust.toFixed(1)}`;

  const pressureSub =
    c.sea_level != null && c.ground_level != null
      ? `Sea ${c.sea_level} • Grnd ${c.ground_level}`
      : "Atmospheric";

  let precipVal = "None (1h)";
  let precipSub = "No active rain/snow";
  if (c.rain_1h_mm != null) {
    precipVal = `${c.rain_1h_mm.toFixed(1)} mm`;
    precipSub = "Rainfall (last 1h)";
  } else if (c.snow_1h_mm != null) {
    precipVal = `${c.snow_1h_mm.toFixed(1)} mm`;
    precipSub = "Snowfall (last 1h)";
  } else if (report.hourly_forecasts.length) {
    precipVal = `${report.hourly_forecasts[0].pop_pct}% chance`;
    precipSub = "Next 3-hour window";
  }

  const metrics = [
    ["💧 Humidity", `${c.humidity}%`, humidityHint],
    ["💨 Wind", `${c.wind_speed.toFixed(1)} ${speedUnit}`, windSub],
    ["🧭 Pressure", `${c.pressure} hPa`, pressureSub],
    ["👁️ Visibility", visVal, "Horizontal clarity"],
    ["☁️ Cloudiness", `${c.clouds_pct}%`, "Total sky cloud cover"],
    ["🌅 Sun Cycle", c.sunrise_local, `Sunset ${c.sunset_local} (${c.daylight_duration})`],
    ["📍 Coordinates", `${c.latitude.toFixed(2)}, ${c.longitude.toFixed(2)}`, c.utc_offset_label],
    ["🌧️ Precipitation", precipVal, precipSub],
  ];

  let hourlyItems = report.hourly_forecasts.slice(0, 8);
  let hourlyTitle = "NEXT 24 HOURS (3-HOUR FORECAST)";
  if (
    state.selectedDayIndex != null &&
    report.daily_forecasts[state.selectedDayIndex]
  ) {
    const chosen = report.daily_forecasts[state.selectedDayIndex];
    hourlyItems = chosen.hourly_items.slice(0, 8);
    hourlyTitle = `3-HOUR BREAKDOWN — ${chosen.day_label.toUpperCase()}`;
  }

  const days = report.daily_forecasts;
  const gMin = days.length ? Math.min(...days.map((d) => d.temp_min)) : 0;
  const gMax = days.length ? Math.max(...days.map((d) => d.temp_max)) : 1;
  const span = Math.max(gMax - gMin, 1);

  els.dashboard.innerHTML = `
    <div class="card hero-card">
      <div>
        <div class="hero-city">${c.city}${c.country ? `, ${c.country}` : ""}</div>
        <div class="hero-time">Local Time: ${c.observed_local} (${c.utc_offset_label})</div>
        <div class="hero-main">
          <div class="hero-glyph">${weatherGlyph(c.icon_code, c.condition_main)}</div>
          <div>
            <div class="hero-temp">${c.temperature.toFixed(1)}${tempUnit}</div>
            <div class="hero-desc">${c.condition_description}</div>
          </div>
        </div>
      </div>

      <div class="hero-side">
        <div class="hero-stat-row"><span>Feels Like</span><span>${c.feels_like.toFixed(1)}${tempUnit}</span></div>
        <div class="hero-stat-row"><span>Day Range</span><span>${c.temp_min.toFixed(1)}${tempUnit} / ${c.temp_max.toFixed(1)}${tempUnit}</span></div>
        <div class="hero-stat-row"><span>Humidity</span><span>${c.humidity}%</span></div>
        <div class="hero-stat-row"><span>Wind</span><span>${c.wind_speed.toFixed(1)} ${speedUnit} (${c.wind_compass})</span></div>
      </div>
    </div>

    <div>
      <div class="section-label">COMPLETE WEATHER DETAILS</div>
      <div class="metrics-grid">
        ${metrics
          .map(
            ([t, v, s]) => `
          <div class="metric-card">
            <div class="metric-title">${t}</div>
            <div class="metric-value">${v}</div>
            <div class="metric-sub">${s}</div>
          </div>`
          )
          .join("")}
      </div>
    </div>

    <div>
      <div class="hourly-header">
        <div class="section-label" style="margin-bottom:0;">${hourlyTitle}</div>
        ${
          state.selectedDayIndex != null
            ? `<button id="resetHourlyBtn" class="btn btn-subtle" style="padding:4px 10px;font-size:0.75rem;" type="button">Show Next 24h</button>`
            : ""
        }
      </div>
      <div class="hourly-grid">
        ${hourlyItems
          .map(
            (it) => `
          <div class="hour-cell">
            <div class="hour-time">${it.local_time}</div>
            <div class="hour-icon">${weatherGlyph(it.icon_code, it.condition_main)}</div>
            <div class="hour-temp">${Math.round(it.temperature)}${tempUnit}</div>
            <div class="hour-pop">💧 ${it.pop_pct}%</div>
          </div>`
          )
          .join("")}
      </div>
    </div>

    <div>
      <div class="section-label">5-DAY FORECAST (CLICK A DAY FOR HOURLY BREAKDOWN)</div>
      <div class="card daily-list">
        ${days
          .map((d, idx) => {
            const leftPct = ((d.temp_min - gMin) / span) * 100;
            const widthPct = Math.max(8, ((d.temp_max - d.temp_min) / span) * 100);
            const selectedClass = state.selectedDayIndex === idx ? " selected" : "";
            return `
            <div class="day-row${selectedClass}" data-day-index="${idx}">
              <div class="day-name">${d.day_label}</div>
              <div>${weatherGlyph(d.icon_code, d.condition_main)} ${d.condition_description}</div>
              <div class="day-meta">💧 ${d.max_pop_pct}% • Hum ${d.avg_humidity}% • 💨 ${d.avg_wind_speed.toFixed(1)} ${speedUnit}</div>
              <div class="day-range">
                <span style="color:var(--text-secondary)">${Math.round(d.temp_min)}${tempUnit}</span>
                <div class="range-track"><div class="range-fill" style="left:${leftPct}%;width:${Math.min(100 - leftPct, widthPct)}%;"></div></div>
                <strong>${Math.round(d.temp_max)}${tempUnit}</strong>
              </div>
            </div>`;
          })
          .join("")}
      </div>
    </div>
  `;

  const resetBtn = document.getElementById("resetHourlyBtn");
  if (resetBtn) {
    resetBtn.addEventListener("click", () => {
      state.selectedDayIndex = null;
      renderReport(state.currentReport);
    });
  }

  els.dashboard.querySelectorAll(".day-row").forEach((row) => {
    row.addEventListener("click", () => {
      const idx = Number(row.dataset.dayIndex);
      state.selectedDayIndex = state.selectedDayIndex === idx ? null : idx;
      renderReport(state.currentReport);
    });
  });
}

async function searchWeather() {
  closeMenus();
  const city = els.cityInput.value.trim();
  if (!city) {
    setStatus("Please select or enter a city name.", "err");
    els.cityInput.focus();
    return;
  }

  if (!state.hasServerApiKey && !state.apiKey) {
    setStatus("OpenWeather API key is required. Enter your key in the popup to search.", "warn");
    openApiKeyModal(true);
    return;
  }

  els.btnSearch.disabled = true;
  els.btnSearch.textContent = "Searching...";
  setStatus(`Fetching complete weather details for '${city}'...`, "info");

  try {
    const res = await fetch("/api/weather", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        city,
        units: state.units,
        api_key: state.apiKey,
      }),
    });
    const data = await res.json();
    if (!res.ok) {
      if (data.code === "API_KEY_REQUIRED") {
        openApiKeyModal(true);
      }
      setStatus(data.error || "Failed to fetch weather.", "err");
      return;
    }

    state.isSampleMode = false;
    state.selectedDayIndex = null;
    state.currentReport = data;
    renderReport(data);
    els.middleViewport.scrollTop = 0;
    const label = data.current.country ? `${data.current.city}, ${data.current.country}` : data.current.city;
    setStatus(`Loaded live weather for ${label} (${data.current.utc_offset_label}).`, "ok");
  } catch (err) {
    setStatus(`Network error: ${err.message}`, "err");
  } finally {
    els.btnSearch.disabled = false;
    els.btnSearch.textContent = "🔍 Search Weather";
  }
}

async function loadSamplePreview() {
  closeMenus();
  const city = els.cityInput.value.trim() || "New Delhi";
  const res = await fetch(`/api/sample?city=${encodeURIComponent(city)}&units=${encodeURIComponent(state.units)}`);
  const data = await res.json();
  state.isSampleMode = true;
  state.selectedDayIndex = null;
  state.currentReport = data;
  renderReport(data);
  els.middleViewport.scrollTop = 0;
  setStatus("Showing sample preview data. Configure OpenWeather API key for live data.", "warn");
}

let searchAfterKeySave = false;
function openApiKeyModal(triggerSearch = false) {
  searchAfterKeySave = triggerSearch;
  els.apiKeyInput.value = state.apiKey;
  els.modalHint.textContent = state.hasServerApiKey
    ? "Server already has OPENWEATHER_API_KEY configured. You can still override it with your own key below."
    : "Enter your OpenWeatherMap API key. It is stored only in your browser's localStorage.";
  els.apiKeyModal.classList.remove("hidden");
  els.apiKeyInput.focus();
}

function closeApiKeyModal() {
  els.apiKeyModal.classList.add("hidden");
  searchAfterKeySave = false;
}

async function init() {
  refreshUnitButtons();

  QUICK_CITIES.forEach(([shortName, fullLabel]) => {
    const btn = document.createElement("button");
    btn.className = "chip";
    btn.type = "button";
    btn.textContent = shortName;
    btn.addEventListener("click", () => {
      if (state.locations) {
        els.stateInput.value = state.locations.all_states_option;
        state.allCityLabels = getCitiesForState(state.locations.all_states_option);
      }
      els.cityInput.value = fullLabel;
      if (state.hasServerApiKey || state.apiKey) {
        searchWeather();
      } else {
        setStatus(`Selected '${fullLabel}'. Click '⚙ API Key' or 'Preview Sample'.`, "warn");
      }
    });
    els.quickChips.appendChild(btn);
  });

  const [cfgRes, locRes] = await Promise.all([fetch("/api/config"), fetch("/api/locations")]);
  const cfg = await cfgRes.json();
  state.hasServerApiKey = Boolean(cfg.has_server_api_key);
  state.locations = await locRes.json();

  els.stateInput.value = state.locations.all_states_option;
  state.allCityLabels = getCitiesForState(state.locations.all_states_option);
  els.cityInput.value = "New Delhi — Delhi (NCT)";

  renderEmptyState();
  if (state.hasServerApiKey || state.apiKey) {
    setStatus("Ready — Select any Indian State or City above and click Search Weather.");
  } else {
    setStatus("Tip: Click '⚙ API Key' in the header to add your OpenWeather key, or try 'Preview Sample'.", "warn");
  }

  // Dropdown events
  els.stateInput.addEventListener("click", (e) => {
    e.stopPropagation();
    if (els.stateMenu.classList.contains("hidden")) openStateMenu();
    else closeMenus();
  });
  els.stateArrowBtn.addEventListener("click", (e) => {
    e.stopPropagation();
    if (els.stateMenu.classList.contains("hidden")) openStateMenu();
    else closeMenus();
  });

  els.cityInput.addEventListener("click", (e) => {
    e.stopPropagation();
    openCityMenu("");
  });
  els.cityInput.addEventListener("input", () => openCityMenu(els.cityInput.value));
  els.cityInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      closeMenus();
      searchWeather();
    } else if (e.key === "Escape") {
      closeMenus();
    }
  });
  els.cityArrowBtn.addEventListener("click", (e) => {
    e.stopPropagation();
    if (els.cityMenu.classList.contains("hidden")) openCityMenu("");
    else closeMenus();
  });

  document.addEventListener("click", closeMenus);

  // Actions
  els.btnSearch.addEventListener("click", searchWeather);
  els.btnPreviewSample.addEventListener("click", loadSamplePreview);
  els.btnMetric.addEventListener("click", () => {
    if (state.units === "metric") return;
    state.units = "metric";
    localStorage.setItem("skycast_units", state.units);
    refreshUnitButtons();
    if (state.isSampleMode) loadSamplePreview();
    else if (state.currentReport) searchWeather();
  });
  els.btnImperial.addEventListener("click", () => {
    if (state.units === "imperial") return;
    state.units = "imperial";
    localStorage.setItem("skycast_units", state.units);
    refreshUnitButtons();
    if (state.isSampleMode) loadSamplePreview();
    else if (state.currentReport) searchWeather();
  });

  // Modal events
  els.btnApiSettings.addEventListener("click", () => openApiKeyModal(false));
  els.btnCancelKey.addEventListener("click", closeApiKeyModal);
  els.btnToggleKey.addEventListener("click", () => {
    const isPwd = els.apiKeyInput.type === "password";
    els.apiKeyInput.type = isPwd ? "text" : "password";
    els.btnToggleKey.textContent = isPwd ? "Hide" : "Show";
  });
  els.btnSaveKey.addEventListener("click", () => {
    state.apiKey = els.apiKeyInput.value.trim();
    localStorage.setItem("skycast_api_key", state.apiKey);
    const shouldSearch = searchAfterKeySave;
    closeApiKeyModal();
    if (state.apiKey) {
      setStatus("OpenWeather API key saved.", "ok");
      if (shouldSearch) searchWeather();
    } else {
      setStatus("Cleared browser API key.", "warn");
    }
  });
}

init();
