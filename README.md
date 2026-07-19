# Crime Pattern Prediction System

Django backend + Leaflet map dashboard that turns a historical crime CSV
into per-city risk scores, red/yellow/green danger zones, and a simple
next-month crime forecast per city.

## 1. Project structure

```
crime_prediction/
├── manage.py
├── requirements.txt
├── db.sqlite3                  ← created after first migrate
├── data/
│   └── crime_dataset.csv       ← your dataset (already copied in)
├── crime_prediction/           ← Django project settings
│   ├── settings.py
│   ├── urls.py
│   ├── wsgi.py / asgi.py
├── crimes/                     ← the Django app (all the logic lives here)
│   ├── models.py               ← Crime + CityRiskProfile tables
│   ├── admin.py                ← view raw data in Django admin
│   ├── views.py                ← page + JSON API endpoints
│   ├── urls.py
│   ├── ml/                     ← the "AI" layer — plain functions, no Django imports
│   │   ├── severity.py         ← crime-type severity weights (tune these!)
│   │   ├── city_coords.py      ← lat/long per city (dataset has none)
│   │   ├── forecast.py         ← monthly trend + next-month linear forecast
│   │   └── risk_scoring.py     ← combines everything into risk_score + zone
│   └── management/commands/
│       ├── load_crime_data.py      ← CSV -> Crime table
│       └── compute_risk_scores.py  ← Crime table -> CityRiskProfile table
├── templates/
│   └── map.html                ← dashboard page
└── static/
    ├── css/dashboard.css
    └── js/map.js                ← Leaflet + Chart.js logic
```

**Why split it this way:** everything under `crimes/ml/` is pure
pandas/numpy — no Django objects — so you can unit-test it, run it in
a Jupyter notebook, or swap in a fancier model later without touching
the Django plumbing. `views.py` just calls those functions and returns
JSON.

## 2. Setup

```bash
# 1. create + activate a virtual environment
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

# 2. install dependencies
pip install -r requirements.txt

# 3. create the database tables
python manage.py makemigrations
python manage.py migrate

# 4. load the CSV into the Crime table
python manage.py load_crime_data

# 5. compute risk scores + zones for every city
python manage.py compute_risk_scores

# 6. (optional) create an admin login to browse raw data
python manage.py createsuperuser

# 7. run the server
python manage.py runserver
```

Then open **http://127.0.0.1:8000/** — you'll see the dark dashboard
with colored markers per city. Click a marker to open its case file
(crime-type breakdown, monthly trend chart, forecast). Admin panel is
at **http://127.0.0.1:8000/admin/**.

## 3. ⚠️ Important data quirk I found and fixed

This CSV mixes date formats **across columns**:

| Column | Actual format |
|---|---|
| `Date of Occurrence` | MM-DD-YYYY |
| `Date Reported` | DD-MM-YYYY |
| `Time of Occurrence` | DD-MM-YYYY (date part) + HH:MM |
| `Date Case Closed` | DD-MM-YYYY |

If you parse all four columns with the same format string, pandas
silently mis-parses ~25% of `Date Reported` values (turns them into
`NaT` or swaps day/month). `load_crime_data.py` parses each column
with its own format — this is already handled, but **mention it in
your project report/viva** — spotting and fixing this kind of
inconsistency is exactly the sort of data-cleaning insight evaluators
like to see.

## 4. How the risk score works

For every city we compute 5 components, each normalized to 0–1:

| Component | What it measures | Weight |
|---|---|---|
| `volume_score` | crime count vs. other cities | 0.30 |
| `severity_score` | avg severity of crimes (see `severity.py`) | 0.30 |
| `weapon_rate` | % of crimes involving a weapon | 0.15 |
| `unresolved_rate` | % of cases NOT closed | 0.15 |
| `trend_score` | last-6-months vs. previous-6-months % change | 0.10 |

```
risk_score = Σ (weight × component)
```

Cities are then split into **Red / Yellow / Green by tertile** (top
third of scores = Red, middle third = Yellow, bottom third = Green) —
this gives a meaningful *relative* ranking even when raw crime counts
are close across cities. You can switch to fixed thresholds in
`risk_scoring.py` if you'd rather have an absolute cutoff.

**To tune the model:** edit `WEIGHTS` in `crimes/ml/risk_scoring.py`
or the numbers in `crimes/ml/severity.py`, then re-run
`python manage.py compute_risk_scores` (or click "Recompute risk" on
the dashboard, which calls the same logic via `/api/recompute/`).

## 5. Forecasting

`crimes/ml/forecast.py` builds a monthly crime-count series per city
and fits `numpy.polyfit` (a simple linear trend) to extrapolate one
month ahead. It's intentionally simple so it's easy to explain in a
viva. **Natural upgrade path** if you want a stronger "AI" story:
swap `predict_next_month()` for `Prophet` or a `statsmodels` ARIMA
model — the function signature (`monthly series in -> a number out`)
stays the same, so nothing else needs to change.

## 6. API endpoints

| Endpoint | Returns |
|---|---|
| `GET /` | Dashboard page |
| `GET /api/cities/risk/` | All cities: lat/long, risk score, zone |
| `GET /api/city/<city>/stats/` | Crime-type breakdown, monthly trend, victim stats |
| `GET /api/city/<city>/predict/` | Forecasted next-month crime count |
| `POST /api/recompute/` | Recalculate all risk scores from current DB |

## 7. Ideas to extend further

- **Hour-of-day × day-of-week heatmap** — you already have
  `Time of Occurrence`; a grid chart showing when crimes spike per
  city is a strong addition and easy to build with the data you have.
- **Crime-domain filter** — filter the map by `Crime Domain`
  (Violent Crime / Other Crime / Fire Accident / Traffic Fatality).
- **Police-deployment vs. crime-rate correlation** — you have
  `Police Deployed` per case; a scatter plot per city could suggest
  under/over-resourced areas.
- **Zone-change alerts** — store risk history over time and flag
  cities that moved Yellow → Red between recomputations.
- **Auth-gated admin actions** — restrict `/api/recompute/` to staff
  users only before deploying anywhere public.

## 8. Before deploying anywhere public

- Set `DEBUG = False` and a real `SECRET_KEY` (from an environment
  variable, not hardcoded) in `settings.py`.
- Set `ALLOWED_HOSTS` to your actual domain.
- Swap SQLite for Postgres (`DATABASES` in `settings.py`).
- Run `python manage.py collectstatic`.

## Future Scope
- Rule-based FAQ chatbot for user assistance
- Hour-of-day × day-of-week crime heatmap
- Zone-change history tracking (alert when a city moves Yellow → Red)
- Victim demographics dashboard
- Police-deployment vs. crime-rate correlation analysis
- PDF export of city crime reports
