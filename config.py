"""
Configuration file for Revenue Leak Detection & Recovery System.
All paths, constants, and thresholds are defined here.
"""

import os

# ──────────────────────────────────────────────
# PATHS
# ──────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "datasets")
DB_PATH = os.path.join(BASE_DIR, "data", "olist.db")
REPORTS_DIR = os.path.join(BASE_DIR, "reports")
DASHBOARD_DIR = os.path.join(BASE_DIR, "dashboard")

# Source CSV files
CSV_FILES = {
    "orders": os.path.join(DATA_DIR, "olist_orders_dataset.csv"),
    "order_items": os.path.join(DATA_DIR, "olist_order_items_dataset.csv"),
    "payments": os.path.join(DATA_DIR, "olist_order_payments_dataset.csv"),
    "customers": os.path.join(DATA_DIR, "olist_customers_dataset.csv"),
    "products": os.path.join(DATA_DIR, "olist_products_dataset.csv"),
    "sellers": os.path.join(DATA_DIR, "olist_sellers_dataset.csv"),
    "reviews": os.path.join(DATA_DIR, "olist_order_reviews_dataset.csv"),
    "geolocation": os.path.join(DATA_DIR, "olist_geolocation_dataset.csv"),
    "category_translation": os.path.join(DATA_DIR, "product_category_name_translation.csv"),
}

# ──────────────────────────────────────────────
# BUSINESS THRESHOLDS
# ──────────────────────────────────────────────
# Payment mismatch tolerance (in BRL) — differences below this are ignored
PAYMENT_MISMATCH_TOLERANCE = 1.0

# Anomaly detection contamination factor for Isolation Forest
ANOMALY_CONTAMINATION = 0.05

# Z-score threshold for anomaly detection
ZSCORE_THRESHOLD = 3.0

# Statuses that represent "not delivered"
NON_DELIVERED_STATUSES = ["canceled", "unavailable", "created", "approved", "processing", "invoiced"]

# Statuses that represent a completed order
DELIVERED_STATUSES = ["delivered"]

# ──────────────────────────────────────────────
# CURRENCY
# ──────────────────────────────────────────────
CURRENCY_SYMBOL = "R$"  # Brazilian Real (original dataset currency)
# If you want to display in INR, set conversion rate
INR_CONVERSION_RATE = 15.0  # Approximate BRL to INR
USE_INR = False  # Set True to display all values in ₹

# ──────────────────────────────────────────────
# DASHBOARD
# ──────────────────────────────────────────────
DASHBOARD_HOST = "127.0.0.1"
DASHBOARD_PORT = 5000

# ──────────────────────────────────────────────
# AI CHATBOT (Google Gemini — Free Tier)
# ──────────────────────────────────────────────
# Get your free API key from: https://aistudio.google.com/apikey
# Then set it here or as environment variable GEMINI_API_KEY
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY") or "AIzaSyBtWrhwe5s1PIuNWtivY8uSDADRVxIqS0U"
GEMINI_MODEL = "gemini-2.5-flash"  # Free tier model

