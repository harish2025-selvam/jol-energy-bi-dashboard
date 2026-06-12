"""
JOL Energy BI Dashboard - Flask Application
"""
from flask import Flask, render_template, jsonify, request, send_file, session, redirect, url_for, abort
from database import get_db, init_db, CITIES, SUPPLIER_CATEGORIES, BUYER_PRODUCTS, BUYER_INDUSTRIES
import io, csv, json
from datetime import datetime

app = Flask(__name__)

# Session-based authentication
app.config.update({
    "SECRET_KEY": "dev-secret-change-me",
    "SESSION_COOKIE_HTTPONLY": True,
    "SESSION_COOKIE_SAMESITE": "Lax",
})


def _current_user():
    return session.get("user")


def login_required(fn):
    def wrapper(*args, **kwargs):
        if not _current_user():
            next_url = request.path
            return redirect(url_for("login", next=next_url))
        return fn(*args, **kwargs)
    wrapper.__name__ = fn.__name__
    return wrapper



def auto_init_db():
    # On Render/Gunicorn, __main__ won’t run. Control demo DB init via env var.
    # Also prevents repeated reseeding when multiple workers start.
    import os

    if os.getenv("RUN_DB_INIT", "0") == "1":
        init_db()


auto_init_db()


# ─────────────────────────────────────────────────────────────────────────────
# PAGES
# ─────────────────────────────────────────────────────────────────────────────


@app.route("/login")
def login():
    return render_template("login.html")


@app.route("/auth/login", methods=["POST"])
def auth_login():
    db = get_db()
    c = db.cursor()
    email = (request.form.get("email") or "").strip().lower()
    password = request.form.get("password") or ""

    # Demo credentials expect admin@jolenergy.com
    username = email.split("@")[0] if email.endswith("@jolenergy.com") else email

    row = c.execute("SELECT id, username, password, role FROM users WHERE username=?", (username,)).fetchone()
    db.close()

    if not row or row["password"] != password:
        return render_template("login.html", error="Invalid email or password."), 401

    session["user"] = {
        "id": row["id"],
        "username": row["username"],
        "role": row["role"],
        "login_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }

    next_url = request.args.get("next")
    if not next_url:
        next_url = "/"

    return redirect(next_url)


@app.route("/logout")
def logout():
    session.pop("user", None)
    return redirect(url_for("login"))


@app.route("/")
@login_required
def dashboard():
    return render_template("index.html")


@app.route("/suppliers")
@login_required
def suppliers_page():
    return render_template("suppliers.html")


@app.route("/buyers")
@login_required
def buyers_page():
    return render_template("buyers.html")


@app.route("/collection")
@login_required
def collection_page():
    return render_template("collection.html")


@app.route("/market")
@login_required
def market_page():
    return render_template("market.html")


@app.route("/analytics")
@login_required
def analytics_page():
    return render_template("analytics.html")


@app.route("/reports")
@login_required
def reports_page():
    return render_template("reports.html")



# ─────────────────────────────────────────────────────────────────────────────
# API – ENTERPRISE NOTIFICATIONS & ACTIVITY
# ─────────────────────────────────────────────────────────────────────────────


@app.route("/api/notifications")
@login_required
def api_notifications():
    db = get_db()
    c = db.cursor()

    # Time windows based on existing created_at/loi_date strings.
    # SQLite can compare timestamps lexicographically when formatted consistently (seed uses %Y-%m-%d %H:%M:%S).
    now = datetime.now()
    week_ago = (now.replace(hour=0, minute=0, second=0, microsecond=0) - __import__('datetime').timedelta(days=7)).strftime("%Y-%m-%d %H:%M:%S")
    month_ago = (now.replace(day=1, hour=0, minute=0, second=0, microsecond=0) - __import__('datetime').timedelta(days=1)).strftime("%Y-%m-%d %H:%M:%S")

    # Suppliers added this week
    new_suppliers_week = c.execute(
        "SELECT COUNT(*) FROM suppliers WHERE created_at >= ?",
        (week_ago,)
    ).fetchone()[0]

    # Buyers onboarded (this month)
    buyers_this_month = c.execute(
        "SELECT COUNT(*) FROM buyers WHERE created_at >= ?",
        (month_ago,)
    ).fetchone()[0]

    # LOIs received this month
    lois_this_month = c.execute(
        "SELECT COUNT(*) FROM lois WHERE loi_date >= ?",
        (month_ago,)
    ).fetchone()[0]

    # Collection volume increase % (latest month vs previous month)
    latest_month = c.execute("SELECT month FROM collection_monthly ORDER BY month DESC LIMIT 1").fetchone()
    prev_month = c.execute(
        "SELECT month FROM (SELECT DISTINCT month FROM collection_monthly ORDER BY month DESC LIMIT 2) ORDER BY month LIMIT 1"
    ).fetchone()

    latest_vol = 0
    prev_vol = 0
    if latest_month:
        latest_vol = c.execute(
            "SELECT SUM(volume_kg) FROM collection_monthly WHERE month=?",
            (latest_month[0],)
        ).fetchone()[0] or 0
    if prev_month:
        prev_vol = c.execute(
            "SELECT SUM(volume_kg) FROM collection_monthly WHERE month=?",
            (prev_month[0],)
        ).fetchone()[0] or 0

    collection_increase_pct = round(((latest_vol - prev_vol) / prev_vol * 100) if prev_vol else 0, 1)

    # Market price movement alerts (max absolute change across materials for latest month)
    latest_m = c.execute("SELECT MAX(month) FROM market_prices").fetchone()[0]
    prev_m = c.execute(
        "SELECT month FROM (SELECT DISTINCT month FROM market_prices ORDER BY month DESC LIMIT 2) ORDER BY month LIMIT 1"
    ).fetchone()[0]

    changes = c.execute(
        """
        SELECT cur.material,
               cur.price_per_kg AS cur_price,
               prev.price_per_kg AS prev_price
        FROM market_prices cur
        JOIN market_prices prev
          ON prev.material = cur.material AND prev.month=?
        WHERE cur.month=?
        """,
        (prev_m, latest_m)
    ).fetchall()

    alerts = []
    for r in changes:
        prev_p = r["prev_price"] or r["cur_price"]
        cur_p = r["cur_price"]
        pct = round(((cur_p - prev_p) / prev_p * 100) if prev_p else 0, 2)
        alerts.append((pct, r["material"]))

    # pick top 2 alerts by absolute move
    alerts.sort(key=lambda x: abs(x[0]), reverse=True)
    top_alerts = alerts[:2]

    items = [
        {"icon": "🏷️", "title": "New suppliers added this week", "detail": f"{new_suppliers_week} new supplier registrations"},
        {"icon": "🧾", "title": "New buyers onboarded", "detail": f"{buyers_this_month} buyers added this month"},
        {"icon": "📄", "title": "LOIs received this month", "detail": f"{lois_this_month} LOIs recorded"},
        {"icon": "📦", "title": "Collection volume increase %", "detail": f"{collection_increase_pct}% vs previous month"},
    ]

    if top_alerts:
        a0 = top_alerts[0]
        direction0 = "up" if a0[0] >= 0 else "down"
        detail0 = f"{a0[1]}: {a0[0]}% ({direction0})"
        if len(top_alerts) > 1:
            a1 = top_alerts[1]
            direction1 = "up" if a1[0] >= 0 else "down"
            detail1 = f"{a1[1]}: {a1[0]}% ({direction1})"
            detail = f"{detail0} | {detail1}"
        else:
            detail = detail0

        items.append({
            "icon": "📈",
            "title": "Market price movement alerts",
            "detail": detail,
        })
    else:
        items.append({"icon": "📈", "title": "Market price movement alerts", "detail": "No market movement data available."})


    db.close()
    return jsonify({"items": items})


@app.route("/api/activity")
@login_required
def api_activity():
    db = get_db()
    c = db.cursor()

    # Build a synthetic activity feed from latest record dates.
    # Supplier registered
    supplier_rows = c.execute(
        "SELECT company_name, created_at FROM suppliers ORDER BY created_at DESC LIMIT 4"
    ).fetchall()

    buyer_rows = c.execute(
        "SELECT company_name, created_at FROM buyers ORDER BY created_at DESC LIMIT 3"
    ).fetchall()

    loi_rows = c.execute(
        "SELECT company_name, loi_date FROM lois ORDER BY loi_date DESC LIMIT 3"
    ).fetchall()

    coll_rows = c.execute(
        "SELECT partner_name, created_at FROM collection_points WHERE is_active=1 ORDER BY created_at DESC LIMIT 3"
    ).fetchall()

    activities = []
    for r in supplier_rows:
        activities.append({
            "title": "Supplier registered",
            "detail": r["company_name"],
            "timestamp": r["created_at"].replace('T',' ')
        })
    for r in buyer_rows:
        activities.append({
            "title": "Buyer added",
            "detail": r["company_name"],
            "timestamp": r["created_at"].replace('T',' ')
        })
    for r in loi_rows:
        activities.append({
            "title": "LOI received",
            "detail": r["company_name"],
            "timestamp": str(r["loi_date"]).replace('T',' ')
        })
    for r in coll_rows:
        activities.append({
            "title": "Collection point activated",
            "detail": r["partner_name"],
            "timestamp": r["created_at"].replace('T',' ')
        })

    # Sort by timestamp desc (string format is consistent)
    activities.sort(key=lambda x: x["timestamp"], reverse=True)
    activities = activities[:10]

    db.close()
    return jsonify({"activities": activities})


# ─────────────────────────────────────────────────────────────────────────────
# API – EXECUTIVE KPIs
# ─────────────────────────────────────────────────────────────────────────────


@app.route("/api/kpis")
@login_required
def api_kpis():

    db = get_db()
    c = db.cursor()

    total_suppliers = c.execute("SELECT COUNT(*) FROM suppliers").fetchone()[0]
    qualified_suppliers = c.execute("SELECT COUNT(*) FROM suppliers WHERE stage IN ('Qualified','Interested','LOI Received')").fetchone()[0]
    contacted_suppliers = c.execute("SELECT COUNT(*) FROM suppliers WHERE stage != 'Lead'").fetchone()[0]
    total_buyers = c.execute("SELECT COUNT(*) FROM buyers").fetchone()[0]
    active_points = c.execute("SELECT COUNT(*) FROM collection_points WHERE is_active=1").fetchone()[0]
    lois_count = c.execute("SELECT COUNT(*) FROM lois").fetchone()[0]

    # Latest month collection volume
    latest_month = c.execute("SELECT month FROM collection_monthly ORDER BY month DESC LIMIT 1").fetchone()
    monthly_volume = 0
    if latest_month:
        row = c.execute("SELECT SUM(volume_kg) FROM collection_monthly WHERE month=?", (latest_month[0],)).fetchone()
        monthly_volume = round(row[0] or 0, 2)

    # Revenue Potential: monthly_volume × avg latest price
    avg_price = c.execute(
        "SELECT AVG(price_per_kg) FROM market_prices WHERE month=(SELECT MAX(month) FROM market_prices)"
    ).fetchone()[0] or 0
    revenue_potential = round(monthly_volume * avg_price * 83, 2)  # USD→INR @83

    supplier_conv_rate = round((qualified_suppliers / contacted_suppliers * 100) if contacted_suppliers else 0, 1)

    # Defensive: ensure KPI always returns a real number (frontend expects a value + "%")
    if supplier_conv_rate is None:
        supplier_conv_rate = 0.0

    # do NOT close the DB connection early; the code below still uses `c` for KPI computations

    return jsonify({
        "total_suppliers": total_suppliers,
        "qualified_suppliers": qualified_suppliers,
        "total_buyers": total_buyers,
        "active_collection_points": active_points,
        "monthly_collection_volume": monthly_volume,
        "lois_received": lois_count,
        "revenue_potential_inr": revenue_potential,
"supplier_conversion_rate": supplier_conv_rate,

        "buyer_conversion_rate": round((
            c.execute("SELECT COUNT(*) FROM buyers WHERE stage IN ('Discussion Stage','LOI Received')").fetchone()[0] /
            max(1, c.execute("SELECT COUNT(*) FROM buyers WHERE stage IN ('Contacted','Sample Requested','Discussion Stage','LOI Received')").fetchone()[0])
        ) * 100, 1),

        "lead_qualification_rate": round((
            qualified_suppliers / max(1, total_suppliers)
        ) * 100, 1),

        "loi_success_rate": round((
            lois_count / max(1, (qualified_suppliers + c.execute("SELECT COUNT(*) FROM buyers WHERE stage IN ('Discussion Stage','LOI Received')").fetchone()[0]))
        ) * 100, 2),


        "monthly_growth_percentage": 0,
        "city_contribution_pct": 0
    })
    db.close()


# ─────────────────────────────────────────────────────────────────────────────
# API – SUPPLIERS
# ─────────────────────────────────────────────────────────────────────────────

@app.route("/api/suppliers")
@login_required
def api_suppliers():

    db = get_db()
    c = db.cursor()
    city = request.args.get("city", "")
    category = request.args.get("category", "")
    stage = request.args.get("stage", "")
    search = request.args.get("search", "")
    page = int(request.args.get("page", 1))
    per_page = int(request.args.get("per_page", 20))

    query = "SELECT * FROM suppliers WHERE 1=1"
    params = []
    if city:
        query += " AND city=?"; params.append(city)
    if category:
        query += " AND category=?"; params.append(category)
    if stage:
        query += " AND stage=?"; params.append(stage)
    if search:
        query += " AND company_name LIKE ?"; params.append(f"%{search}%")

    total = c.execute(f"SELECT COUNT(*) FROM ({query})", params).fetchone()[0]
    rows = c.execute(query + f" ORDER BY created_at DESC LIMIT {per_page} OFFSET {(page-1)*per_page}", params).fetchall()
    db.close()
    return jsonify({"total": total, "page": page, "data": [dict(r) for r in rows]})


@app.route("/api/suppliers/funnel")
@login_required
def api_supplier_funnel():

    db = get_db()
    c = db.cursor()
    stages = ["Lead", "Contacted", "Qualified", "Interested", "LOI Received"]
    data = {}
    for s in stages:
        data[s] = c.execute("SELECT COUNT(*) FROM suppliers WHERE stage=?", (s,)).fetchone()[0]
    db.close()
    return jsonify(data)


@app.route("/api/suppliers/by-city")
@login_required
def api_suppliers_by_city():

    db = get_db()
    rows = db.execute("SELECT city, COUNT(*) as count FROM suppliers GROUP BY city ORDER BY count DESC").fetchall()
    db.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/suppliers/by-category")
@login_required
def api_suppliers_by_category():

    db = get_db()
    rows = db.execute("SELECT category, COUNT(*) as count FROM suppliers GROUP BY category ORDER BY count DESC").fetchall()
    db.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/suppliers/monthly-growth")
@login_required
def api_supplier_monthly_growth():

    db = get_db()
    rows = db.execute(
        "SELECT strftime('%Y-%m', created_at) as month, COUNT(*) as count FROM suppliers GROUP BY month ORDER BY month"
    ).fetchall()
    db.close()
    return jsonify([dict(r) for r in rows])


# ─────────────────────────────────────────────────────────────────────────────
# API – BUYERS
# ─────────────────────────────────────────────────────────────────────────────

@app.route("/api/buyers")
@login_required
def api_buyers():

    db = get_db()
    c = db.cursor()
    city = request.args.get("city", "")
    industry = request.args.get("industry", "")
    stage = request.args.get("stage", "")
    search = request.args.get("search", "")
    page = int(request.args.get("page", 1))
    per_page = int(request.args.get("per_page", 20))

    query = "SELECT * FROM buyers WHERE 1=1"
    params = []
    if city:
        query += " AND city=?"; params.append(city)
    if industry:
        query += " AND industry=?"; params.append(industry)
    if stage:
        query += " AND stage=?"; params.append(stage)
    if search:
        query += " AND company_name LIKE ?"; params.append(f"%{search}%")

    total = c.execute(f"SELECT COUNT(*) FROM ({query})", params).fetchone()[0]
    rows = c.execute(query + f" ORDER BY created_at DESC LIMIT {per_page} OFFSET {(page-1)*per_page}", params).fetchall()
    db.close()
    return jsonify({"total": total, "page": page, "data": [dict(r) for r in rows]})


@app.route("/api/buyers/funnel")
@login_required
def api_buyer_funnel():

    db = get_db()
    c = db.cursor()
    stages = ["Lead", "Contacted", "Sample Requested", "Discussion Stage", "LOI Received"]
    data = {s: c.execute("SELECT COUNT(*) FROM buyers WHERE stage=?", (s,)).fetchone()[0] for s in stages}
    db.close()
    return jsonify(data)


@app.route("/api/buyers/by-industry")
@login_required
def api_buyers_by_industry():

    db = get_db()
    rows = db.execute("SELECT industry, COUNT(*) as count FROM buyers GROUP BY industry ORDER BY count DESC").fetchall()
    db.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/buyers/by-product")
@login_required
def api_buyers_by_product():

    db = get_db()
    rows = db.execute("SELECT product_interest, COUNT(*) as count FROM buyers GROUP BY product_interest ORDER BY count DESC").fetchall()
    db.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/buyers/monthly-trend")
@login_required
def api_buyer_monthly_trend():

    db = get_db()
    rows = db.execute(
        "SELECT strftime('%Y-%m', created_at) as month, COUNT(*) as count FROM buyers GROUP BY month ORDER BY month"
    ).fetchall()
    db.close()
    return jsonify([dict(r) for r in rows])


# ─────────────────────────────────────────────────────────────────────────────
# API – COLLECTION
# ─────────────────────────────────────────────────────────────────────────────

@app.route("/api/collection/points")
@login_required
def api_collection_points():

    db = get_db()
    rows = db.execute("SELECT * FROM collection_points ORDER BY monthly_volume_kg DESC").fetchall()
    db.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/collection/by-city")
@login_required
def api_collection_by_city():


    db = get_db()
    rows = db.execute(
        "SELECT city, SUM(monthly_volume_kg) as total_volume, COUNT(*) as points FROM collection_points GROUP BY city ORDER BY total_volume DESC"
    ).fetchall()
    db.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/collection/monthly-trend")
@login_required
def api_collection_monthly_trend():

    db = get_db()
    city = request.args.get("city", "")
    if city:
        rows = db.execute(
            "SELECT month, SUM(volume_kg) as volume FROM collection_monthly WHERE city=? GROUP BY month ORDER BY month",
            (city,)
        ).fetchall()
    else:
        rows = db.execute(
            "SELECT month, SUM(volume_kg) as volume FROM collection_monthly GROUP BY month ORDER BY month"
        ).fetchall()
    db.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/collection/partner-ranking")
@login_required
def api_partner_ranking():
    db = get_db()
    rows = db.execute(
        "SELECT partner_name, city, monthly_volume_kg FROM collection_points WHERE is_active=1 ORDER BY monthly_volume_kg DESC LIMIT 10"
    ).fetchall()
    db.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/collection/map-data")
@login_required
def api_collection_map():
    city_coords = {
        "Chennai": [13.0827, 80.2707], "Coimbatore": [11.0168, 76.9558],
        "Tiruppur": [11.1085, 77.3411], "Erode": [11.3410, 77.7172],
        "Salem": [11.6643, 78.1460], "Hosur": [12.7409, 77.8253],
        "Trichy": [10.7905, 78.7047], "Madurai": [9.9252, 78.1198],
        "Bengaluru": [12.9716, 77.5946], "Mysuru": [12.2958, 76.6394],
        "Kochi": [9.9312, 76.2673], "Hyderabad": [17.3850, 78.4867]
    }
    db = get_db()
    rows = db.execute(
        "SELECT city, SUM(monthly_volume_kg) as volume, COUNT(*) as points FROM collection_points GROUP BY city"
    ).fetchall()
    db.close()
    result = []
    for r in rows:
        coords = city_coords.get(r["city"], [0, 0])
        result.append({"city": r["city"], "lat": coords[0], "lng": coords[1],
                       "volume": r["volume"], "points": r["points"]})
    return jsonify(result)


# ─────────────────────────────────────────────────────────────────────────────
# API – MARKET INTELLIGENCE
# ─────────────────────────────────────────────────────────────────────────────

@app.route("/api/market/prices")
@login_required
def api_market_prices():
    db = get_db()
    rows = db.execute("SELECT * FROM market_prices ORDER BY month").fetchall()
    db.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/market/latest")
@login_required
def api_market_latest():
    db = get_db()
    rows = db.execute(
        "SELECT material, price_per_kg, month FROM market_prices WHERE month=(SELECT MAX(month) FROM market_prices)"
    ).fetchall()
    # Calculate change from previous month
    prev_rows = db.execute(
        """SELECT material, price_per_kg FROM market_prices
           WHERE month=(SELECT month FROM (SELECT DISTINCT month FROM market_prices ORDER BY month DESC LIMIT 2) ORDER BY month LIMIT 1)"""
    ).fetchall()
    prev = {r["material"]: r["price_per_kg"] for r in prev_rows}
    result = []
    for r in rows:
        change = round(((r["price_per_kg"] - prev.get(r["material"], r["price_per_kg"])) /
                        prev.get(r["material"], r["price_per_kg"])) * 100, 2)
        result.append({"material": r["material"], "price": r["price_per_kg"],
                       "month": r["month"], "change_pct": change})
    db.close()
    return jsonify(result)


@app.route("/api/market/trend")
@login_required
def api_market_trend():
    db = get_db()
    material = request.args.get("material", "Lithium Carbonate")
    rows = db.execute(
        "SELECT month, price_per_kg FROM market_prices WHERE material=? ORDER BY month",
        (material,)
    ).fetchall()
    db.close()
    return jsonify([dict(r) for r in rows])


# ─────────────────────────────────────────────────────────────────────────────
# API – ANALYTICS & INSIGHTS
# ─────────────────────────────────────────────────────────────────────────────

@app.route("/api/analytics/insights")
@login_required
def api_insights():
    db = get_db()
    c = db.cursor()

    # 1. Best city by supplier count
    top_city = c.execute("SELECT city, COUNT(*) as cnt FROM suppliers GROUP BY city ORDER BY cnt DESC LIMIT 1").fetchone()

    # 2. Best supplier category
    top_cat = c.execute("SELECT category, COUNT(*) as cnt FROM suppliers GROUP BY category ORDER BY cnt DESC LIMIT 1").fetchone()

    # 3. Highest demand product
    top_product = c.execute("SELECT product_interest, COUNT(*) as cnt FROM buyers GROUP BY product_interest ORDER BY cnt DESC LIMIT 1").fetchone()

    # 4. Supplier conversion rate
    contacted = c.execute("SELECT COUNT(*) FROM suppliers WHERE stage != 'Lead'").fetchone()[0]
    qualified = c.execute("SELECT COUNT(*) FROM suppliers WHERE stage IN ('Qualified','Interested','LOI Received')").fetchone()[0]
    sup_conv = round((qualified / contacted * 100) if contacted else 0, 1)

    # 5. Buyer conversion rate
    b_contacted = c.execute("SELECT COUNT(*) FROM buyers WHERE stage != 'Lead'").fetchone()[0]
    b_discussion = c.execute("SELECT COUNT(*) FROM buyers WHERE stage IN ('Discussion Stage','LOI Received')").fetchone()[0]
    buy_conv = round((b_discussion / b_contacted * 100) if b_contacted else 0, 1)

    # 6. Collection growth rate
    months = c.execute("SELECT month, SUM(volume_kg) as vol FROM collection_monthly GROUP BY month ORDER BY month DESC LIMIT 2").fetchall()
    growth_rate = 0
    if len(months) == 2:
        curr, prev = months[0]["vol"], months[1]["vol"]
        growth_rate = round(((curr - prev) / prev * 100) if prev else 0, 1)

    # 7. Best performing collection city
    top_coll_city = c.execute(
        "SELECT city, SUM(volume_kg) as vol FROM collection_monthly WHERE month=(SELECT MAX(month) FROM collection_monthly) GROUP BY city ORDER BY vol DESC LIMIT 1"
    ).fetchone()

    # 8. LOI total value
    total_loi_value = c.execute("SELECT SUM(value_inr) FROM lois WHERE status='Active'").fetchone()[0] or 0

    # 9. Monthly collection volume
    latest_vol = c.execute("SELECT SUM(volume_kg) FROM collection_monthly WHERE month=(SELECT MAX(month) FROM collection_monthly)").fetchone()[0] or 0
    prev_vol_row = c.execute(
        "SELECT SUM(volume_kg) as vol FROM collection_monthly WHERE month=(SELECT month FROM (SELECT DISTINCT month FROM collection_monthly ORDER BY month DESC LIMIT 2) ORDER BY month LIMIT 1)"
    ).fetchone()
    prev_vol = prev_vol_row[0] or 0

    db.close()

    insights = [
        {"icon": "🏆", "title": "Top Performing City", "value": top_city["city"] if top_city else "N/A",
         "detail": f"{top_city['cnt']} supplier leads" if top_city else "", "type": "success"},
        {"icon": "⚡", "title": "Best Supplier Category", "value": top_cat["category"] if top_cat else "N/A",
         "detail": f"{top_cat['cnt']} leads generated" if top_cat else "", "type": "info"},
        {"icon": "💎", "title": "Highest Demand Material", "value": top_product["product_interest"] if top_product else "N/A",
         "detail": f"{top_product['cnt']} buyer inquiries" if top_product else "", "type": "warning"},
        {"icon": "📈", "title": "Supplier Conversion Rate", "value": f"{sup_conv}%",
         "detail": f"{qualified} qualified of {contacted} contacted", "type": "success"},
        {"icon": "🤝", "title": "Buyer Conversion Rate", "value": f"{buy_conv}%",
         "detail": f"{b_discussion} in discussions of {b_contacted} contacted", "type": "info"},
        {"icon": "🚀", "title": "Collection Growth Rate", "value": f"{growth_rate}%",
         "detail": "Month-over-month volume growth", "type": "success" if growth_rate >= 0 else "danger"},
        {"icon": "📍", "title": "Top Collection City", "value": top_coll_city["city"] if top_coll_city else "N/A",
         "detail": f"{round(top_coll_city['vol'],0)} kg this month" if top_coll_city else "", "type": "warning"},
        {"icon": "💰", "title": "Total LOI Value", "value": f"₹{round(total_loi_value/1e7, 2)} Cr",
         "detail": "Cumulative LOI pipeline value", "type": "success"},
    ]

    recommendations = [
        {"priority": "High", "area": "Supplier Acquisition",
         "text": f"Focus expansion in {top_city['city'] if top_city else 'top cities'} — highest lead density. Consider dedicated BD resources for this region."},
        {"priority": "High", "area": "Buyer Outreach",
         "text": f"Prioritize outreach to {top_product['product_interest'] if top_product else 'key'} buyers. Demand signal is strongest — accelerate sample dispatch."},
        {"priority": "Medium", "area": "Collection Efficiency",
         "text": f"Collection grew {growth_rate}% MoM. {'Scale logistics in high-volume cities.' if growth_rate > 5 else 'Investigate bottlenecks in lower-performing cities.'}"},
        {"priority": "Medium", "area": "LOI Conversion",
         "text": "Accelerate LOI-to-contract conversion. Engage legal team to fast-track agreement finalization within 30 days."},
        {"priority": "Low", "area": "Market Intelligence",
         "text": "Lithium Carbonate prices trending upward. Lock in buyer contracts at current rates to maximize margin."},
        {"priority": "Low", "area": "Network Expansion",
         "text": "Mysuru and Trichy show low collection density. Appoint local aggregators to expand geographic coverage."},
    ]

    return jsonify({"insights": insights, "recommendations": recommendations})


@app.route("/api/analytics/conversion-funnel")
@login_required
def api_conversion_funnel():
    db = get_db()
    c = db.cursor()
    sup_stages = ["Lead", "Contacted", "Qualified", "Interested", "LOI Received"]
    buy_stages = ["Lead", "Contacted", "Sample Requested", "Discussion Stage", "LOI Received"]
    suppliers = [c.execute("SELECT COUNT(*) FROM suppliers WHERE stage=?", (s,)).fetchone()[0] for s in sup_stages]
    buyers = [c.execute("SELECT COUNT(*) FROM buyers WHERE stage=?", (s,)).fetchone()[0] for s in buy_stages]
    db.close()
    return jsonify({"supplier_stages": sup_stages, "supplier_counts": suppliers,
                    "buyer_stages": buy_stages, "buyer_counts": buyers})


# ─────────────────────────────────────────────────────────────────────────────
# API – REPORTS / EXPORT
# ─────────────────────────────────────────────────────────────────────────────

@app.route("/api/export/suppliers")
@login_required
def export_suppliers():
    db = get_db()
    rows = db.execute("SELECT company_name,category,city,stage,monthly_volume_kg,created_at FROM suppliers").fetchall()
    db.close()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Company", "Category", "City", "Stage", "Monthly Volume (kg)", "Created"])
    writer.writerows(rows)
    output.seek(0)
    return send_file(io.BytesIO(output.getvalue().encode()), mimetype="text/csv",
                     as_attachment=True, download_name="suppliers.csv")


@app.route("/api/export/buyers")
@login_required
def export_buyers():
    db = get_db()
    rows = db.execute("SELECT company_name,industry,city,stage,product_interest,monthly_demand_kg,created_at FROM buyers").fetchall()
    db.close()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Company", "Industry", "City", "Stage", "Product Interest", "Monthly Demand (kg)", "Created"])
    writer.writerows(rows)
    output.seek(0)
    return send_file(io.BytesIO(output.getvalue().encode()), mimetype="text/csv",
                     as_attachment=True, download_name="buyers.csv")


@app.route("/api/export/collection")
@login_required
def export_collection():
    db = get_db()
    rows = db.execute("SELECT partner_name,city,monthly_volume_kg,is_active FROM collection_points").fetchall()
    db.close()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Partner", "City", "Monthly Volume (kg)", "Active"])
    writer.writerows(rows)
    output.seek(0)
    return send_file(io.BytesIO(output.getvalue().encode()), mimetype="text/csv",
                     as_attachment=True, download_name="collection_points.csv")


@app.route("/api/report-summary")
@login_required
def api_report_summary():
    db = get_db()
    c = db.cursor()
    summary = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "suppliers": {
            "total": c.execute("SELECT COUNT(*) FROM suppliers").fetchone()[0],
            "by_stage": {r[0]: r[1] for r in c.execute("SELECT stage, COUNT(*) FROM suppliers GROUP BY stage").fetchall()},
            "by_city": {r[0]: r[1] for r in c.execute("SELECT city, COUNT(*) FROM suppliers GROUP BY city").fetchall()},
        },
        "buyers": {
            "total": c.execute("SELECT COUNT(*) FROM buyers").fetchone()[0],
            "by_stage": {r[0]: r[1] for r in c.execute("SELECT stage, COUNT(*) FROM buyers GROUP BY stage").fetchall()},
        },
        "collection": {
            "total_points": c.execute("SELECT COUNT(*) FROM collection_points").fetchone()[0],
            "monthly_volume": c.execute("SELECT SUM(volume_kg) FROM collection_monthly WHERE month=(SELECT MAX(month) FROM collection_monthly)").fetchone()[0],
        },
        "lois": {
            "count": c.execute("SELECT COUNT(*) FROM lois").fetchone()[0],
            "total_value_inr": c.execute("SELECT SUM(value_inr) FROM lois").fetchone()[0],
        }
    }
    db.close()
    return jsonify(summary)


# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    init_db()
    app.run(debug=True, port=5000)
