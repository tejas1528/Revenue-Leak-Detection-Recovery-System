"""
Step 2: Data Cleaning & Validation
===================================
Cleans all tables, handles nulls, standardizes timestamps, removes duplicates.

Usage:
    python scripts/02_clean_data.py
"""

import os
import sys
import sqlite3
import pandas as pd
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import DB_PATH


def get_connection():
    if not os.path.exists(DB_PATH):
        print("[✗] Database not found. Run 01_load_data.py first!")
        sys.exit(1)
    return sqlite3.connect(DB_PATH)


def clean_orders(conn):
    """Clean orders table: parse timestamps, handle nulls."""
    print("\n[...] Cleaning 'orders' table")
    
    df = pd.read_sql("SELECT * FROM orders", conn)
    original_count = len(df)
    
    # Parse timestamp columns
    timestamp_cols = [
        "order_purchase_timestamp",
        "order_approved_at",
        "order_delivered_carrier_date",
        "order_delivered_customer_date",
        "order_estimated_delivery_date",
    ]
    for col in timestamp_cols:
        df[col] = pd.to_datetime(df[col], errors="coerce")
    
    # Remove exact duplicates
    df.drop_duplicates(subset=["order_id"], keep="first", inplace=True)
    
    # Standardize order_status to lowercase
    df["order_status"] = df["order_status"].str.lower().str.strip()
    
    # Add derived columns
    df["order_year_month"] = df["order_purchase_timestamp"].dt.to_period("M").astype(str)
    df["delivery_delay_days"] = (
        df["order_delivered_customer_date"] - df["order_estimated_delivery_date"]
    ).dt.days
    
    # Save back
    df.to_sql("orders_clean", conn, if_exists="replace", index=False)
    
    removed = original_count - len(df)
    print(f"      Original: {original_count:,}  |  Cleaned: {len(df):,}  |  Removed: {removed}")
    print(f"      Null in approved_at: {df['order_approved_at'].isna().sum():,}")
    print(f"      Null in delivered_date: {df['order_delivered_customer_date'].isna().sum():,}")
    return df


def clean_payments(conn):
    """Clean payments table: handle zero/negative values, validate types."""
    print("\n[...] Cleaning 'payments' table")
    
    df = pd.read_sql("SELECT * FROM payments", conn)
    original_count = len(df)
    
    # Standardize payment_type
    df["payment_type"] = df["payment_type"].str.lower().str.strip()
    
    # Flag suspicious zero-value payments
    df["is_zero_payment"] = (df["payment_value"] == 0).astype(int)
    
    # Flag negative values (data errors)
    df["is_negative_payment"] = (df["payment_value"] < 0).astype(int)
    
    # Remove exact duplicates
    df.drop_duplicates(inplace=True)
    
    # Save back
    df.to_sql("payments_clean", conn, if_exists="replace", index=False)
    
    removed = original_count - len(df)
    print(f"      Original: {original_count:,}  |  Cleaned: {len(df):,}  |  Removed: {removed}")
    print(f"      Zero-value payments: {df['is_zero_payment'].sum():,}")
    print(f"      Negative payments: {df['is_negative_payment'].sum():,}")
    print(f"      Payment types: {df['payment_type'].value_counts().to_dict()}")
    return df


def clean_order_items(conn):
    """Clean order_items table: validate prices, handle nulls."""
    print("\n[...] Cleaning 'order_items' table")
    
    df = pd.read_sql("SELECT * FROM order_items", conn)
    original_count = len(df)
    
    # Parse timestamp
    df["shipping_limit_date"] = pd.to_datetime(df["shipping_limit_date"], errors="coerce")
    
    # Calculate total item value (price + freight)
    df["total_item_value"] = df["price"] + df["freight_value"]
    
    # Remove exact duplicates
    df.drop_duplicates(inplace=True)
    
    # Flag suspicious zero-price items
    df["is_zero_price"] = (df["price"] == 0).astype(int)
    
    # Save back
    df.to_sql("order_items_clean", conn, if_exists="replace", index=False)
    
    removed = original_count - len(df)
    print(f"      Original: {original_count:,}  |  Cleaned: {len(df):,}  |  Removed: {removed}")
    print(f"      Zero-price items: {df['is_zero_price'].sum():,}")
    return df


def clean_customers(conn):
    """Clean customers table: standardize location data."""
    print("\n[...] Cleaning 'customers' table")
    
    df = pd.read_sql("SELECT * FROM customers", conn)
    original_count = len(df)
    
    # Standardize city/state
    df["customer_city"] = df["customer_city"].str.lower().str.strip()
    df["customer_state"] = df["customer_state"].str.upper().str.strip()
    
    # Remove exact duplicates on customer_id
    df.drop_duplicates(subset=["customer_id"], keep="first", inplace=True)
    
    # Save back
    df.to_sql("customers_clean", conn, if_exists="replace", index=False)
    
    removed = original_count - len(df)
    print(f"      Original: {original_count:,}  |  Cleaned: {len(df):,}  |  Removed: {removed}")
    return df


def clean_products(conn):
    """Clean products table: handle nulls in category names."""
    print("\n[...] Cleaning 'products' table")
    
    df = pd.read_sql("SELECT * FROM products", conn)
    
    # Load translations
    try:
        translations = pd.read_sql("SELECT * FROM category_translation", conn)
        # Merge to get English names
        df = df.merge(translations, on="product_category_name", how="left")
        df["product_category_english"] = df["product_category_name_english"].fillna("unknown")
        df.drop(columns=["product_category_name_english"], inplace=True, errors="ignore")
    except Exception:
        df["product_category_english"] = df["product_category_name"].fillna("unknown")
    
    # Fill null categories
    df["product_category_name"] = df["product_category_name"].fillna("unknown")
    
    # Remove exact duplicates
    df.drop_duplicates(subset=["product_id"], keep="first", inplace=True)
    
    df.to_sql("products_clean", conn, if_exists="replace", index=False)
    
    print(f"      Rows: {len(df):,}")
    print(f"      Null categories filled: {(df['product_category_name'] == 'unknown').sum()}")
    return df


def create_clean_indexes(conn):
    """Create indexes on cleaned tables for faster downstream analysis."""
    print("\n[...] Creating indexes on cleaned tables")
    indexes = [
        "CREATE INDEX IF NOT EXISTS idx_oc_order_id ON orders_clean(order_id)",
        "CREATE INDEX IF NOT EXISTS idx_oc_customer_id ON orders_clean(customer_id)",
        "CREATE INDEX IF NOT EXISTS idx_oc_status ON orders_clean(order_status)",
        "CREATE INDEX IF NOT EXISTS idx_oc_ym ON orders_clean(order_year_month)",
        "CREATE INDEX IF NOT EXISTS idx_pc_order_id ON payments_clean(order_id)",
        "CREATE INDEX IF NOT EXISTS idx_oic_order_id ON order_items_clean(order_id)",
        "CREATE INDEX IF NOT EXISTS idx_oic_product_id ON order_items_clean(product_id)",
        "CREATE INDEX IF NOT EXISTS idx_oic_seller_id ON order_items_clean(seller_id)",
        "CREATE INDEX IF NOT EXISTS idx_cc_customer_id ON customers_clean(customer_id)",
        "CREATE INDEX IF NOT EXISTS idx_prc_product_id ON products_clean(product_id)",
    ]
    for q in indexes:
        try:
            conn.execute(q)
        except Exception:
            pass
    conn.commit()
    print(f"      {len(indexes)} indexes created")


def generate_data_dictionary(conn):
    """Generate a data dictionary for all cleaned tables."""
    print("\n[...] Generating Data Dictionary")
    
    tables = ["orders_clean", "payments_clean", "order_items_clean", "customers_clean", "products_clean"]
    
    dict_rows = []
    for table in tables:
        try:
            # Single load per table (not two separate queries)
            full_df = pd.read_sql(f"SELECT * FROM {table}", conn)
            for col in full_df.columns:
                dict_rows.append({
                    "table": table,
                    "column": col,
                    "dtype": str(full_df[col].dtype),
                    "null_count": int(full_df[col].isna().sum()),
                    "null_pct": round(full_df[col].isna().sum() / len(full_df) * 100, 2),
                    "unique_count": int(full_df[col].nunique()),
                    "sample_value": str(full_df[col].dropna().iloc[0]) if not full_df[col].dropna().empty else "N/A",
                })
        except Exception as e:
            print(f"      Warning: Could not process {table}: {e}")
    
    dict_df = pd.DataFrame(dict_rows)
    
    # Save as CSV
    os.makedirs(os.path.join(os.path.dirname(os.path.dirname(DB_PATH)), "reports"), exist_ok=True)
    dict_path = os.path.join(os.path.dirname(os.path.dirname(DB_PATH)), "reports", "data_dictionary.csv")
    dict_df.to_csv(dict_path, index=False)
    
    # Also save to DB
    dict_df.to_sql("data_dictionary", conn, if_exists="replace", index=False)
    
    print(f"      Saved to: {dict_path}")
    print(f"      Total columns documented: {len(dict_df)}")


def main():
    print("=" * 60)
    print("  DATA CLEANING & VALIDATION PIPELINE")
    print("=" * 60)
    
    conn = get_connection()
    
    clean_orders(conn)
    clean_payments(conn)
    clean_order_items(conn)
    clean_customers(conn)
    clean_products(conn)
    create_clean_indexes(conn)
    generate_data_dictionary(conn)
    
    conn.close()
    
    print(f"\n{'='*60}")
    print("[✓] All tables cleaned! Cleaned tables saved with '_clean' suffix.")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
