"""
JOL Energy BI Dashboard - Database Setup & Demo Data
"""
import sqlite3
import random
import os
from datetime import datetime, timedelta

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "jol_energy.db")

CITIES = ["Chennai", "Coimbatore", "Tiruppur", "Erode", "Salem",
          "Hosur", "Trichy", "Madurai", "Bengaluru", "Mysuru", "Kochi", "Hyderabad"]

SUPPLIER_CATEGORIES = [
    "E-Waste Collection Center", "Battery Aggregator", "Mobile Refurbishment",
    "Laptop Refurbishment", "EV Service Center", "EV Fleet Operator",
    "Battery Pack Manufacturer", "Telecom Battery Service"
]

SUPPLIER_STAGES = ["Lead", "Contacted", "Qualified", "Interested", "LOI Received"]
STAGE_WEIGHTS = [0.30, 0.25, 0.20, 0.15, 0.10]

BUYER_PRODUCTS = ["Nickel Sulphate", "Cobalt Sulphate", "Lithium Carbonate",
                  "Lithium Sulphate", "Manganese Sulphate"]

BUYER_INDUSTRIES = ["Battery Manufacturer", "Cathode Material Manufacturer",
                    "Chemical Manufacturer", "Electroplating Industry", "Research Organization"]

BUYER_STAGES = ["Lead", "Contacted", "Sample Requested", "Discussion Stage", "LOI Received"]
BUYER_STAGE_WEIGHTS = [0.30, 0.25, 0.20, 0.15, 0.10]

COMPANY_PREFIXES = ["GreenTech", "EcoPower", "BattLife", "CircuitMax", "VoltEdge",
                    "EnergyPlus", "PowerCell", "MetaVolt", "CoreEnergy", "NexGen"]
COMPANY_SUFFIXES = ["Solutions", "Industries", "Pvt Ltd", "Enterprises", "Technologies",
                    "Systems", "Group", "Corp", "Services", "Works"]


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    c = conn.cursor()

    c.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT DEFAULT 'admin',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS suppliers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            company_name TEXT NOT NULL,
            category TEXT NOT NULL,
            city TEXT NOT NULL,
            contact_person TEXT,
            phone TEXT,
            email TEXT,
            stage TEXT NOT NULL,
            monthly_volume_kg REAL DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS buyers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            company_name TEXT NOT NULL,
            industry TEXT NOT NULL,
            city TEXT NOT NULL,
            contact_person TEXT,
            phone TEXT,
            email TEXT,
            stage TEXT NOT NULL,
            product_interest TEXT NOT NULL,
            monthly_demand_kg REAL DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS collection_points (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            partner_name TEXT NOT NULL,
            city TEXT NOT NULL,
            address TEXT,
            monthly_volume_kg REAL DEFAULT 0,
            is_active INTEGER DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS collection_monthly (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            city TEXT NOT NULL,
            month TEXT NOT NULL,
            volume_kg REAL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS market_prices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            material TEXT NOT NULL,
            price_per_kg REAL NOT NULL,
            month TEXT NOT NULL,
            currency TEXT DEFAULT 'USD'
        );

        CREATE TABLE IF NOT EXISTS lois (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            entity_type TEXT NOT NULL,
            entity_id INTEGER NOT NULL,
            company_name TEXT NOT NULL,
            loi_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            value_inr REAL DEFAULT 0,
            status TEXT DEFAULT 'Active'
        );
    """)

    # Seed users
    c.execute("INSERT OR IGNORE INTO users (username, password, role) VALUES (?, ?, ?)",
              ("admin", "admin123", "admin"))

    conn.commit()
    _seed_data(conn)
    conn.close()
    print("Database initialized successfully.")


def _rand_date(days_back=365):
    return (datetime.now() - timedelta(days=random.randint(0, days_back))).strftime("%Y-%m-%d %H:%M:%S")


def _company_name():
    return f"{random.choice(COMPANY_PREFIXES)} {random.choice(COMPANY_SUFFIXES)}"


def _phone():
    return f"+91 {random.randint(70000,99999)}{random.randint(10000,99999)}"


def _email(company):
    domain = company.lower().replace(" ", "").replace(".", "")[:12]
    return f"contact@{domain}.com"


def _seed_data(conn):
    c = conn.cursor()

    # Clear existing data
    for tbl in ["suppliers", "buyers", "collection_points", "collection_monthly", "market_prices", "lois"]:
        c.execute(f"DELETE FROM {tbl}")

    random.seed(42)

    # ── Suppliers (200) ──────────────────────────────────────────────────────
    suppliers = []
    for _ in range(200):
        stage = random.choices(SUPPLIER_STAGES, weights=STAGE_WEIGHTS)[0]
        city = random.choice(CITIES)
        cat = random.choice(SUPPLIER_CATEGORIES)
        name = _company_name()
        vol = round(random.uniform(50, 2000), 2)
        suppliers.append((name, cat, city, "Contact Person", _phone(), _email(name),
                          stage, vol, _rand_date(), _rand_date(90)))
    c.executemany(
        "INSERT INTO suppliers (company_name,category,city,contact_person,phone,email,stage,monthly_volume_kg,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
        suppliers
    )

    # ── Buyers (100) ─────────────────────────────────────────────────────────
    buyers = []
    for _ in range(100):
        stage = random.choices(BUYER_STAGES, weights=BUYER_STAGE_WEIGHTS)[0]
        city = random.choice(CITIES)
        ind = random.choice(BUYER_INDUSTRIES)
        prod = random.choice(BUYER_PRODUCTS)
        name = _company_name()
        demand = round(random.uniform(100, 5000), 2)
        buyers.append((name, ind, city, "Contact Person", _phone(), _email(name),
                       stage, prod, demand, _rand_date(), _rand_date(90)))
    c.executemany(
        "INSERT INTO buyers (company_name,industry,city,contact_person,phone,email,stage,product_interest,monthly_demand_kg,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        buyers
    )

    # ── Collection Points (50) ───────────────────────────────────────────────
    points = []
    for i in range(50):
        city = CITIES[i % len(CITIES)]
        name = f"{city} Collection Hub {i+1}"
        vol = round(random.uniform(200, 3000), 2)
        points.append((name, city, f"{random.randint(1,200)}, Industrial Area, {city}", vol, 1, _rand_date(200)))
    c.executemany(
        "INSERT INTO collection_points (partner_name,city,address,monthly_volume_kg,is_active,created_at) VALUES (?,?,?,?,?,?)",
        points
    )

    # ── Collection Monthly (12 months × 12 cities) ───────────────────────────
    monthly = []
    base_volumes = {city: random.uniform(500, 3000) for city in CITIES}
    for i in range(12):
        month = (datetime.now() - timedelta(days=30 * (11 - i))).strftime("%Y-%m")
        for city in CITIES:
            vol = round(base_volumes[city] * (1 + 0.05 * i) + random.uniform(-100, 100), 2)
            monthly.append((city, month, vol))
    c.executemany("INSERT INTO collection_monthly (city,month,volume_kg) VALUES (?,?,?)", monthly)

    # ── Market Prices (12 months × 4 materials) ──────────────────────────────
    base_prices = {
        "Lithium Carbonate": 22.0,
        "Nickel": 14.5,
        "Cobalt": 33.0,
        "Battery Scrap": 2.8
    }
    prices = []
    for i in range(12):
        month = (datetime.now() - timedelta(days=30 * (11 - i))).strftime("%Y-%m")
        for mat, base in base_prices.items():
            price = round(base * (1 + random.uniform(-0.08, 0.12)) + i * 0.15, 2)
            prices.append((mat, price, month, "USD"))
    c.executemany("INSERT INTO market_prices (material,price_per_kg,month,currency) VALUES (?,?,?,?)", prices)

    # ── LOIs ─────────────────────────────────────────────────────────────────
    lois = []
    # From suppliers with LOI stage
    c.execute("SELECT id, company_name FROM suppliers WHERE stage='LOI Received'")
    for row in c.fetchall():
        lois.append(("supplier", row[0], row[1], _rand_date(60), round(random.uniform(500000, 5000000), 2), "Active"))
    # From buyers with LOI stage
    c.execute("SELECT id, company_name FROM buyers WHERE stage='LOI Received'")
    for row in c.fetchall():
        lois.append(("buyer", row[0], row[1], _rand_date(60), round(random.uniform(1000000, 8000000), 2), "Active"))
    c.executemany(
        "INSERT INTO lois (entity_type,entity_id,company_name,loi_date,value_inr,status) VALUES (?,?,?,?,?,?)",
        lois
    )

    conn.commit()


if __name__ == "__main__":
    init_db()
