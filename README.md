# Spotter — Weather-Aware Truck Routing

A full-stack **React + TypeScript + MapLibre GL** and **Django REST Framework** application that helps truck drivers and dispatchers choose the safest, fastest route based on **real-time forecast weather**, **checkpoint ETAs**, **load weight rules**, and a **0–48 hour corridor heatmap**.

---

## Key Features

- **3 Route Options (OSRM):** Fetches up to 3 distinct driving routes between origin and destination (using OSRM `alternatives=3` plus perpendicular corridor waypoint discovery when fewer than 3 alternatives exist).
- **ETA-Synchronized Checkpoint Sampling (10 / 25 / 50 mi):** Walks route step durations to compute exact truck arrival times (`ETA`) at every `10`, `25`, or `50`-mile marker and interpolates Open-Meteo hourly forecasts at each checkpoint's arrival timestamp.
- **Exact Risk & Load Weight Rules:**
  - **Wind:** `<25 mph` Low · `25–34` Moderate · `35–44` High · `45–54` Severe · `≥55 mph` No Travel
  - **Rain:** `<0.10 in/hr` Low · `0.10–0.25` Moderate · `0.25–0.50` High · `0.50–1.00` Severe · `>1.00` No Travel
  - **Snow:** `<0.5 in/hr` Low · `0.5–1.0` Moderate · `1.0–2.0` High · `2.0–3.0` Severe · `>3.0` No Travel
  - **Load Rules:**
    - `≥55 mph` → **No Travel** for any load
    - `45–54 mph` + `>30,000 lb` → **No Travel**
    - `35–44 mph` + `>40,000 lb` → **Severe**
- **Deterministic Route Ranking:** Ranks routes by:
  1. Avoiding No Travel exposure & **fewest Severe miles**
  2. **Fewest High miles**
  3. **Lowest distance-weighted average risk**
  4. **Shortest travel time**
- **60fps WebGL Map & 0–48h Corridor Heatmap:** Built with MapLibre GL JS (zero API keys needed using CARTO basemaps), rendering all 3 routes, interactive color-coded checkpoint popups, and a 0–48 hour forecast heatmap slider with Play/Pause animation and Risk/Wind/Rain/Snow metric switching.

---

## Architecture

```text
spotter-truck-routing/
├── backend/
│   ├── config/                 # Django settings, URLs, WhiteNoise SPA serving
│   └── routing/
│       ├── views.py            # /api/health/, /api/geocode/, /api/analyze-routes/
│       ├── serializers.py      # Request validation
│       ├── services/
│       │   ├── geocoding.py    # Photon + Nominatim autocomplete & coordinate lookup
│       │   ├── osrm_client.py  # 3-route OSRM client + detour fallback
│       │   ├── checkpoint_sampler.py  # 10/25/50-mile ETA sampler & polyline thinning
│       │   ├── weather_client.py      # Batched Open-Meteo forecast client + linear time interp
│       │   ├── risk_engine.py         # Wind/rain/snow + load rules + Voronoi route ranking
│       │   └── corridor_heatmap.py    # 0-48h multi-route corridor weather matrix
│       └── tests/              # Unit & API tests
├── frontend/
│   └── src/
│       ├── components/         # TripForm, RouteCards, CheckpointList, RoutingMap, ForecastSlider
│       ├── api.ts              # Backend API client
│       └── types.ts            # Shared TypeScript interfaces
├── Dockerfile                  # Single-container production build (React dist + Django/Gunicorn)
├── docker-compose.yml
└── render.yaml                 # 1-click Render deployment blueprint
```

---

## Local Development

### 1. Backend (Django)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python manage.py test -v 2
python manage.py runserver 8000
```

### 2. Frontend (React + Vite)
```powershell
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`. Vite automatically proxies `/api/*` requests to `http://127.0.0.1:8000`.

### 3. Docker (Full-Stack Production Container)
```powershell
docker compose up --build
```
Open `http://localhost:8000`.

---

## Hosting (Free Single-Container Deploy on Render)

1. Push this repository to **GitHub**.
2. Go to [Render](https://render.com) → **New +** → **Blueprint** (or **Web Service** using Docker), select your GitHub repo.
3. Render reads `render.yaml` and `Dockerfile`, builds the React frontend into `frontend/dist`, serves static assets with WhiteNoise, and starts Gunicorn on `$PORT`.
4. Verify `/api/health/` returns `{"status": "ok"}`.

*(Alternative split deploy: deploy `backend/` on Render/Railway and `frontend/` on Vercel with `VITE_API_BASE_URL=https://your-backend-url`.)*

---

## 5–10 Min Loom Walkthrough Outline

1. **Problem & Stack Overview (1 min):** React + MapLibre GL + Django REST Framework using OSRM, Photon/Nominatim, and Open-Meteo (zero paid API keys required).
2. **Live Demo (3–4 min):**
   - Pick a preset (e.g., *Denver → Omaha*) or enter custom cities, departure time, load weight, and `10 / 25 / 50 mi` interval.
   - Show all 3 routes ranked with Severe/High/Low mile breakdowns and the `#1 Recommended` explanation.
   - Change load weight (e.g., `25,000 lb` vs `35,000 lb` vs `45,000 lb`) to demonstrate load-rule escalations in real time.
   - Click checkpoints on the map and sidebar to inspect exact arrival ETA + weather + triggered rules.
   - Scrub and play the **0–48h Corridor Forecast Slider** and switch between **Risk / Wind / Rain / Snow** heatmap layers and Dark/Light map themes.
3. **Code Walkthrough (2–3 min):**
   - `risk_engine.py`: Exact threshold tables, load rules, Voronoi segment weighting, and 4-tier tie-breaker ranking.
   - `checkpoint_sampler.py`: Step-level duration interpolation for accurate checkpoint ETAs.
   - `weather_client.py` & `corridor_heatmap.py`: Spatial grid deduplication + batched Open-Meteo calls + precomputed 0–48h matrix for 60fps client-side slider scrubbing.
   - `RoutingMap.tsx`: MapLibre GL WebGL `heatmap` layer and dual-basemap switching.
4. **Tests & Deployment (1 min):** Run `python manage.py test` (12 unit/API tests) and show `Dockerfile` / live hosted URL.
