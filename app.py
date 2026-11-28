"""TripTrove - Flask tourism app. Run: python app.py"""
import os, sqlite3, requests
from functools import wraps
from flask import Flask, g, render_template, request, redirect, url_for, session, flash, jsonify, abort
from werkzeug.security import generate_password_hash, check_password_hash
from data import D

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-change-me")
DB = os.path.join(os.path.dirname(__file__), "triptrove.db")
CATS = ["Beaches","Mountains","Historical Places","Temples","Wildlife","Hill Stations","Adventure Tourism","Backwaters"]
SCHEMA = """
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT, email TEXT UNIQUE, pw TEXT);
CREATE TABLE IF NOT EXISTS destinations(id INTEGER PRIMARY KEY, name TEXT, state TEXT, category TEXT, lat REAL, lon REAL,
 season TEXT, temp TEXT, budget INT, fee INT, history TEXT, attractions TEXT, food TEXT, culture TEXT, tips TEXT, stay TEXT, nearby TEXT);
CREATE TABLE IF NOT EXISTS reviews(id INTEGER PRIMARY KEY, user_id INT, dest_id INT, rating INT, text TEXT);
CREATE TABLE IF NOT EXISTS saved(user_id INT, dest_id INT, kind TEXT, UNIQUE(user_id,dest_id,kind));
CREATE TABLE IF NOT EXISTS plans(id INTEGER PRIMARY KEY, user_id INT, dest_id INT, days INT, people INT, cost INT);
"""
WMO = {0:"Clear",1:"Mostly clear",2:"Partly cloudy",3:"Overcast",45:"Fog",51:"Drizzle",61:"Rain",63:"Rain",65:"Heavy rain",71:"Snow",80:"Showers",95:"Thunderstorm"}

def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB); g.db.row_factory = sqlite3.Row
    return g.db

@app.teardown_appcontext
def close_db(_):
    d = g.pop("db", None)
    if d: d.close()

def init_db():
    c = sqlite3.connect(DB); c.executescript(SCHEMA)
    if not c.execute("SELECT COUNT(*) FROM destinations").fetchone()[0]:
        c.executemany("INSERT INTO destinations(name,state,category,lat,lon,season,temp,budget,fee,history,attractions,food,culture,tips,stay,nearby) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", D)
    c.commit(); c.close()

def login_required(f):
    @wraps(f)
    def w(*a, **k):
        if "uid" not in session:
            flash("Log in to continue."); return redirect(url_for("auth", mode="login"))
        return f(*a, **k)
    return w

RATED = "SELECT d.*, ROUND(AVG(r.rating),1) rating, COUNT(r.id) n FROM destinations d LEFT JOIN reviews r ON r.dest_id=d.id"

@app.route("/")
def index():
    top = db().execute(RATED + " GROUP BY d.id ORDER BY rating DESC, d.id LIMIT 6").fetchall()
    recent = [db().execute("SELECT * FROM destinations WHERE id=?", (i,)).fetchone() for i in session.get("recent", [])]
    return render_template("index.html", top=top, cats=CATS, recent=recent)

@app.route("/explore")
def explore():
    q, state, cat, season = (request.args.get(k, "").strip() for k in ("q","state","cat","season"))
    budget = request.args.get("budget", type=int)
    sql, p = RATED + " WHERE 1=1", []
    if q: sql += " AND (d.name LIKE ? OR d.state LIKE ?)"; p += [f"%{q}%"]*2
    if state: sql += " AND d.state=?"; p.append(state)
    if cat: sql += " AND d.category=?"; p.append(cat)
    if season: sql += " AND d.season LIKE ?"; p.append(f"%{season}%")
    if budget: sql += " AND d.budget<=?"; p.append(budget)
    rows = db().execute(sql + " GROUP BY d.id ORDER BY d.name", p).fetchall()
    states = [r[0] for r in db().execute("SELECT DISTINCT state FROM destinations ORDER BY 1")]
    return render_template("explore.html", rows=rows, states=states, cats=CATS, f=request.args)

@app.route("/destination/<int:i>")
def destination(i):
    d = db().execute(RATED + " WHERE d.id=? GROUP BY d.id", (i,)).fetchone() or abort(404)
    revs = db().execute("SELECT r.*, u.name FROM reviews r JOIN users u ON u.id=r.user_id WHERE dest_id=? ORDER BY r.id DESC", (i,)).fetchall()
    saved = []
    if "uid" in session:
        saved = [r["kind"] for r in db().execute("SELECT kind FROM saved WHERE user_id=? AND dest_id=?", (session["uid"], i))]
    session["recent"] = ([i] + [x for x in session.get("recent", []) if x != i])[:5]
    return render_template("destination.html", d=d, revs=revs, saved=saved)

@app.route("/destination/<int:i>/review", methods=["POST"])
@login_required
def review(i):
    r = request.form.get("rating", type=int)
    if r and 1 <= r <= 5:
        db().execute("INSERT INTO reviews(user_id,dest_id,rating,text) VALUES(?,?,?,?)", (session["uid"], i, r, request.form.get("text","")[:500])); db().commit()
    return redirect(url_for("destination", i=i))

@app.route("/toggle/<int:i>/<kind>", methods=["POST"])
@login_required
def toggle(i, kind):
    if kind not in ("fav","wish"): abort(400)
    c = db().execute("DELETE FROM saved WHERE user_id=? AND dest_id=? AND kind=?", (session["uid"], i, kind))
    if c.rowcount == 0: db().execute("INSERT INTO saved VALUES(?,?,?)", (session["uid"], i, kind))
    db().commit(); return redirect(request.referrer or url_for("destination", i=i))

@app.route("/me")
@login_required
def me():
    q = "SELECT d.* FROM saved s JOIN destinations d ON d.id=s.dest_id WHERE s.user_id=? AND s.kind=?"
    u = session["uid"]
    plans = db().execute("SELECT p.*, d.name FROM plans p JOIN destinations d ON d.id=p.dest_id WHERE user_id=?", (u,)).fetchall()
    return render_template("me.html", favs=db().execute(q,(u,"fav")).fetchall(), wish=db().execute(q,(u,"wish")).fetchall(), plans=plans)

@app.route("/planner", methods=["GET","POST"])
def planner():
    dests = db().execute("SELECT id,name,state FROM destinations ORDER BY name").fetchall()
    plan = None
    if request.method == "POST":
        d = db().execute("SELECT * FROM destinations WHERE id=?", (request.form.get("dest", type=int),)).fetchone() or abort(404)
        days = max(1, min(request.form.get("days", 3, type=int), 14)); ppl = max(1, request.form.get("people", 1, type=int))
        prefs = request.form.getlist("prefs")
        spots = d["attractions"].split(";")
        if "food" in prefs: spots.append("Local food walk: " + d["food"].split(";")[0])
        if "culture" in prefs: spots.append("Cultural experience: " + d["culture"])
        itin = [spots[x::days] for x in range(days)]
        cost = (d["budget"] * days + d["fee"] * len(d["attractions"].split(";"))) * ppl
        plan = dict(d=d, days=days, people=ppl, itin=itin, cost=cost)
        if "uid" in session:
            db().execute("INSERT INTO plans(user_id,dest_id,days,people,cost) VALUES(?,?,?,?,?)", (session["uid"], d["id"], days, ppl, cost)); db().commit()
    return render_template("planner.html", dests=dests, plan=plan)

@app.route("/routes")
def routes():
    return render_template("routes.html", dests=db().execute("SELECT id,name,lat,lon FROM destinations ORDER BY name").fetchall())

@app.route("/food")
def food():
    return render_template("food.html", rows=db().execute("SELECT id,name,state,food,culture FROM destinations ORDER BY state").fetchall())

@app.route("/api/weather/<int:i>")
def weather(i):
    d = db().execute("SELECT lat,lon FROM destinations WHERE id=?", (i,)).fetchone() or abort(404)
    try:  # Open-Meteo: free, no API key. On failure we report it, never invent data.
        r = requests.get("https://api.open-meteo.com/v1/forecast", timeout=8, params={
            "latitude": d["lat"], "longitude": d["lon"], "timezone": "auto", "forecast_days": 5,
            "current": "temperature_2m,relative_humidity_2m,wind_speed_10m,weather_code",
            "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max"})
        r.raise_for_status(); j = r.json()
        j["current"]["label"] = WMO.get(j["current"]["weather_code"], "Mixed conditions")
        return jsonify(j)
    except Exception:
        return jsonify(error="Live weather is unavailable right now. Check your internet connection and try again."), 503

@app.route("/auth/<mode>", methods=["GET","POST"])
def auth(mode):
    if request.method == "POST":
        e, pw = request.form.get("email","").lower().strip(), request.form.get("pw","")
        if mode == "register":
            if len(pw) < 6 or "@" not in e: flash("Enter a valid email and a password of 6+ characters.")
            else:
                try:
                    c = db().execute("INSERT INTO users(name,email,pw) VALUES(?,?,?)", (request.form.get("name") or e, e, generate_password_hash(pw))); db().commit()
                    session["uid"], session["name"] = c.lastrowid, request.form.get("name") or e; return redirect(url_for("index"))
                except sqlite3.IntegrityError: flash("That email is already registered.")
        else:
            u = db().execute("SELECT * FROM users WHERE email=?", (e,)).fetchone()
            if u and check_password_hash(u["pw"], pw):
                session["uid"], session["name"] = u["id"], u["name"]; return redirect(url_for("index"))
            flash("Wrong email or password.")
    return render_template("auth.html", mode=mode)

@app.route("/logout")
def logout():
    session.clear(); return redirect(url_for("index"))

@app.errorhandler(404)
def nf(_): return render_template("base.html", body="<h2>Page not found</h2><a href='/'>Back home</a>"), 404

init_db()
if __name__ == "__main__":
    app.run(debug=True)
