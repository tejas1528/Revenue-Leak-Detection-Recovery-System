"""
Step 1: Load CSV Data into SQLite Database
==========================================
Run this FIRST to set up your database.

Usage:
    python scripts/01_load_data.py
"""

import os
import sys
import sqlite3
import pandas as pd

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import CSV_FILES, DB_PATH


def create_database():
    """Create SQLite database and load all CSV files into it."""
    
    # Ensure data directory exists
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    
    # Connect to SQLite
    conn = sqlite3.connect(DB_PATH)
    print(f"[✓] Connected to database: {DB_PATH}")
    
    tables_loaded = 0
    
    for table_name, csv_path in CSV_FILES.items():
        if not os.path.exists(csv_path):
            print(f"[✗] File not found: {csv_path}")
            continue
        
        print(f"\n[...] Loading '{table_name}' from {os.path.basename(csv_path)}")
        
        # Read CSV
        df = pd.read_csv(csv_path)
        
        # Load into SQLite (replace if exists)
        df.to_sql(table_name, conn, if_exists="replace", index=False)
        
        print(f"      Rows: {len(df):,}  |  Columns: {len(df.columns)}")
        print(f"      Columns: {', '.join(df.columns.tolist())}")
        tables_loaded += 1
    
    # Create indexes for query performance
    print(f"\n[...] Creating database indexes...")
    index_queries = [
        "CREATE INDEX IF NOT EXISTS idx_orders_order_id ON orders(order_id)",
        "CREATE INDEX IF NOT EXISTS idx_orders_customer_id ON orders(customer_id)",
        "CREATE INDEX IF NOT EXISTS idx_orders_status ON orders(order_status)",
        "CREATE INDEX IF NOT EXISTS idx_order_items_order_id ON order_items(order_id)",
        "CREATE INDEX IF NOT EXISTS idx_order_items_product_id ON order_items(product_id)",
        "CREATE INDEX IF NOT EXISTS idx_order_items_seller_id ON order_items(seller_id)",
        "CREATE INDEX IF NOT EXISTS idx_payments_order_id ON payments(order_id)",
        "CREATE INDEX IF NOT EXISTS idx_customers_customer_id ON customers(customer_id)",
        "CREATE INDEX IF NOT EXISTS idx_products_product_id ON products(product_id)",
        "CREATE INDEX IF NOT EXISTS idx_sellers_seller_id ON sellers(seller_id)",
        "CREATE INDEX IF NOT EXISTS idx_reviews_order_id ON reviews(order_id)",
    ]
    for q in index_queries:
        try:
            conn.execute(q)
        except Exception:
            pass  # Table may not exist
    conn.commit()
    print(f"      {len(index_queries)} indexes created")

    conn.close()
    print(f"\n{'='*60}")
    print(f"[✓] Database ready! {tables_loaded} tables loaded into {DB_PATH}")
    print(f"{'='*60}")


if __name__ == "__main__":
    create_database()
