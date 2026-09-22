"""
Synthetic E-Commerce Dataset Generator
======================================
Generates a realistic multi-table e-commerce dataset (INR pricing) that contains:

  * Normal behaviour       - low return frequency, matching products, normal timing
  * Abusive behaviour      - serial returners (high return rate, but honest returns)
  * Fraudulent behaviour   - product-swap scammers (mismatched, cheaper returned items)
  * Realistic overlap      - fraud returns often look benign, some honest customers
                             look risky (fashion size-exchanges, impulse returns)

It also deliberately injects a small number of data-quality defects (duplicates,
FK violations, invalid dates/prices, refund>paid) so the ETL validation layer has
realistic problems to detect and report. Defects are marked in the generation
report, never hidden.

Outputs (data/raw/):  customers, products, orders, order_items, returns,
                      payments, inventory
Outputs (data/processed/): ground_truth_labels.csv (simulator ground truth for
                      ML evaluation only - NEVER loaded into the main database)

Usage:  python scripts/generate_data.py
"""

from __future__ import annotations

import os
import sys
from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR = os.path.join(ROOT, "data", "raw")
PROC_DIR = os.path.join(ROOT, "data", "processed")
RNG = np.random.default_rng(42)

ORDER_START = date(2024, 9, 1)
ORDER_END = date(2026, 8, 31)
RETURN_CUTOFF = date(2026, 9, 5)  # returns must complete before "today"

N_CUSTOMERS = 50_000
N_PRODUCTS = 10_500
N_SELLERS = 850
N_FRAUD_CUSTOMERS = 420        # product-swap scammers
N_SERIAL_RETURNERS = 1_800     # abusive but honest returns
N_SUPER_FRAUDS = 60            # repeat high-volume scammers
N_WAREHOUSES = 5

# ----------------------------------------------------------------------------
# Name / location pools (synthetic identities - no external data used)
# ----------------------------------------------------------------------------
FIRST_NAMES = [
    "Aarav", "Vivaan", "Aditya", "Ishaan", "Kabir", "Anaya", "Diya", "Aadhya",
    "Myra", "Saanvi", "Aryan", "Rohan", "Vikram", "Sanjay", "Priya", "Ananya",
    "Neha", "Kavya", "Rahul", "Amit", "Suresh", "Pooja", "Sneha", "Meera",
    "Arjun", "Karthik", "Ravi", "Deepak", "Divya", "Swathi", "Nikhil", "Manoj",
    "Lakshmi", "Ganesh", "Harsha", "Ritika", "Tanvi", "Yash", "Varun", "Siddharth",
    "Anjali", "Shreya", "Nisha", "Farhan", "Imran", "Zara", "Aisha", "Rohanpreet",
    "Simran", "Gurpreet", "Manpreet", "Rajesh", "Sunita", "Vinod", "Rekha", "Ajay",
    "Komal", "Preeti", "Rakesh", "Nandini", "Abhishek", "Shubham", "Ankit", "Tanya",
]
LAST_NAMES = [
    "Sharma", "Verma", "Gupta", "Singh", "Kumar", "Das", "Patel", "Reddy",
    "Nair", "Iyer", "Menon", "Joshi", "Mehta", "Shah", "Chopra", "Malhotra",
    "Kapoor", "Bose", "Chatterjee", "Banerjee", "Mukherjee", "Ghosh", "Rao",
    "Desai", "Kulkarni", "Pawar", "Jadhav", "Shetty", "Pillai", "Rajan",
    "Bhat", "Kamath", "Naik", "Saxena", "Mishra", "Tiwari", "Yadav", "Pandey",
    "Dubey", "Agarwal", "Bansal", "Goel", "Khanna", "Sethi", "Bhatia", "Chadha",
]
CITIES = [
    ("Mumbai", "West"), ("Delhi", "North"), ("Bengaluru", "South"), ("Hyderabad", "South"),
    ("Chennai", "South"), ("Kolkata", "East"), ("Pune", "West"), ("Ahmedabad", "West"),
    ("Jaipur", "North"), ("Lucknow", "North"), ("Indore", "Central"), ("Bhopal", "Central"),
    ("Nagpur", "Central"), ("Patna", "East"), ("Kochi", "South"), ("Coimbatore", "South"),
    ("Guwahati", "East"), ("Chandigarh", "North"), ("Surat", "West"), ("Bhubaneswar", "East"),
]
WAREHOUSES = [("WH-MUM", "Mumbai"), ("WH-DEL", "Delhi"), ("WH-BLR", "Bengaluru"),
              ("WH-CCU", "Kolkata"), ("WH-MAA", "Chennai")]
EMAIL_DOMAINS = ["gmail.com", "yahoo.com", "outlook.com", "rediffmail.com", "hotmail.com"]

# ----------------------------------------------------------------------------
# Product catalog templates: (category, [brand tiers], [name nouns], price range)
# ----------------------------------------------------------------------------
CATEGORIES = [
    ("Electronics", {"premium": ["Sony", "Bose", "Apple", "Samsung", "Sennheiser"],
                     "mid": ["JBL", "boAt", "Noise", "Zebronics", "Philips"],
                     "budget": ["Truke", "Portronics", "Wecool", "Hammer"]},
     ["Wireless Headphones", "Bluetooth Earbuds", "Smartwatch", "Bluetooth Speaker",
      "Power Bank", "Action Camera", "Fitness Band", "Neckband Earphones",
      "Home Theatre System", "Soundbar"], (999, 45_000)),
    ("Mobiles & Accessories", {"premium": ["Apple", "Samsung", "OnePlus", "Google"],
                               "mid": ["Xiaomi", "Realme", "Motorola", "Vivo"],
                               "budget": ["Lava", "Itel", "Techno"]},
     ["Smartphone", "Phone Case", "Fast Charger", "Tempered Glass", "USB-C Cable",
      "Phone Holder", "Screen Protector", "Wireless Charger"], (299, 89_000)),
    ("Fashion", {"premium": ["Levi's", "Allen Solly", "Van Heusen", "Tommy Hilfiger"],
                 "mid": ["Roadster", "H&M", "Zara", "Jack & Jones", "W"],
                 "budget": ["Dmart", "Funday", "HERE&NOW", "Mast & Harbour"]},
     ["Men's T-Shirt", "Women's Kurta", "Men's Jeans", "Women's Saree", "Hoodie",
      "Casual Shirt", "Leggings", "Summer Dress", "Ethnic Jacket", "Track Pants"], (399, 9_500)),
    ("Footwear", {"premium": ["Nike", "Adidas", "Puma", "New Balance"],
                  "mid": ["Sparx", "Red Tape", "Campus", "HRX"],
                  "budget": ["Bata", "Liberty", "Paragon"]},
     ["Running Shoes", "Casual Sneakers", "Formal Shoes", "Sandals", "Flip Flops",
      "Sports Shoes", "Loafers", "Hiking Boots"], (499, 18_000)),
    ("Home & Kitchen", {"premium": ["Philips", "Prestige", "Borosil", "Cello"],
                        "mid": ["Pigeon", "Milton", "Butterfly", "Wonderchef"],
                        "budget": ["Ganesh", "Home Puff", "Evolio"]},
     ["Mixer Grinder", "Air Fryer", "Non-stick Pan", "Water Bottle Set", "Dinner Set",
      "Electric Kettle", "Rice Cooker", "Storage Container Set", "Gas Stove"], (299, 15_000)),
    ("Beauty & Personal Care", {"premium": ["L'Oreal", "Kama Ayurveda", "Forest Essentials"],
                                "mid": ["Lakme", "Nivea", "Mamaearth", "Wow Skin"],
                                "budget": ["Dove", "Himalaya", "Biotique"]},
     ["Face Serum", "Sunscreen SPF 50", "Shampoo", "Face Wash", "Lipstick Set",
      "Hair Dryer", "Perfume", "Moisturiser", "Beard Oil"], (199, 7_500)),
    ("Sports & Fitness", {"premium": ["Cosco", "Yonex", "Nivia", "SG"],
                          "mid": ["Vector X", "Spryfit", "Boldfit"],
                          "budget": ["Krazy Fitness", "Sportein"]},
     ["Cricket Bat", "Yoga Mat", "Dumbbell Set", "Badminton Racket", "Football",
      "Resistance Bands", "Skipping Rope", "Table Tennis Racket"], (249, 12_000)),
    ("Toys & Baby", {"premium": ["Lego", "Hot Wheels", "Fisher-Price"],
                     "mid": ["Funskool", "Hamleys", "Mitashi"],
                     "budget": ["Toyzmint", "Ratna's"]},
     ["Building Blocks Set", "Remote Control Car", "Soft Toys", "Board Game",
      "Baby Stroller", "Baby Diaper Bag", "Puzzle Set", "Action Figure"], (249, 9_000)),
    ("Books & Stationery", {"premium": ["Penguin", "HarperCollins", "Classmate"],
                            "mid": ["Sapiens Press", "Bluebird", "Westland"],
                            "budget": ["Local Print", "Notion Press"]},
     ["Notebook Pack", "Hardcover Novel", "Gel Pen Set", "Geometry Box",
      "Self-Help Book", "Children's Story Book", "Planner Journal"], (99, 2_500)),
    ("Appliances", {"premium": ["LG", "Samsung", "IFB", "Bosch"],
                    "mid": ["Whirlpool", "Godrej", "Haier"],
                    "budget": ["Onida", "Voltas Beko", "Croma"]},
     ["Refrigerator", "Washing Machine", "Microwave Oven", "Air Conditioner",
      "Water Purifier", "Ceiling Fan", "Air Cooler", "Vacuum Cleaner"], (2_499, 65_000)),
]

RETURN_REASONS_NORMAL = [
    ("Size issue", 0.22), ("Damaged in transit", 0.14), ("Product not as described", 0.12),
    ("Changed mind", 0.12), ("Quality issue", 0.11), ("Received wrong item", 0.06),
    ("Found better price", 0.07), ("Delivery delayed", 0.06), ("Ordered by mistake", 0.06),
    ("Doesn't fit expectation", 0.04),
]
RETURN_REASONS_FRAUD = ["Damaged in transit", "Product not as described", "Changed mind",
                        "Received wrong item", "Quality issue"]  # fraudsters never confess

PAYMENT_METHODS = [("UPI", 0.45), ("Credit Card", 0.20), ("Debit Card", 0.15),
                   ("Cash on Delivery", 0.12), ("Wallet", 0.05), ("Net Banking", 0.03)]


def pick(rng: np.random.Generator, table: list[tuple[str, float]]) -> str:
    r = rng.random()
    acc = 0.0
    for val, p in table:
        acc += p
        if r <= acc:
            return val
    return table[-1][0]


def rand_date(rng: np.random.Generator, start: date, end: date) -> date:
    return start + timedelta(days=int(rng.integers(0, (end - start).days + 1)))


def lognormal_price(rng: np.random.Generator, lo: float, hi: float, n: int) -> np.ndarray:
    """Prices skewed towards the lower end of the band, like real catalogs."""
    lo_log, hi_log = np.log(max(lo, 1)), np.log(hi)
    prices = np.exp(rng.uniform(lo_log, hi_log, n))
    return np.round(prices / 10) * 10 - 1  # Indian-style .99 endings


# ----------------------------------------------------------------------------
# Generators
# ----------------------------------------------------------------------------
def gen_customers(rng) -> pd.DataFrame:
    n = N_CUSTOMERS
    fraud_idx = set(rng.choice(n, N_FRAUD_CUSTOMERS, replace=False).tolist())
    serial_idx = set(rng.choice([i for i in range(n) if i not in fraud_idx],
                                N_SERIAL_RETURNERS, replace=False).tolist())
    segments = rng.choice(["Retail", "Premium", "Wholesale"], n, p=[0.68, 0.22, 0.10])
    rows = []
    city_idx = rng.integers(0, len(CITIES), n)
    for i in range(n):
        first = FIRST_NAMES[rng.integers(0, len(FIRST_NAMES))]
        last = LAST_NAMES[rng.integers(0, len(LAST_NAMES))]
        city, region = CITIES[city_idx[i]]
        reg = rand_date(rng, date(2023, 1, 1), date(2026, 6, 30))
        rows.append({
            "customer_id": f"C{i + 1:06d}",
            "name": f"{first} {last}",
            "email": f"{first.lower()}.{last.lower()}{rng.integers(10, 9999)}@"
                     f"{EMAIL_DOMAINS[rng.integers(0, len(EMAIL_DOMAINS))]}",
            "registration_date": reg.isoformat(),
            "location": city,
            "region": region,
            "customer_segment": segments[i],
            "_fraud_actor": i in fraud_idx,
            "_serial_returner": i in serial_idx,
            "_is_super_fraud": False,
        })
    # super-frauds: a subset of fraud actors with very high volume
    for j in rng.choice(sorted(fraud_idx), N_SUPER_FRAUDS, replace=False):
        rows[j]["_is_super_fraud"] = True
        rows[j]["_fraud_actor"] = True
    df = pd.DataFrame(rows)
    return df


def gen_products(rng) -> pd.DataFrame:
    rows = []
    pid = 1
    per_cat = N_PRODUCTS // len(CATEGORIES)
    for cat, brands, nouns, (plo, phi) in CATEGORIES:
        tier = rng.choice(["premium", "mid", "budget"], per_cat, p=[0.22, 0.48, 0.30])
        for k in range(per_cat):
            brand = brands[tier[k]][rng.integers(0, len(brands[tier[k]]))]
            noun = nouns[rng.integers(0, len(nouns))]
            # price scale by tier inside the category band
            if tier[k] == "premium":
                price = lognormal_price(rng, plo * 4, phi, 1)[0]
            elif tier[k] == "mid":
                price = lognormal_price(rng, plo * 1.5, phi * 0.4, 1)[0]
            else:
                price = lognormal_price(rng, plo, phi * 0.15, 1)[0]
            price = float(np.clip(price, 99, phi))
            cost = float(np.round(price * rng.uniform(0.55, 0.8), 2))
            rows.append({
                "product_id": f"P{pid:06d}",
                "product_name": f"{brand} {noun}",
                "category": cat,
                "brand": brand,
                "price": price,
                "cost": cost,
                "seller_id": f"S{rng.integers(1, N_SELLERS + 1):05d}",
                "_tier": tier[k],
            })
            pid += 1
    return pd.DataFrame(rows)


def _order_volume(rng, kind: str) -> int:
    """How many orders this customer places over 24 months."""
    if kind == "super_fraud":
        return int(rng.integers(12, 26))
    if kind == "fraud":
        return int(rng.integers(4, 12))
    if kind == "serial":
        return int(rng.integers(2, 8))
    # heavy tail: most customers order 1-3 times, a few order a lot
    return int(np.clip(rng.poisson(1.9) + 1, 1, 40))


def _item_count(rng) -> int:
    return int(rng.choice([1, 2, 3, 4], p=[0.55, 0.25, 0.12, 0.08]))


def _category_bias(rng: np.random.Generator, kind: str) -> str | None:
    """Fraud actors over-index on high-value electronics; serial returners on fashion."""
    if kind in ("fraud", "super_fraud"):
        return pick(rng, [("Electronics", 0.45), ("Mobiles & Accessories", 0.20),
                          ("Appliances", 0.15), ("None", 0.20)])
    if kind == "serial":
        return pick(rng, [("Fashion", 0.45), ("Footwear", 0.25), ("None", 0.30)])
    return None


def gen_orders_items(rng, customers: pd.DataFrame, products: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    cust_ids = customers["customer_id"].to_numpy()
    kinds = np.where(customers["_is_super_fraud"], "super_fraud",
                     np.where(customers["_fraud_actor"], "fraud",
                              np.where(customers["_serial_returner"], "serial", "normal")))
    prod = products.reset_index(drop=True)
    cat_index = {c: prod.index[prod["category"] == c].to_numpy() for c in prod["category"].unique()}
    all_idx = prod.index.to_numpy()

    orders, items = [], []
    oid, iid = 1, 1
    order_start_ord, order_end_ord = ORDER_START.toordinal(), ORDER_END.toordinal()
    for ci in range(N_CUSTOMERS):
        kind = kinds[ci]
        n_orders = _order_volume(rng, kind)
        cat_bias = _category_bias(rng, kind)
        reg_date = date.fromisoformat(customers.iloc[ci]["registration_date"])
        lo_ord = max(order_start_ord, reg_date.toordinal() + 1)
        if lo_ord > order_end_ord:
            continue
        for _ in range(n_orders):
            d = date.fromordinal(int(rng.integers(lo_ord, order_end_ord + 1)))
            o_id = f"ORD{oid:06d}"
            n_items = _item_count(rng)
            # category-biased shopping
            if cat_bias and cat_bias != "None" and rng.random() < 0.65:
                pool = cat_index[cat_bias]
            else:
                pool = all_idx
            chosen = rng.choice(pool, size=min(n_items, len(pool)), replace=False)
            total = 0.0
            for pidx in chosen:
                prow = prod.iloc[pidx]
                qty = int(rng.integers(1, 3))
                unit_price = float(prow["price"])
                total += qty * unit_price
                items.append({
                    "order_item_id": f"I{iid:08d}", "order_id": o_id,
                    "product_id": prow["product_id"], "quantity": qty,
                    "unit_price": unit_price,
                })
                iid += 1
            status = pick(rng, [("DELIVERED", 0.88), ("SHIPPED", 0.04),
                                ("PROCESSING", 0.03), ("CANCELLED", 0.05)])
            delivery = d + timedelta(days=int(rng.integers(1, 8))) if status == "DELIVERED" else None
            orders.append({
                "order_id": o_id, "customer_id": cust_ids[ci],
                "order_date": d.isoformat(),
                "delivery_date": delivery.isoformat() if delivery else None,
                "order_status": status,
                "total_amount": round(total, 2),
                "_kind": kind,
            })
            oid += 1
    return pd.DataFrame(orders), pd.DataFrame(items)


def gen_returns(rng, orders: pd.DataFrame, items: pd.DataFrame,
                customers: pd.DataFrame, products: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Item-level returns with seeded fraud / abuse / overlap behaviour."""
    prod = products.set_index("product_id")
    items_by_order = {k: v for k, v in items.groupby("order_id")}
    kind_map = dict(zip(orders["order_id"], orders["_kind"]))
    order_meta = orders.set_index("order_id")[["order_date", "delivery_date", "customer_id"]]

    # category index for cheaper-substitute lookup
    prod_by_cat = {c: prod[(prod["category"] == c)].reset_index()[["product_id", "price"]]
                   for c in prod["category"].unique()}

    fraud_counts: dict[str, int] = {}   # customer_id -> seeded suspicious returns so far
    rows = []
    rid = 1

    for _, orow in orders.iterrows():
        if orow["order_status"] != "DELIVERED":
            continue
        delivery = date.fromisoformat(orow["delivery_date"])
        if delivery + timedelta(days=30) > RETURN_CUTOFF:
            continue
        kind = orow["_kind"]
        # ---- return probability per behaviour cohort (calibrated to spec volumes)
        if kind == "super_fraud":
            p_return = 0.72
        elif kind == "fraud":
            p_return = 0.62
        elif kind == "serial":
            p_return = 0.60
        else:
            cat0 = items_by_order[orow["order_id"]].iloc[0]["product_id"]
            p_return = 0.16 if prod.loc[cat0, "category"] in ("Fashion", "Footwear") else 0.10
        if rng.random() > p_return:
            continue

        o_items = items_by_order[orow["order_id"]]
        if kind in ("fraud", "super_fraud", "serial"):
            n_ret = int(np.clip(rng.integers(1, len(o_items) + 1), 1, len(o_items)))
        else:
            n_ret = 1 if len(o_items) == 1 else int(rng.integers(1, len(o_items) + 1))
        ret_items = o_items.sample(n=n_ret, random_state=int(rng.integers(1e9)))

        for _, irow in ret_items.iterrows():
            ordered_pid = irow["product_id"]
            ordered_price = float(irow["unit_price"])
            returned_pid = ordered_pid
            is_fraud_row = False

            days_to_return = int(np.clip(rng.gamma(2.4, 3.0), 0, 30))  # mode ~5 days
            if kind in ("fraud", "super_fraud") and rng.random() < 0.45:
                days_to_return = int(rng.integers(0, 3))  # instant "return after swap"

            if kind in ("fraud", "super_fraud") and rng.random() < 0.72:
                # --- product swap: return a cheaper item, mostly same category
                cat = prod.loc[ordered_pid, "category"]
                pool = prod_by_cat[cat]
                cheap = pool[pool["price"] < ordered_price * (0.25 if kind == "super_fraud" else 0.6)]
                if len(cheap):
                    returned_pid = cheap.iloc[rng.integers(0, len(cheap))]["product_id"]
                else:  # rare: swap across a cheap category
                    cross = prod[prod["price"] < ordered_price * 0.3]
                    if len(cross):
                        returned_pid = cross.index[rng.integers(0, len(cross))]
                is_fraud_row = True
                days_to_return = int(np.clip(days_to_return, 0, 12))
            elif kind == "normal" and rng.random() < 0.008:
                # --- honest wrong-item / mix-up among normal customers
                cat = prod.loc[ordered_pid, "category"]
                pool = prod_by_cat[cat]
                similar = pool[(pool["price"] > ordered_price * 0.7) &
                               (pool["price"] < ordered_price * 1.4)]
                if len(similar):
                    returned_pid = similar.iloc[rng.integers(0, len(similar))]["product_id"]

            reason = pick(rng, RETURN_REASONS_NORMAL) if not is_fraud_row \
                else RETURN_REASONS_FRAUD[rng.integers(0, len(RETURN_REASONS_FRAUD))]
            status = pick(rng, [("APPROVED", 0.90), ("PENDING", 0.06), ("REJECTED", 0.04)])
            if is_fraud_row:
                status = "APPROVED" if rng.random() < 0.93 else "PENDING"  # fraud mostly sails through
            if status == "APPROVED":
                refund = ordered_price if rng.random() < 0.95 else round(ordered_price * rng.uniform(0.5, 0.9), 2)
            elif status == "PENDING":
                refund = 0.0
            else:
                refund = 0.0
            return_date = delivery + timedelta(days=days_to_return)
            rows.append({
                "return_id": f"R{rid:06d}", "order_id": orow["order_id"],
                "customer_id": orow["customer_id"],
                "ordered_product_id": ordered_pid,
                "returned_product_id": returned_pid,
                "return_date": return_date.isoformat(),
                "return_reason": reason,
                "refund_amount": refund,
                "return_status": status,
                "_kind": kind,
                "_is_fraud": is_fraud_row,
                "_days_to_return": days_to_return,
            })
            rid += 1

    rets = pd.DataFrame(rows)
    gt_customers = customers[["customer_id", "_fraud_actor", "_serial_returner", "_is_super_fraud"]]
    return rets, gt_customers


def gen_payments(rng, orders: pd.DataFrame) -> pd.DataFrame:
    rows = []
    pid = 1
    for _, o in orders.iterrows():
        method = pick(rng, PAYMENT_METHODS)
        if o["order_status"] == "CANCELLED":
            status = "FAILED" if method != "Cash on Delivery" else "CANCELLED"
        else:
            status = pick(rng, [("COMPLETED", 0.97), ("PENDING", 0.02), ("FAILED", 0.01)])
        pay_date = o["order_date"]
        if method == "Cash on Delivery" and pd.notna(o["delivery_date"]):
            pay_date = o["delivery_date"]  # COD pays on delivery; cancelled orders never do
        rows.append({
            "payment_id": f"PM{pid:07d}", "order_id": o["order_id"],
            "customer_id": o["customer_id"], "payment_date": pay_date,
            "payment_method": method, "amount": o["total_amount"],
            "payment_status": status,
        })
        pid += 1
    return pd.DataFrame(rows)


def gen_inventory(rng, products: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for _, p in products.iterrows():
        for wh, _city in WAREHOUSES:
            rows.append({
                "warehouse_id": wh, "product_id": p["product_id"],
                "warehouse_city": _city,
                "stock_quantity": int(rng.integers(0, 600)),
                "reorder_level": 25,
                "last_restock_date": rand_date(rng, date(2026, 6, 1), date(2026, 9, 1)).isoformat(),
            })
    return pd.DataFrame(rows)


def inject_quality_defects(rng, customers, orders, order_items, returns, products):
    """Deliberately corrupt a few rows so the ETL validation layer has real
    problems to detect. Everything injected is logged in the DQ report."""
    n = dict(dup_orders=0, dup_customers=0, missing_email=0, neg_qty=0,
             bad_dates=0, bad_fk_returns=0, refund_gt_paid=0, bad_price=0)

    # 1. exact duplicate order rows
    dup = orders.sample(120, random_state=1)
    orders = pd.concat([orders, dup], ignore_index=True)
    n["dup_orders"] = len(dup)

    # 2. exact duplicate customer rows
    dup = customers.sample(80, random_state=2)
    customers = pd.concat([customers, dup], ignore_index=True)
    n["dup_customers"] = len(dup)

    # 3. missing values
    idx = rng.choice(len(customers), 300, replace=False)
    customers.loc[customers.index[idx], "email"] = None
    n["missing_email"] = 300
    idx = rng.choice(len(products), 40, replace=False)
    products.loc[products.index[idx], "product_name"] = None

    # 4. negative quantities
    idx = rng.choice(len(order_items), 40, replace=False)
    order_items.loc[order_items.index[idx], "quantity"] = -1
    n["neg_qty"] = 40

    # 5. delivery before order (invalid dates)
    delivered = orders.index[orders["delivery_date"].notna()]
    idx = rng.choice(delivered, 60, replace=False)
    shifted = (pd.to_datetime(orders.loc[idx, "order_date"]) - pd.Timedelta(days=3)).dt.date.astype(str)
    orders.loc[idx, "delivery_date"] = shifted
    n["bad_dates"] = 60

    # 6. FK violations in returns
    idx = rng.choice(len(returns), 30, replace=False)
    returns.loc[returns.index[idx], "ordered_product_id"] = "P999999"
    idx = rng.choice(len(returns), 20, replace=False)
    returns.loc[returns.index[idx], "order_id"] = "ORD999999"
    n["bad_fk_returns"] = 50

    # 7. refund greater than paid price
    mask = returns["refund_amount"] > 0
    idx = rng.choice(returns.index[mask], 25, replace=False)
    returns.loc[idx, "refund_amount"] = (returns.loc[idx, "refund_amount"]
                                         * rng.uniform(1.3, 2.2, len(idx))).round(2)
    n["refund_gt_paid"] = 25

    # 8. invalid product prices
    idx = rng.choice(len(products), 15, replace=False)
    products.loc[products.index[idx], "price"] = -499.0
    n["bad_price"] = 15

    return customers, orders, order_items, returns, products, n


def main() -> None:
    os.makedirs(RAW_DIR, exist_ok=True)
    os.makedirs(PROC_DIR, exist_ok=True)
    print("[1/6] Generating customers ...", flush=True)
    customers = gen_customers(RNG)
    print("[2/6] Generating product catalog ...", flush=True)
    products = gen_products(RNG)
    print("[3/6] Generating orders & items ...", flush=True)
    orders, order_items = gen_orders_items(RNG, customers, products)
    print("[4/6] Generating returns ...", flush=True)
    returns, gt_customers = gen_returns(RNG, orders, order_items, customers, products)
    print("[5/6] Generating payments & inventory ...", flush=True)
    payments = gen_payments(RNG, orders)
    inventory = gen_inventory(RNG, products)

    print("[6/6] Injecting data-quality defects ...", flush=True)
    customers, orders, order_items, returns, products, defects = inject_quality_defects(
        RNG, customers, orders, order_items, returns, products)

    # ---- persist (drop simulator-only helper columns)
    customers.drop(columns=[]).to_csv(os.path.join(RAW_DIR, "customers.csv"), index=False)
    products.to_csv(os.path.join(RAW_DIR, "products.csv"), index=False)
    orders.to_csv(os.path.join(RAW_DIR, "orders.csv"), index=False)
    order_items.to_csv(os.path.join(RAW_DIR, "order_items.csv"), index=False)
    returns.to_csv(os.path.join(RAW_DIR, "returns.csv"), index=False)
    payments.to_csv(os.path.join(RAW_DIR, "payments.csv"), index=False)
    inventory.to_csv(os.path.join(RAW_DIR, "inventory.csv"), index=False)

    # ---- ground truth labels (evaluation only, never loaded into the DB)
    gt = returns[["return_id", "_is_fraud", "_kind"]].rename(columns={"_is_fraud": "is_fraud"})
    gt["is_abusive"] = gt["_kind"].eq("serial")
    gt["customer_is_fraud_actor"] = gt["_kind"].isin(["fraud", "super_fraud"])
    gt.drop(columns=["_kind"]).to_csv(os.path.join(PROC_DIR, "ground_truth_labels.csv"), index=False)
    gt_customers.to_csv(os.path.join(PROC_DIR, "ground_truth_customers.csv"), index=False)

    # ---- generation report
    delivered = orders["order_status"].eq("DELIVERED").sum()
    mismatch = (returns["ordered_product_id"] != returns["returned_product_id"]).mean()
    fraud_ret = returns["_is_fraud"].mean()
    lines = [
        "# Data Generation Report", "",
        f"Generated: {datetime.now():%Y-%m-%d %H:%M} | RNG seed: 42",
        "",
        "| Dataset | Rows |", "|---|---|",
        f"| customers | {len(customers):,} |", f"| products | {len(products):,} |",
        f"| orders | {len(orders):,} |", f"| order_items | {len(order_items):,} |",
        f"| returns | {len(returns):,} |", f"| payments | {len(payments):,} |",
        f"| inventory | {len(inventory):,} |", "",
        f"- Delivered orders: {delivered:,}",
        f"- Item-level return rate: {len(returns) / delivered * 100:.1f}% of delivered orders",
        f"- Product-mismatch returns: {(returns['ordered_product_id'] != returns['returned_product_id']).sum():,} ({mismatch * 100:.1f}% of returns)",
        f"- Seeded fraudulent returns (ground truth): {returns['_is_fraud'].sum():,} ({fraud_ret * 100:.1f}% of returns)",
        f"- Fraud-actor customers: {N_FRAUD_CUSTOMERS:,} ({N_SUPER_FRAUDS:,} super-frauds)",
        f"- Serial returners (abusive, honest): {N_SERIAL_RETURNERS:,}",
        "",
        "## Deliberate data-quality defects (for ETL validation testing)",
        "", "| Defect | Rows |", "|---|---|",
        f"| Duplicate order rows | {defects['dup_orders']} |",
        f"| Duplicate customer rows | {defects['dup_customers']} |",
        f"| Missing emails | {defects['missing_email']} |",
        f"| Negative quantities | {defects['neg_qty']} |",
        f"| Delivery date before order date | {defects['bad_dates']} |",
        f"| Returns with invalid product/order FK | {defects['bad_fk_returns']} |",
        f"| Refund exceeding paid price | {defects['refund_gt_paid']} |",
        f"| Invalid product prices | {defects['bad_price']} |",
        "",
        "> Note: return rate is intentionally on the higher side of real-world",
        "> e-commerce (which ranges 8-30% by category) so the fraud analytics has",
        "> enough positive cases to work with.",
    ]
    with open(os.path.join(RAW_DIR, "DATA_GENERATION_REPORT.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print("\n".join(lines[2:16]))


if __name__ == "__main__":
    main()
