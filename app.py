"""
JOL Energy BI Dashboard - Flask Application
"""
from flask import Flask, render_template, jsonify, request, send_file
from database import get_db, init_db, CITIES, SUPPLIER_CATEGORIES, BUYER_PRODUCTS, BUYER_INDUSTRIES
import io, csv, json
from datetime import datetime

app = Flask(__name__)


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


@app.route("/")
def dashboard():
    return render_template("index.html")

@app.route("/suppliers")
def suppliers_page():
    return render_template("suppliers.html")

@app.route("/buyers")
def buyers_page():
    return render_template("buyers.html")

@app.route("/collection")
def collection_page():
    return render_template("collection.html")

@app.route("/market")
def market_page():
    return render_template("market.html")

@app.route("/analytics")
def analytics_page():
    return render_template("analytics.html")

@app.route("/reports")
def reports_page():
    return render_template("reports.html")


# ─────────────────────────────────────────────────────────────────────────────
# API – EXECUTIVE KPIs
# ─────────────────────────────────────────────────────────────────────────────


@app.route("/api/kpis")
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
            qualified_suppliers / max(1, c.execute("SELECT COUNT(*) FROM suppliers WHERE stage='Lead'").fetchone()[0])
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
def api_suppliers_by_city():
    db = get_db()
    rows = db.execute("SELECT city, COUNT(*) as count FROM suppliers GROUP BY city ORDER BY count DESC").fetchall()
    db.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/suppliers/by-category")
def api_suppliers_by_category():
    db = get_db()
    rows = db.execute("SELECT category, COUNT(*) as count FROM suppliers GROUP BY category ORDER BY count DESC").fetchall()
    db.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/suppliers/monthly-growth")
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
def api_buyer_funnel():
    db = get_db()
    c = db.cursor()
    stages = ["Lead", "Contacted", "Sample Requested", "Discussion Stage", "LOI Received"]
    data = {s: c.execute("SELECT COUNT(*) FROM buyers WHERE stage=?", (s,)).fetchone()[0] for s in stages}
    db.close()
    return jsonify(data)


@app.route("/api/buyers/by-industry")
def api_buyers_by_industry():
    db = get_db()
    rows = db.execute("SELECT industry, COUNT(*) as count FROM buyers GROUP BY industry ORDER BY count DESC").fetchall()
    db.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/buyers/by-product")
def api_buyers_by_product():
    db = get_db()
    rows = db.execute("SELECT product_interest, COUNT(*) as count FROM buyers GROUP BY product_interest ORDER BY count DESC").fetchall()
    db.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/buyers/monthly-trend")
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
def api_collection_points():
    db = get_db()
    rows = db.execute("SELECT * FROM collection_points ORDER BY monthly_volume_kg DESC").fetchall()
    db.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/collection/by-city")
def api_collection_by_city():
    db = get_db()
    rows = db.execute(
        "SELECT city, SUM(monthly_volume_kg) as total_volume, COUNT(*) as points FROM collection_points GROUP BY city ORDER BY total_volume DESC"
    ).fetchall()
    db.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/collection/monthly-trend")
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
def api_partner_ranking():
    db = get_db()
    rows = db.execute(
        "SELECT partner_name, city, monthly_volume_kg FROM collection_points WHERE is_active=1 ORDER BY monthly_volume_kg DESC LIMIT 10"
    ).fetchall()
    db.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/collection/map-data")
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
def api_market_prices():
    db = get_db()
    rows = db.execute("SELECT * FROM market_prices ORDER BY month").fetchall()
    db.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/market/latest")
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
