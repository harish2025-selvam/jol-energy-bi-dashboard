# JOL Energy BI Dashboard — Lithium-Ion Battery Recycling Ecosystem

A full-stack Business Intelligence dashboard for **JOL Energy Pvt. Ltd.** to track:
- Supplier acquisition pipeline (200 demo leads)
- Buyer acquisition pipeline (100 demo leads)
- Collection network analytics (50 collection points + monthly volumes)
- Market intelligence (12 months commodity prices)
- Executive KPIs + advanced analytics & recommendations

Built with:
- **Backend:** Python Flask
- **Database:** SQLite (demo dataset auto-seeded on startup)
- **Frontend:** HTML/Jinja2, Bootstrap 5, CSS
- **Charts:** Chart.js
- **Map:** Leaflet (interactive geographic coverage)

---

## Features
- Enterprise dashboard layout (sidebar navigation + topbar)
- Executive KPI cards on the home dashboard
- Supplier module: funnel, distribution charts, and searchable/paginated table
- Buyer module: funnel, distribution charts, and searchable/paginated table
- Collection network module: rankings, monthly trend, and Leaflet map
- Market intelligence module: commodity price trends and derived MoM % change
- Analytics: conversion metrics + insights + rule-based recommendations
- Export CSV for Suppliers / Buyers / Collection
- Theme toggle (light/dark)

---

## Architecture (High Level)
- **Flask** serves pages (Jinja templates) and REST JSON endpoints under `/api/*`.
- Frontend JS fetches JSON from Flask endpoints and renders charts using **Chart.js**.
- **Leaflet** is used for the collection coverage map.
- All analytical data is read from **SQLite** (`jol_energy.db`).

Diagrams:
- Architecture: `architecture-diagram.mmd`
- ER Diagram: `er-diagram.mmd`

---

## Project Structure
- `app.py` — Flask app + REST APIs
- `database.py` — SQLite schema + demo data seeding
- `templates/` — HTML pages (index, suppliers, buyers, collection, market, analytics, reports)
- `static/css/` — styling (`style.css`)
- `static/js/` — shared frontend helpers (`main.js`)
- `jol_energy.db` — SQLite database file

---

## Installation Guide

### 1) Create environment
```bash
python -m venv venv
venv\Scripts\activate
```

### 2) Install dependencies
```bash
pip install flask requests
```

> `requests` is optional (used only for quick API checks). Flask is required.

### 3) Run the app
```bash
python app.py
```

Open:
- http://127.0.0.1:5000

---

## Demo Seed / Notes
- The app seeds **demo data on startup** (suppliers, buyers, collection points, monthly data, market prices, and LOIs).
- Debug mode is enabled by default (good for internship evaluation / local demo).

Admin seed (for demo):
- username: `admin`
- password: `admin123`

---

## API Quick Reference
- `/api/kpis` — executive KPI dashboard values
- `/api/suppliers/*` — supplier funnels, distributions, and table data
- `/api/buyers/*` — buyer funnels, distributions, and table data
- `/api/collection/*` — collection points, monthly trend, and map data
- `/api/market/*` — commodity price charts and latest values
- `/api/analytics/*` — insights, recommendations, and conversion metrics

---

## Screenshots
Place your screenshots in `Screenshots/`.

---

## Future Scope
- Authentication/authorization and role-based access
- Database normalization + foreign keys
- Indexing to optimize filter-heavy queries
- Export enhancements (PDF/Excel)
- Forecasting/ML for prices and lead scoring
- Accessibility improvements and expanded theming


