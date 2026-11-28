# TripTrove – Explore Incredible India
Flask + SQLite + Bootstrap 5 + Leaflet. Weather: Open-Meteo (free, no key). Routes: OSRM public server.

## Run in VS Code
1. Install Python 3.10+ and open this folder in VS Code.
2. Terminal: `python -m venv venv` then `venv\Scripts\activate` (Windows) or `source venv/bin/activate`.
3. `pip install -r requirements.txt`
4. `python app.py` and open http://127.0.0.1:5000 (database is created and seeded on first run).

## Extend
Add rows to `data.py` (same tuple order), delete `triptrove.db`, and restart. Set `SECRET_KEY` in production.
Weather and routes need an internet connection; if unreachable, the site shows a clear message instead of fake data.
