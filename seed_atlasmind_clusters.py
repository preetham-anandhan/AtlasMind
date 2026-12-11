"""
Deterministic MongoDB Atlas Seeding Script for AtlasMind (4 Clusters).

Populates realistic, relationally consistent datasets for:
  1. Streaming & Media    -> database: atlasmind_streaming  (5,300 docs)
  2. E-Commerce           -> database: atlasmind_ecommerce  (5,200 docs)
  3. FinTech & Banking    -> database: atlasmind_fintech    (5,300 docs)
  4. SaaS & Analytics     -> database: atlasmind_saas       (5,200 docs)

Usage:
  python seed_atlasmind_clusters.py
  python seed_atlasmind_clusters.py --streaming "mongodb+srv://..." --fintech "mongodb+srv://..."
  python seed_atlasmind_clusters.py --dry-run
"""

import argparse
from datetime import datetime, timedelta, timezone
import os
import random
import time
from typing import Any, Dict, List, Tuple

from bson import ObjectId
from pymongo import MongoClient


CLUSTER_URIS: Dict[str, str] = {
    "streaming": os.getenv("ATLAS_STREAMING_URI", "PASTE_STREAMING_URI_HERE"),
    "ecommerce": os.getenv("ATLAS_ECOMMERCE_URI", "PASTE_ECOMMERCE_URI_HERE"),
    "fintech":   os.getenv("ATLAS_FINTECH_URI", "PASTE_FINTECH_URI_HERE"),
    "saas":      os.getenv("ATLAS_SAAS_URI", "PASTE_SAAS_URI_HERE"),
}

BATCH_SIZE = 500
BASE_NOW = datetime(2026, 12, 11, 12, 0, 0, tzinfo=timezone.utc)

FIRST_NAMES = [
    "Aarav", "Ananya", "Rohan", "Priya", "Vikram", "Sneha", "Kabir", "Meera",
    "Arjun", "Divya", "Siddharth", "Neha", "Aditya", "Kavya", "Rahul", "Pooja",
    "Ishaan", "Riya", "Nikhil", "Tanvi", "Liam", "Maya", "Noah", "Sophia",
    "Ethan", "Elena", "Lucas", "Aria", "Daniel", "Chloe",
]

LAST_NAMES = [
    "Sharma", "Patel", "Verma", "Nair", "Iyer", "Reddy", "Kulkarni", "Mehta",
    "Gupta", "Joshi", "Rao", "Malhotra", "Singh", "Bhat", "Desai", "Menon",
    "Kapoor", "Choudhary", "Agarwal", "Banerjee", "Miller", "Chen", "Walker",
    "Patil", "Kaur", "Das", "Sinha", "Bose", "Srinivasan", "Krishnan",
]

INDIAN_AND_GLOBAL_CITIES = [
    "Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Pune", "Chennai", "Kolkata",
    "Ahmedabad", "Jaipur", "Kochi", "Chandigarh", "Indore", "London",
    "Singapore", "New York", "Toronto", "San Francisco", "Dubai",
]

COUNTRIES = ["India", "United States", "United Kingdom", "Singapore", "Canada", "UAE", "Germany", "Australia"]


def _rand_dt(rng: random.Random, days_back: int = 90) -> datetime:
    offset_sec = rng.randint(0, days_back * 86400)
    return BASE_NOW - timedelta(seconds=offset_sec)


def _rand_person(rng: random.Random) -> Tuple[str, str]:
    first = rng.choice(FIRST_NAMES)
    last = rng.choice(LAST_NAMES)
    return f"{first} {last}", f"{first.lower()}.{last.lower()}{rng.randint(10, 999)}@example.com"


# ---------------------------------------------------------------------------
# 1. STREAMING & MEDIA (atlasmind_streaming: 5,300 docs)
# ---------------------------------------------------------------------------
def build_streaming_dataset(rng: random.Random) -> Dict[str, List[Dict[str, Any]]]:
    tiers = ["Free", "Basic", "Standard", "Premium"]
    tier_weights = [0.22, 0.28, 0.30, 0.20]
    tier_fees = {"Free": 0.0, "Basic": 7.99, "Standard": 13.99, "Premium": 19.99}

    users: List[Dict[str, Any]] = []
    high_churn_indices = set(rng.sample(range(1200), 216))  # 18% high-churn-risk

    for idx in range(1, 1201):
        name, email = _rand_person(rng)
        is_churn = (idx - 1) in high_churn_indices
        if is_churn:
            tier = rng.choice(["Basic", "Standard"])
            days_inactive = rng.randint(46, 89)
            avg_rating = round(rng.uniform(1.2, 2.45), 2)
        else:
            tier = rng.choices(tiers, weights=tier_weights, k=1)[0]
            days_inactive = rng.randint(0, 28)
            avg_rating = round(rng.uniform(3.1, 4.95), 2)

        users.append({
            "_id": ObjectId(),
            "user_id": f"USR-{idx:04d}",
            "name": name,
            "email": email,
            "country": rng.choices(COUNTRIES, weights=[0.42, 0.2, 0.1, 0.08, 0.06, 0.06, 0.04, 0.04], k=1)[0],
            "subscription_tier": tier,
            "monthly_fee": tier_fees[tier],
            "days_since_last_active": days_inactive,
            "avg_rating_given": avg_rating,
            "joined_at": _rand_dt(rng, days_back=360),
        })

    top_10_titles = [
        ("Quantum Horizon", "Sci-Fi", 148, 4.9),
        ("Silent Orbit", "Sci-Fi", 136, 4.8),
        ("Neon Monsoon", "Thriller", 129, 4.8),
        ("Velvet Meridian", "Drama", 142, 4.7),
        ("Aether Drift", "Action", 124, 4.7),
        ("Crimson Echo", "Thriller", 118, 4.6),
        ("Solaris Divide", "Sci-Fi", 152, 4.8),
        ("Obsidian Tide", "Drama", 131, 4.6),
        ("Glass Horizon", "Documentary", 104, 4.7),
        ("Midnight Frequency", "Action", 122, 4.5),
    ]
    title_adj = ["Shadow", "Golden", "Frozen", "Broken", "Endless", "Hidden", "Electric", "Secret", "Last", "Parallel", "Velvet", "Digital", "Iron", "Azure"]
    title_noun = ["Protocol", "Chronicle", "Harbor", "Signal", "Labyrinth", "Requiem", "Empire", "Voyage", "Mirage", "Cipher", "Pulse", "Frontier", "Bridge", "Origin"]
    genres = ["Sci-Fi", "Thriller", "Drama", "Action", "Documentary", "Comedy"]

    movies: List[Dict[str, Any]] = []
    for idx in range(1, 301):
        if idx <= 10:
            title, genre, dur, rating = top_10_titles[idx - 1]
            views = rng.randint(48000, 92000) - (idx * 2500)
            watch_mins = views * rng.randint(85, 115)
            synopsis = (
                f"{title} follows an elite investigative crew navigating high-stakes technological anomalies across interconnected timelines. "
                f"Critically acclaimed for its atmospheric score and mind-bending time loop twists, it has become a flagship {genre} phenomenon. "
                f"Viewers consistently praise the immersive cinematography and razor-sharp character tension from start to finish."
            )
        else:
            title = f"{rng.choice(title_adj)} {rng.choice(title_noun)} {idx}"
            genre = rng.choice(genres)
            dur = rng.randint(88, 165)
            is_low_rated = idx > 265
            rating = round(rng.uniform(1.8, 2.7), 2) if is_low_rated else round(rng.uniform(3.0, 4.4), 2)
            views = rng.randint(400, 3500) if is_low_rated else rng.randint(2800, 18500)
            watch_mins = views * rng.randint(25, 78)
            synopsis = (
                f"Set against a shifting backdrop of modern ambition, {title} unpacks a gripping {genre.lower()} conflict with unexpected loyalties. "
                f"As hidden motives surface across three interconnected acts, every decision reshapes the fate of the protagonists. "
                f"Featuring layered sound design and tight editing, the film explores resilience under intense pressure."
            )

        movies.append({
            "_id": ObjectId(),
            "movie_id": f"MOV-{idx:04d}",
            "title": title,
            "genre": genre,
            "release_year": rng.randint(2018, 2026),
            "duration_mins": dur,
            "total_views": views,
            "total_watch_minutes": watch_mins,
            "avg_rating": rating,
            "synopsis": synopsis,
        })

    devices = ["Smart TV", "Mobile", "Web", "Tablet"]
    top_movies = movies[:15]
    low_movies = movies[265:]
    watch_history: List[Dict[str, Any]] = []

    for idx in range(1, 2501):
        user = rng.choice(users)
        roll = rng.random()
        if roll < 0.45:
            movie = rng.choice(top_movies)
            comp = round(rng.uniform(0.75, 1.0), 2)
        elif roll < 0.62:
            movie = rng.choice(low_movies)
            comp = round(rng.uniform(0.10, 0.24), 2)
        else:
            movie = rng.choice(movies)
            comp = round(rng.uniform(0.35, 0.96), 2)

        w_mins = max(8, int(movie["duration_mins"] * comp))
        watch_history.append({
            "_id": ObjectId(),
            "watch_id": f"WTH-{idx:05d}",
            "user_id": user["user_id"],
            "movie_id": movie["movie_id"],
            "movie_title": movie["title"],
            "genre": movie["genre"],
            "watch_minutes": w_mins,
            "completion_rate": comp,
            "device": rng.choices(devices, weights=[0.42, 0.31, 0.17, 0.10], k=1)[0],
            "watched_at": _rand_dt(rng, days_back=90),
        })

    pos_texts = [
        "Best sci-fi cinematography on the platform this year with an unforgettable orchestral score. The mind-bending time loop in the third act kept our entire family hooked.",
        "Crisp 4K HDR transfer, effortless pacing, and brilliant character arcs from episode one. Zero buffering issues on Smart TV and clear dialogue mix.",
        "Tightly written thriller with stellar performances and clever foreshadowing throughout. Easily worth rewatching to catch every subtle clue.",
    ]
    neu_texts = [
        "Solid premise and strong lead acting, though the middle act pacing drags slightly. Subtitles were accurate and audio levels remained balanced.",
        "Decent weekend watch with engaging visuals, even if the ending felt somewhat predictable. Stream quality stayed stable over mobile data.",
    ]
    neg_texts = [
        "Experienced frequent buffering and audio sync lag during peak evening hours on the mobile app. The plot lost momentum halfway through.",
        "Subtitles fell behind the dialogue after twenty minutes and the audio mix drowned out voices. Poor pacing made it hard to finish.",
        "Disappointing payoff after a promising opening sequence, paired with sluggish stream startup and repeated quality drops.",
    ]

    reviews: List[Dict[str, Any]] = []
    for idx in range(1, 1301):
        user = rng.choice(users)
        movie = rng.choice(movies)
        if movie["avg_rating"] >= 4.4 and rng.random() < 0.8:
            rating = rng.choice([4, 5, 5])
        elif movie["avg_rating"] < 2.8 and rng.random() < 0.75:
            rating = rng.choice([1, 2])
        else:
            rating = rng.choices([1, 2, 3, 4, 5], weights=[0.12, 0.14, 0.22, 0.28, 0.24], k=1)[0]

        if rating >= 4:
            sentiment = "positive"
            text = rng.choice(pos_texts)
        elif rating == 3:
            sentiment = "neutral"
            text = rng.choice(neu_texts)
        else:
            sentiment = "negative"
            text = rng.choice(neg_texts)

        reviews.append({
            "_id": ObjectId(),
            "review_id": f"REV-{idx:05d}",
            "user_id": user["user_id"],
            "movie_id": movie["movie_id"],
            "movie_title": movie["title"],
            "rating": rating,
            "sentiment": sentiment,
            "review_text": f"[{movie['title']}] {text}",
            "created_at": _rand_dt(rng, days_back=90),
        })

    return {
        "users": users,
        "movies": movies,
        "watch_history": watch_history,
        "reviews": reviews,
    }


# ---------------------------------------------------------------------------
# 2. E-COMMERCE (atlasmind_ecommerce: 5,200 docs)
# ---------------------------------------------------------------------------
def build_ecommerce_dataset(rng: random.Random) -> Dict[str, List[Dict[str, Any]]]:
    customers: List[Dict[str, Any]] = []
    for idx in range(1, 1201):
        name, _ = _rand_person(rng)
        roll = rng.random()
        if roll < 0.16:
            seg = "VIP"
            orders_cnt = rng.randint(9, 24)
            spend = round(rng.uniform(1800.0, 6200.0), 2)
            last_order = rng.randint(1, 18)
        elif roll < 0.48:
            seg = "Repeat"
            orders_cnt = rng.randint(3, 8)
            spend = round(rng.uniform(350.0, 1450.0), 2)
            last_order = rng.randint(4, 35)
        elif roll < 0.72:
            seg = "At-Risk"
            orders_cnt = rng.randint(2, 6)
            spend = round(rng.uniform(450.0, 1900.0), 2)
            last_order = rng.randint(61, 140)
        else:
            seg = "One-Time"
            orders_cnt = 1
            spend = round(rng.uniform(25.0, 240.0), 2)
            last_order = rng.randint(10, 88)

        customers.append({
            "_id": ObjectId(),
            "customer_id": f"CUST-{idx:04d}",
            "name": name,
            "city": rng.choice(INDIAN_AND_GLOBAL_CITIES),
            "segment": seg,
            "total_orders": orders_cnt,
            "lifetime_spend": spend,
            "days_since_last_order": last_order,
            "registered_at": _rand_dt(rng, days_back=365),
        })

    categories = ["Electronics", "Fashion", "Home & Kitchen", "Fitness", "Books"]
    cat_prefixes = {
        "Electronics": ["ProSound ANC Headphones", "4K Smart Monitor", "UltraBook Dock", "MagCharge PowerBank", "Mechanical Keyboard"],
        "Fashion": ["Merino Wool Blazer", "Linen Summer Kurta", "AeroRun Sneakers", "Heritage Leather Tote", "Denim Utility Jacket"],
        "Home & Kitchen": ["Ceramic Espresso Maker", "HEPA Air Purifier", "Cast Iron Dutch Oven", "Precision Chef Knife", "Smart LED Desk Lamp"],
        "Fitness": ["Adjustable Dumbbell Set", "Carbon Yoga Mat", "Smart Recovery Gun", "Hydration Tracker Bottle", "Resistance Band Pro Kit"],
        "Books": ["Distributed Systems Handbook", "Applied Machine Learning", "Modern Data Architecture", "Clean Engineering Patterns", "Product Strategy Fieldbook"],
    }

    products: List[Dict[str, Any]] = []
    high_return_skus = set(range(81, 96))  # 15 specific SKUs with high return_rate (0.28 - 0.45)

    for idx in range(1, 401):
        cat = categories[(idx - 1) % len(categories)]
        base_name = rng.choice(cat_prefixes[cat])
        name = f"{base_name} #{idx:03d}"
        is_pareto_winner = idx <= 80  # Top 20% SKUs generate ~80% of revenue
        is_high_return = idx in high_return_skus

        if cat == "Electronics":
            price = round(rng.uniform(120.0, 750.0), 2)
        elif cat == "Books":
            price = round(rng.uniform(18.0, 65.0), 2)
        else:
            price = round(rng.uniform(35.0, 290.0), 2)

        cost = round(price * rng.uniform(0.48, 0.72), 2)
        units_sold = rng.randint(280, 950) if is_pareto_winner else rng.randint(8, 65)
        revenue = round(price * units_sold, 2)
        return_rate = round(rng.uniform(0.28, 0.45), 3) if is_high_return else round(rng.uniform(0.01, 0.09), 3)

        products.append({
            "_id": ObjectId(),
            "sku": f"SKU-{idx:04d}",
            "name": name,
            "category": cat,
            "price": price,
            "cost": cost,
            "units_sold": units_sold,
            "revenue": revenue,
            "return_rate": return_rate,
            "description": (
                f"{name} in {cat} features reinforced materials, factory-tested durability, and a 12-month standard replacement warranty. "
                f"Engineered for everyday reliability with clear setup instructions and eco-certified packaging."
            ),
        })

    pareto_pool = products[:80]
    risk_pool = [p for p in products if 81 <= int(p["sku"].split("-")[1]) <= 95]
    payment_modes = ["UPI", "Card", "COD", "Wallet"]
    orders: List[Dict[str, Any]] = []

    for idx in range(1, 2401):
        cust = rng.choice(customers)
        roll = rng.random()
        if roll < 0.62:
            prod = rng.choice(pareto_pool)
        elif roll < 0.78:
            prod = rng.choice(risk_pool)
        else:
            prod = rng.choice(products)

        qty = rng.choices([1, 2, 3, 4], weights=[0.55, 0.25, 0.13, 0.07], k=1)[0]
        total_amount = round(qty * prod["price"], 2)

        if prod in risk_pool:
            status = rng.choices(["delivered", "shipped", "returned", "cancelled"], weights=[0.36, 0.10, 0.36, 0.18], k=1)[0]
        else:
            status = rng.choices(["delivered", "shipped", "returned", "cancelled"], weights=[0.74, 0.16, 0.05, 0.05], k=1)[0]

        orders.append({
            "_id": ObjectId(),
            "order_id": f"ORD-{idx:05d}",
            "customer_id": cust["customer_id"],
            "sku": prod["sku"],
            "product_name": prod["name"],
            "category": prod["category"],
            "quantity": qty,
            "total_amount": total_amount,
            "status": status,
            "payment_mode": rng.choices(payment_modes, weights=[0.44, 0.32, 0.14, 0.10], k=1)[0],
            "ordered_at": _rand_dt(rng, days_back=90),
        })

    problem_orders = [o for o in orders if o["status"] in ("returned", "cancelled")]
    issue_map = {
        "Delivery Delay": "Courier partner missed the promised 48-hour delivery SLA in metro transit hub, leaving the shipment stalled for five days.",
        "Damaged Item": "Outer packaging arrived crushed and the internal battery unit showed visible dents with intermittent power failure.",
        "Refund Pending": "Return pickup was completed ten days ago, yet the refund credit back to the original UPI/card account remains pending.",
        "Wrong Size": "Item shipped did not match the size chart listed on the product page, causing an immediate exchange and return request.",
        "Warranty": "Device stopped charging after three weeks of light use; customer is requesting immediate warranty replacement.",
    }
    issue_types = list(issue_map.keys())
    support_tickets: List[Dict[str, Any]] = []

    for idx in range(1, 1201):
        ord_rec = rng.choice(problem_orders) if (problem_orders and rng.random() < 0.65) else rng.choice(orders)
        issue = rng.choice(issue_types)
        priority = rng.choices(["Low", "Medium", "High", "Critical"], weights=[0.18, 0.34, 0.31, 0.17], k=1)[0]
        status = rng.choices(["open", "resolved", "escalated"], weights=[0.28, 0.54, 0.18], k=1)[0]

        support_tickets.append({
            "_id": ObjectId(),
            "ticket_id": f"TKT-{idx:05d}",
            "order_id": ord_rec["order_id"],
            "customer_id": ord_rec["customer_id"],
            "product_name": ord_rec["product_name"],
            "issue_type": issue,
            "priority": priority,
            "status": status,
            "description": f"Order {ord_rec['order_id']} ({ord_rec['product_name']}): {issue_map[issue]}",
            "created_at": _rand_dt(rng, days_back=90),
        })

    return {
        "customers": customers,
        "products": products,
        "orders": orders,
        "support_tickets": support_tickets,
    }


# ---------------------------------------------------------------------------
# 3. FINTECH & BANKING (atlasmind_fintech: 5,300 docs)
# ---------------------------------------------------------------------------
def build_fintech_dataset(rng: random.Random) -> Dict[str, List[Dict[str, Any]]]:
    acct_types = ["Savings", "Current", "Merchant", "Wallet"]
    accounts: List[Dict[str, Any]] = []

    for idx in range(1, 1001):
        name, _ = _rand_person(rng)
        a_type = rng.choices(acct_types, weights=[0.46, 0.24, 0.18, 0.12], k=1)[0]
        avg_tx = round(rng.uniform(180.0, 950.0), 2) if a_type == "Merchant" else round(rng.uniform(25.0, 220.0), 2)
        balance = round(rng.uniform(500.0, 45000.0), 2)
        accounts.append({
            "_id": ObjectId(),
            "account_id": f"ACC-{idx:04d}",
            "holder_name": name,
            "account_type": a_type,
            "kyc_tier": rng.choices(["Full", "Basic"], weights=[0.82, 0.18], k=1)[0],
            "balance": balance,
            "avg_monthly_tx_amount": avg_tx,
            "risk_score": round(rng.uniform(4.0, 42.0), 1),
            "created_at": _rand_dt(rng, days_back=500),
        })

    merchants = [
        ("SwiggyPay", "Retail"), ("AmazonPay-IN", "Retail"), ("MakeMyTrip", "Travel"),
        ("IndiGo Air", "Travel"), ("BESCOM Power", "Utilities"), ("JioFiber", "Utilities"),
        ("QuickP2P", "P2P Transfer"), ("CloudHost SaaS", "SaaS"), ("Zomato Direct", "Retail"),
    ]
    methods = ["UPI", "Credit Card", "Debit Card", "NetBanking", "IMPS"]
    method_weights = [0.55, 0.17, 0.12, 0.10, 0.06]
    outlier_indices = set(rng.sample(range(2500), 45))  # 45 extreme Z > 3.0 high-value outliers

    transactions: List[Dict[str, Any]] = []
    outlier_txs: List[Dict[str, Any]] = []

    for idx in range(1, 2501):
        acct = rng.choice(accounts)
        merch_name, merch_cat = rng.choice(merchants)
        method = rng.choices(methods, weights=method_weights, k=1)[0]
        is_outlier = (idx - 1) in outlier_indices

        if is_outlier:
            amount = round(acct["avg_monthly_tx_amount"] * rng.uniform(14.5, 22.0), 2)
            amount = max(amount, 4800.0)
            status = rng.choices(["failed", "pending", "success"], weights=[0.50, 0.25, 0.25], k=1)[0]
            err_code = rng.choice(["3DS_FAILED", "ERR_TIMEOUT", "INSUFFICIENT_FUNDS"]) if status == "failed" else None
            is_anom = True
        else:
            amount = round(max(5.0, rng.gauss(acct["avg_monthly_tx_amount"], acct["avg_monthly_tx_amount"] * 0.28)), 2)
            if method == "UPI":
                status = rng.choices(["success", "failed", "pending"], weights=[0.96, 0.03, 0.01], k=1)[0]
                err_code = rng.choice(["ERR_TIMEOUT", "BANK_DOWN"]) if status == "failed" else None
            elif method == "NetBanking":
                status = rng.choices(["success", "failed", "pending"], weights=[0.74, 0.22, 0.04], k=1)[0]
                err_code = rng.choices(["ERR_TIMEOUT", "BANK_DOWN", "3DS_FAILED"], weights=[0.62, 0.25, 0.13], k=1)[0] if status == "failed" else None
            else:
                status = rng.choices(["success", "failed", "pending"], weights=[0.90, 0.08, 0.02], k=1)[0]
                err_code = rng.choice(["3DS_FAILED", "INSUFFICIENT_FUNDS", "ERR_TIMEOUT"]) if status == "failed" else None
            is_anom = False

        tx = {
            "_id": ObjectId(),
            "tx_id": f"TXN-{idx:05d}",
            "account_id": acct["account_id"],
            "merchant_name": merch_name,
            "merchant_category": merch_cat,
            "payment_method": method,
            "amount": amount,
            "status": status,
            "error_code": err_code,
            "is_anomaly": is_anom,
            "timestamp": _rand_dt(rng, days_back=90),
        }
        transactions.append(tx)
        if is_outlier:
            outlier_txs.append(tx)

    gateways = ["RazorPay-Node", "Stripe-IN", "PayU-Core", "Cashfree-UPI"]
    incident_templates = {
        "NetBanking": "Observed elevated ERR_TIMEOUT spikes (avg 1,450ms) during scheduled core-banking maintenance windows; automatic webhook retries stabilized settlement.",
        "UPI": "High throughput UPI rail maintained 99.6% uptime with sub-180ms p95 latency; minor NPCI switch throttling mitigated via secondary route.",
        "Credit Card": "Intermittent 3DS_FAILED challenge timeouts detected on international BIN ranges; ACS fallback routing reduced drop-offs.",
        "Debit Card": "Stable card network authorization with brief issuer bank maintenance window between 02:00 and 02:30 UTC.",
        "IMPS": "Normal inter-bank settlement velocity with isolated BANK_DOWN responses from regional cooperative endpoints.",
    }
    payment_gateways: List[Dict[str, Any]] = []
    for idx in range(1, 301):
        gw = rng.choice(gateways)
        method = rng.choice(methods)
        latency = rng.randint(420, 1650) if method == "NetBanking" else rng.randint(110, 480)
        uptime = round(rng.uniform(96.4, 98.8), 2) if method == "NetBanking" else round(rng.uniform(99.1, 99.98), 2)
        fails = rng.randint(18, 95) if method == "NetBanking" else rng.randint(1, 14)

        payment_gateways.append({
            "_id": ObjectId(),
            "log_id": f"GWL-{idx:04d}",
            "gateway_name": gw,
            "payment_method": method,
            "avg_latency_ms": latency,
            "uptime_pct": uptime,
            "failure_count": fails,
            "incident_note": f"[{gw} / {method}] {incident_templates[method]}",
            "recorded_at": _rand_dt(rng, days_back=90),
        })

    rules = ["High Value Z-Score", "Velocity Burst", "Unusual Geo-IP", "Nighttime Merchant Spike"]
    failed_or_high = [t for t in transactions if t["is_anomaly"] or t["status"] == "failed"]
    fraud_alerts: List[Dict[str, Any]] = []

    for idx in range(1, 1501):
        if idx <= len(outlier_txs):
            tx = outlier_txs[idx - 1]
            rule = "High Value Z-Score"
            severity = "Critical"
            z_score = round(rng.uniform(3.1, 6.8), 2)
            status = "confirmed_fraud" if rng.random() < 0.7 else "open"
            note = f"Transaction {tx['tx_id']} (${tx['amount']:,.2f} via {tx['payment_method']}) deviated >3 SD above account baseline; triggered immediate step-up hold."
        else:
            tx = rng.choice(failed_or_high) if (failed_or_high and rng.random() < 0.5) else rng.choice(transactions)
            rule = rng.choice(rules)
            severity = rng.choices(["Low", "Medium", "High", "Critical"], weights=[0.28, 0.36, 0.24, 0.12], k=1)[0]
            z_score = round(rng.uniform(2.6, 3.8), 2) if severity in ("High", "Critical") else round(rng.uniform(1.1, 2.4), 2)
            status = rng.choices(["open", "confirmed_fraud", "false_positive"], weights=[0.42, 0.24, 0.34], k=1)[0]
            note = f"Automated {rule} monitor flagged {tx['tx_id']} on account {tx['account_id']} ({tx['merchant_name']}); analyst verified device fingerprint and velocity trace."

        fraud_alerts.append({
            "_id": ObjectId(),
            "alert_id": f"ALT-{idx:05d}",
            "tx_id": tx["tx_id"],
            "account_id": tx["account_id"],
            "rule_triggered": rule,
            "severity": severity,
            "z_score": z_score,
            "analyst_notes": note,
            "status": status,
            "flagged_at": _rand_dt(rng, days_back=90),
        })

    return {
        "accounts": accounts,
        "transactions": transactions,
        "payment_gateways": payment_gateways,
        "fraud_alerts": fraud_alerts,
    }


# ---------------------------------------------------------------------------
# 4. SAAS & PRODUCT ANALYTICS (atlasmind_saas: 5,200 docs)
# ---------------------------------------------------------------------------
def build_saas_dataset(rng: random.Random) -> Dict[str, List[Dict[str, Any]]]:
    industries = ["FinTech", "EdTech", "HealthTech", "Logistics", "Media"]
    plans = ["Free", "Starter", "Growth", "Enterprise"]
    plan_weights = [0.24, 0.28, 0.30, 0.18]
    company_prefixes = ["Apex", "Nova", "Vertex", "Lumen", "Pulse", "Strata", "Vanguard", "Kinetix", "Nimbus", "Cobalt", "Meridian", "Orbit"]
    company_suffixes = ["Systems", "Labs", "Cloud", "Technologies", "Analytics", "Digital", "Works", "Dynamics"]

    low_util_indices = set(rng.sample(range(900), 140))  # ~140 churn-risk workspaces
    workspaces: List[Dict[str, Any]] = []

    for idx in range(1, 901):
        comp = f"{rng.choice(company_prefixes)} {rng.choice(company_suffixes)} {idx}"
        is_risk = (idx - 1) in low_util_indices
        if is_risk:
            plan = rng.choice(["Starter", "Growth"])
            seats_p = rng.randint(15, 60)
            seats_a = max(1, int(seats_p * rng.uniform(0.08, 0.27)))
            days_inact = rng.randint(32, 85)
        else:
            plan = rng.choices(plans, weights=plan_weights, k=1)[0]
            if plan == "Enterprise":
                seats_p = rng.randint(40, 220)
                seats_a = int(seats_p * rng.uniform(0.65, 0.96))
            elif plan == "Growth":
                seats_p = rng.randint(12, 45)
                seats_a = int(seats_p * rng.uniform(0.60, 0.95))
            elif plan == "Starter":
                seats_p = rng.randint(4, 15)
                seats_a = int(seats_p * rng.uniform(0.55, 0.95))
            else:
                seats_p = rng.randint(1, 5)
                seats_a = seats_p
            days_inact = rng.randint(0, 14)

        if plan == "Enterprise":
            mrr = round(seats_p * rng.uniform(28.0, 38.0), 2)
        elif plan == "Growth":
            mrr = round(seats_p * rng.uniform(18.0, 24.0), 2)
        elif plan == "Starter":
            mrr = round(seats_p * rng.uniform(9.0, 14.0), 2)
        else:
            mrr = 0.0

        workspaces.append({
            "_id": ObjectId(),
            "workspace_id": f"WSP-{idx:04d}",
            "company_name": comp,
            "industry": rng.choice(industries),
            "plan_tier": plan,
            "seats_purchased": seats_p,
            "seats_active": seats_a,
            "mrr": mrr,
            "days_inactive": days_inact,
            "created_at": _rand_dt(rng, days_back=420),
        })

    roles = ["Admin", "Analyst", "Developer", "Viewer"]
    users: List[Dict[str, Any]] = []
    for idx in range(1, 1401):
        ws = rng.choice(workspaces)
        name, _ = _rand_person(rng)
        is_power = ws["plan_tier"] in ("Growth", "Enterprise") and ws["days_inactive"] <= 14
        sessions = rng.randint(18, 85) if is_power else rng.randint(1, 12)
        users.append({
            "_id": ObjectId(),
            "user_id": f"SU-{idx:05d}",
            "workspace_id": ws["workspace_id"],
            "name": name,
            "role": rng.choices(roles, weights=[0.18, 0.34, 0.28, 0.20], k=1)[0],
            "sessions_last_30d": sessions,
            "last_login": _rand_dt(rng, days_back=max(1, ws["days_inactive"] or 7)),
        })

    ws_user_map: Dict[str, List[Dict[str, Any]]] = {}
    for u in users:
        ws_user_map.setdefault(u["workspace_id"], []).append(u)

    features = [
        "AI Query Builder",
        "Custom Dashboards",
        "Scheduled Exports",
        "API Webhooks",
        "Team Collaboration",
        "Audit Logs",
    ]
    feature_weights = [0.30, 0.26, 0.16, 0.13, 0.10, 0.05]
    feature_events: List[Dict[str, Any]] = []

    for idx in range(1, 2001):
        ws = rng.choice(workspaces)
        ws_users = ws_user_map.get(ws["workspace_id"])
        usr = rng.choice(ws_users) if ws_users else rng.choice(users)
        feat = rng.choices(features, weights=feature_weights, k=1)[0]
        evt_cnt = rng.randint(12, 90) if feat in ("AI Query Builder", "Custom Dashboards") else rng.randint(2, 35)
        feature_events.append({
            "_id": ObjectId(),
            "event_id": f"EVT-{idx:05d}",
            "workspace_id": ws["workspace_id"],
            "user_id": usr["user_id"],
            "plan_tier": ws["plan_tier"],
            "feature_name": feat,
            "duration_sec": rng.randint(25, 900),
            "event_count": evt_cnt,
            "timestamp": _rand_dt(rng, days_back=90),
        })

    feedback_templates = {
        "Feature Request": "Team loves the AI Query Builder, and requests dark/light PDF export templates plus role-based dashboard sharing links.",
        "Performance": "Scheduled CSV exports over 50k rows take longer than expected during morning peak load; query caching improvements would help.",
        "Billing": "Need consolidated annual invoicing and clearer mid-cycle seat proration breakdowns on the workspace billing portal.",
        "Onboarding": "Initial SSO setup was smooth, though new analysts asked for interactive walkthrough templates inside Custom Dashboards.",
        "Integration": "Requesting native Slack digest alerts and bi-directional Snowflake/MongoDB webhook triggers for automated alerting.",
    }
    fb_cats = list(feedback_templates.keys())
    feedback_tickets: List[Dict[str, Any]] = []

    for idx in range(1, 901):
        ws = rng.choice(workspaces)
        cat = rng.choice(fb_cats)
        nps = rng.randint(2, 5) if ws["days_inactive"] > 30 else rng.randint(6, 10)
        feedback_tickets.append({
            "_id": ObjectId(),
            "ticket_id": f"FDB-{idx:04d}",
            "workspace_id": ws["workspace_id"],
            "company_name": ws["company_name"],
            "plan_tier": ws["plan_tier"],
            "category": cat,
            "nps_score": nps,
            "feedback_text": f"[{ws['company_name']} · {ws['plan_tier']}] {feedback_templates[cat]}",
            "submitted_at": _rand_dt(rng, days_back=90),
        })

    return {
        "workspaces": workspaces,
        "users": users,
        "feature_events": feature_events,
        "feedback_tickets": feedback_tickets,
    }


DOMAIN_CONFIG = {
    "streaming": {
        "database": "atlasmind_streaming",
        "builder": build_streaming_dataset,
        "sample_questions": [
            "How many total users and titles are in this streaming database?",
            "Which movies have the highest watch time and views?",
            "Summarize common viewer complaints and praise from user reviews.",
        ],
    },
    "ecommerce": {
        "database": "atlasmind_ecommerce",
        "builder": build_ecommerce_dataset,
        "sample_questions": [
            "How many customers, products, and orders are in the database?",
            "Which products generate the highest total revenue?",
            "Summarize the top customer complaints from support tickets.",
        ],
    },
    "fintech": {
        "database": "atlasmind_fintech",
        "builder": build_fintech_dataset,
        "sample_questions": [
            "How many accounts and transactions are recorded in the database?",
            "Which payment method has the highest transaction volume and success rate?",
            "Summarize the critical fraud alerts and gateway latency issues.",
        ],
    },
    "saas": {
        "database": "atlasmind_saas",
        "builder": build_saas_dataset,
        "sample_questions": [
            "How many workspaces and active users are in this SaaS database?",
            "Which product features have the highest user adoption and usage?",
            "Summarize the top feature requests and performance feedback from tickets.",
        ],
    },
}


def insert_in_batches(collection, docs: List[Dict[str, Any]], batch_size: int = BATCH_SIZE) -> int:
    inserted = 0
    for start in range(0, len(docs), batch_size):
        batch = docs[start : start + batch_size]
        res = collection.insert_many(batch, ordered=False)
        inserted += len(res.inserted_ids)
    return inserted


def seed_cluster(domain: str, uri: str, dry_run: bool = False) -> Dict[str, int]:
    cfg = DOMAIN_CONFIG[domain]
    db_name = cfg["database"]
    rng = random.Random(f"atlasmind-seed-{domain}-2026")
    collections_data = cfg["builder"](rng)

    counts: Dict[str, int] = {}
    if dry_run:
        print(f"\n[DRY RUN] Domain '{domain}' -> Database '{db_name}':")
        for col_name, docs in collections_data.items():
            counts[col_name] = len(docs)
            print(f"  - {col_name}: {len(docs):,} generated docs (sample keys: {list(docs[0].keys())[:8]})")
        return counts

    print(f"\n[CONNECT] Seeding '{domain}' -> database '{db_name}'...")
    client = MongoClient(uri, serverSelectionTimeoutMS=15000, connectTimeoutMS=15000)
    try:
        client.admin.command("ping")
        db = client[db_name]
        for col_name, docs in collections_data.items():
            db[col_name].drop()
            inserted = insert_in_batches(db[col_name], docs, BATCH_SIZE)
            exact_count = db[col_name].count_documents({})
            counts[col_name] = exact_count
            print(f"  [OK] {db_name}.{col_name}: dropped & inserted {inserted:,} docs (verified count={exact_count:,})")
    finally:
        client.close()

    return counts


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Seed 4 MongoDB Atlas clusters for AtlasMind.")
    parser.add_argument("--streaming", type=str, default=None, help="MongoDB Atlas URI for Streaming cluster")
    parser.add_argument("--ecommerce", type=str, default=None, help="MongoDB Atlas URI for E-Commerce cluster")
    parser.add_argument("--fintech", type=str, default=None, help="MongoDB Atlas URI for FinTech cluster")
    parser.add_argument("--saas", type=str, default=None, help="MongoDB Atlas URI for SaaS cluster")
    parser.add_argument(
        "--only",
        nargs="+",
        choices=list(DOMAIN_CONFIG.keys()),
        default=None,
        help="Seed only specific domain(s), e.g. --only saas",
    )
    parser.add_argument("--dry-run", action="store_true", help="Generate and verify datasets locally without writing to Atlas")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    uris = {
        "streaming": args.streaming or CLUSTER_URIS.get("streaming", ""),
        "ecommerce": args.ecommerce or CLUSTER_URIS.get("ecommerce", ""),
        "fintech": args.fintech or CLUSTER_URIS.get("fintech", ""),
        "saas": args.saas or CLUSTER_URIS.get("saas", ""),
    }

    target_domains = args.only if args.only else list(uris.keys())
    t_start = time.perf_counter()
    summary: Dict[str, Dict[str, int]] = {}

    for domain in target_domains:
        uri = uris[domain]
        if not args.dry_run and (not uri or uri.strip().startswith("PASTE_")):
            print(f"[SKIP] '{domain}': placeholder URI detected.")
            continue
        summary[domain] = seed_cluster(domain, uri.strip(), dry_run=args.dry_run)

    elapsed = time.perf_counter() - t_start

    print("\n" + "=" * 72)
    print(f"ATLASMIND SEEDING VERIFICATION SUMMARY ({elapsed:.2f}s)")
    print("=" * 72)
    for domain, cols in summary.items():
        db_name = DOMAIN_CONFIG[domain]["database"]
        total_docs = sum(cols.values())
        print(f"\n[{domain.upper()}] Database: {db_name} | Total Documents: {total_docs:,}")
        for col_name, cnt in cols.items():
            print(f"  - {col_name:<18} {cnt:,} rows")
        print("  Sample questions to test in AtlasMind Page 4:")
        for idx, q in enumerate(DOMAIN_CONFIG[domain]["sample_questions"], start=1):
            print(f"    {idx}. {q}")
    print("\n" + "=" * 72)


if __name__ == "__main__":
    main()
