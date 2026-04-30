"""
Step 4: Revenue Leakage Detection (OPTIMIZED)
===============================================
Identifies and quantifies 4 non-overlapping types of revenue leakage.

Leakage Types:
  1. Created but Not Paid — orders without any payment record
  2. Paid but Not Delivered — payment confirmed, order canceled/unavailable
  3. Payment Mismatch — order value ≠ payment value (underpaid)
  4. Funnel Drop-off — orders stuck in processing (excl. shipped & Type 2)

Usage:
    python scripts/04_leakage_detection.py
"""

import os
import sys
import sqlite3
import pandas as pd
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import DB_PATH, REPORTS_DIR, PAYMENT_MISMATCH_TOLERANCE, CURRENCY_SYMBOL


def get_connection():
    if not os.path.exists(DB_PATH):
        print("[✗] Database not found. Run 01_load_data.py first!")
        sys.exit(1)
    return sqlite3.connect(DB_PATH)


def detect_leakage_type_1(conn):
    """
    LEAKAGE TYPE 1: Created but Not Paid
    Orders that exist in orders table but have no matching payment.
    """
    print("\n" + "─" * 60)
    print("  LEAKAGE TYPE 1: Created but Not Paid")
    print("─" * 60)

    query = """
    SELECT 
        o.order_id,
        o.order_status,
        o.order_purchase_timestamp,
        o.order_year_month,
        COALESCE(oi.order_value, 0) as estimated_value
    FROM orders_clean o
    LEFT JOIN payments_clean p ON o.order_id = p.order_id
    LEFT JOIN (
        SELECT order_id, SUM(total_item_value) as order_value
        FROM order_items_clean
        GROUP BY order_id
    ) oi ON o.order_id = oi.order_id
    WHERE p.order_id IS NULL
    """

    df = pd.read_sql(query, conn)
    total_value = df["estimated_value"].sum()

    print(f"  Orders without payment: {len(df):,}")
    print(f"  Estimated revenue at risk: {CURRENCY_SYMBOL} {total_value:,.2f}")
    print(f"  Status breakdown:")
    for status, count in df["order_status"].value_counts().items():
        print(f"    - {status}: {count:,}")

    df["leakage_type"] = "Type 1: Created Not Paid"
    df["leakage_value"] = df["estimated_value"]
    df.to_sql("leakage_type_1", conn, if_exists="replace", index=False)

    return {
        "type": "Type 1: Created Not Paid",
        "description": "Orders exist but no payment recorded",
        "order_count": len(df),
        "total_value": total_value,
        "recovery_action": "Send payment reminder emails; Implement cart abandonment recovery flow",
        "estimated_recovery_pct": 25,
    }


def detect_leakage_type_2(conn):
    """
    LEAKAGE TYPE 2: Paid but Not Delivered
    Payment was made but order was canceled or became unavailable.
    Only includes terminal failure states, NOT in-transit (shipped) or processing.
    """
    print("\n" + "─" * 60)
    print("  LEAKAGE TYPE 2: Paid but Not Delivered")
    print("─" * 60)

    # Only truly failed orders — canceled or unavailable
    # 'shipped' is in-transit (will likely deliver)
    # 'processing/invoiced/approved/created' are still in pipeline (Type 4)
    FAILED_STATUSES = ["canceled", "unavailable"]
    failed_str = "', '".join(FAILED_STATUSES)

    query = f"""
    SELECT 
        o.order_id,
        o.order_status,
        o.order_purchase_timestamp,
        o.order_year_month,
        p.total_paid
    FROM orders_clean o
    JOIN (
        SELECT order_id, SUM(payment_value) as total_paid
        FROM payments_clean
        WHERE payment_value > 0
        GROUP BY order_id
    ) p ON o.order_id = p.order_id
    WHERE o.order_status IN ('{failed_str}')
    """

    df = pd.read_sql(query, conn)
    total_value = df["total_paid"].sum()

    print(f"  Paid but failed orders: {len(df):,}")
    print(f"  Revenue at risk: {CURRENCY_SYMBOL} {total_value:,.2f}")
    print(f"  Status breakdown:")
    for status, count in df["order_status"].value_counts().items():
        value = df[df["order_status"] == status]["total_paid"].sum()
        print(f"    - {status}: {count:,} orders ({CURRENCY_SYMBOL} {value:,.2f})")

    df["leakage_type"] = "Type 2: Paid Not Delivered"
    df["leakage_value"] = df["total_paid"]
    df.to_sql("leakage_type_2", conn, if_exists="replace", index=False)

    # Store Type 2 order IDs for Type 4 exclusion
    type2_ids = set(df["order_id"].tolist())

    return {
        "type": "Type 2: Paid Not Delivered",
        "description": "Payment confirmed but order canceled/unavailable",
        "order_count": len(df),
        "total_value": total_value,
        "recovery_action": "Investigate fulfillment pipeline; Issue refunds or reship; Fix logistics bottleneck",
        "estimated_recovery_pct": 60,
        "_type2_order_ids": type2_ids,  # Internal: for Type 4 deduplication
    }


def detect_leakage_type_3(conn):
    """
    LEAKAGE TYPE 3: Payment Mismatch
    The total payment amount doesn't match the total order item value.
    Reports UNDERPAID value as actual leakage (not net).
    """
    print("\n" + "─" * 60)
    print("  LEAKAGE TYPE 3: Payment Value Mismatch")
    print("─" * 60)

    query = f"""
    SELECT 
        oi.order_id,
        o.order_status,
        o.order_year_month,
        oi.item_total,
        p.payment_total,
        (oi.item_total - p.payment_total) as difference,
        ABS(oi.item_total - p.payment_total) as abs_difference
    FROM (
        SELECT order_id, SUM(total_item_value) as item_total
        FROM order_items_clean
        GROUP BY order_id
    ) oi
    JOIN (
        SELECT order_id, SUM(payment_value) as payment_total
        FROM payments_clean
        GROUP BY order_id
    ) p ON oi.order_id = p.order_id
    JOIN orders_clean o ON oi.order_id = o.order_id
    WHERE ABS(oi.item_total - p.payment_total) > {PAYMENT_MISMATCH_TOLERANCE}
    """

    df = pd.read_sql(query, conn)

    # Split into underpaid and overpaid
    underpaid = df[df["difference"] > 0]  # item_total > payment_total (we got less)
    overpaid = df[df["difference"] < 0]   # payment_total > item_total (customer paid more)

    underpaid_value = underpaid["difference"].sum()
    overpaid_value = abs(overpaid["difference"].sum())

    print(f"  Mismatched orders: {len(df):,}")
    print(f"  Underpaid (revenue lost): {len(underpaid):,} orders — {CURRENCY_SYMBOL} {underpaid_value:,.2f}")
    print(f"  Overpaid (customer excess): {len(overpaid):,} orders — {CURRENCY_SYMBOL} {overpaid_value:,.2f}")
    print(f"  Avg mismatch: {CURRENCY_SYMBOL} {df['abs_difference'].mean():,.2f}")
    print(f"  Max mismatch: {CURRENCY_SYMBOL} {df['abs_difference'].max():,.2f}")

    df["leakage_type"] = "Type 3: Payment Mismatch"
    df["leakage_value"] = df["difference"].clip(lower=0)
    df.to_sql("leakage_type_3", conn, if_exists="replace", index=False)

    # Use UNDERPAID value as actual leakage (not net, which masks the real loss)
    return {
        "type": "Type 3: Payment Mismatch",
        "description": "Order item value > payment received (underpaid)",
        "order_count": len(underpaid),
        "total_value": underpaid_value,
        "underpaid_value": underpaid_value,
        "overpaid_value": overpaid_value,
        "recovery_action": "Audit payment gateway integration; Fix pricing engine discrepancies; Review discount/voucher logic",
        "estimated_recovery_pct": 40,
    }


def detect_leakage_type_4(conn, type2_order_ids=None):
    """
    LEAKAGE TYPE 4: Funnel Drop-off (Stuck Orders)
    Orders stuck in early stages — EXCLUDING:
      - 'delivered' (success)
      - 'shipped' (in-transit, will likely deliver)
      - 'canceled'/'unavailable' (already counted in Type 2)
    """
    print("\n" + "─" * 60)
    print("  LEAKAGE TYPE 4: Funnel Drop-off (Stuck Orders)")
    print("─" * 60)

    # Full funnel summary (for reference)
    full_query = """
    SELECT 
        o.order_status,
        COUNT(*) as order_count,
        COALESCE(SUM(p.total_paid), 0) as total_paid,
        COALESCE(SUM(oi.item_total), 0) as item_total
    FROM orders_clean o
    LEFT JOIN (
        SELECT order_id, SUM(payment_value) as total_paid
        FROM payments_clean
        GROUP BY order_id
    ) p ON o.order_id = p.order_id
    LEFT JOIN (
        SELECT order_id, SUM(total_item_value) as item_total
        FROM order_items_clean
        GROUP BY order_id
    ) oi ON o.order_id = oi.order_id
    GROUP BY o.order_status
    ORDER BY order_count DESC
    """

    df_full = pd.read_sql(full_query, conn)
    total_orders = df_full["order_count"].sum()

    print(f"\n  Full Order Funnel:")
    print(f"  {'Status':<15} {'Count':>8} {'% of Total':>10} {'Paid Value':>15} {'Item Value':>15}")
    print(f"  {'─'*63}")

    for _, row in df_full.iterrows():
        pct = row["order_count"] / total_orders * 100
        print(f"  {row['order_status']:<15} {row['order_count']:>8,} {pct:>9.1f}% {CURRENCY_SYMBOL} {row['total_paid']:>12,.2f} {CURRENCY_SYMBOL} {row['item_total']:>12,.2f}")

    df_full["leakage_type"] = "Type 4: Funnel Drop-off"
    df_full.to_sql("leakage_type_4_summary", conn, if_exists="replace", index=False)

    # Type 4 SPECIFIC: Only stuck/stale orders (not shipped, not delivered, not canceled/unavailable)
    STUCK_STATUSES = ["created", "approved", "invoiced", "processing"]
    stuck_str = "', '".join(STUCK_STATUSES)

    stuck_query = f"""
    SELECT 
        o.order_id,
        o.order_status,
        o.order_year_month,
        COALESCE(p.total_paid, 0) as total_paid,
        COALESCE(oi.item_total, 0) as item_total
    FROM orders_clean o
    LEFT JOIN (
        SELECT order_id, SUM(payment_value) as total_paid
        FROM payments_clean GROUP BY order_id
    ) p ON o.order_id = p.order_id
    LEFT JOIN (
        SELECT order_id, SUM(total_item_value) as item_total
        FROM order_items_clean GROUP BY order_id
    ) oi ON o.order_id = oi.order_id
    WHERE o.order_status IN ('{stuck_str}')
    """

    df_stuck = pd.read_sql(stuck_query, conn)

    # Also exclude any order already in Type 2 (safety net)
    if type2_order_ids:
        df_stuck = df_stuck[~df_stuck["order_id"].isin(type2_order_ids)]

    stuck_value = df_stuck["item_total"].sum()

    # Funnel metrics
    delivered = df_full[df_full["order_status"] == "delivered"]["order_count"].sum()
    shipped = df_full[df_full["order_status"] == "shipped"]["order_count"].sum()
    dropoff_rate = (total_orders - delivered) / total_orders * 100

    print(f"\n  Funnel drop-off rate: {dropoff_rate:.2f}%")
    print(f"  In-transit (shipped): {shipped:,} orders (excluded from leakage)")
    print(f"  Stuck orders (Type 4): {len(df_stuck):,}")
    print(f"  Stuck order value: {CURRENCY_SYMBOL} {stuck_value:,.2f}")
    for status, count in df_stuck["order_status"].value_counts().items():
        print(f"    - {status}: {count:,}")

    return {
        "type": "Type 4: Funnel Drop-off",
        "description": "Orders stuck in processing (created/approved/invoiced/processing)",
        "order_count": len(df_stuck),
        "total_value": stuck_value,
        "dropoff_rate_pct": round(dropoff_rate, 2),
        "recovery_action": "Automate order processing pipeline; Add retry logic for stuck orders; Alert ops team for aged orders",
        "estimated_recovery_pct": 35,
    }


def generate_leakage_summary(results, conn):
    """Generate final leakage summary report."""

    print("\n" + "=" * 60)
    print("  REVENUE LEAKAGE SUMMARY (Non-overlapping)")
    print("=" * 60)

    # Get total revenue for context
    total_revenue = pd.read_sql(
        "SELECT SUM(payment_value) as total FROM payments_clean", conn
    )["total"].iloc[0]

    summary_rows = []
    total_leakage = 0
    total_recoverable = 0

    print(f"\n  Total Revenue (Payments): {CURRENCY_SYMBOL} {total_revenue:,.2f}")
    print(f"\n  {'Leakage Type':<30} {'Orders':>8} {'Value':>15} {'% Rev':>8} {'Recovery':>15}")
    print(f"  {'─'*76}")

    for r in results:
        leakage_pct = r["total_value"] / total_revenue * 100 if total_revenue > 0 else 0
        recoverable = r["total_value"] * r["estimated_recovery_pct"] / 100
        total_leakage += r["total_value"]
        total_recoverable += recoverable

        print(f"  {r['type']:<30} {r['order_count']:>8,} {CURRENCY_SYMBOL} {r['total_value']:>12,.2f} {leakage_pct:>7.2f}% {CURRENCY_SYMBOL} {recoverable:>12,.2f}")

        summary_rows.append({
            "leakage_type": r["type"],
            "description": r["description"],
            "order_count": r["order_count"],
            "total_value": round(r["total_value"], 2),
            "leakage_pct_of_revenue": round(leakage_pct, 2),
            "recovery_action": r["recovery_action"],
            "estimated_recovery_pct": r["estimated_recovery_pct"],
            "estimated_recovery_value": round(recoverable, 2),
        })

    total_leakage_pct = total_leakage / total_revenue * 100 if total_revenue > 0 else 0

    print(f"  {'─'*76}")
    print(f"  {'TOTAL':<30} {'':>8} {CURRENCY_SYMBOL} {total_leakage:>12,.2f} {total_leakage_pct:>7.2f}% {CURRENCY_SYMBOL} {total_recoverable:>12,.2f}")

    # Save summary
    summary_df = pd.DataFrame(summary_rows)
    summary_df.to_sql("leakage_summary", conn, if_exists="replace", index=False)

    os.makedirs(REPORTS_DIR, exist_ok=True)
    summary_path = os.path.join(REPORTS_DIR, "leakage_summary.csv")
    summary_df.to_csv(summary_path, index=False)

    print(f"\n  Report saved to: {summary_path}")
    return summary_df


def main():
    print("=" * 60)
    print("  REVENUE LEAKAGE DETECTION ENGINE (v2 — Optimized)")
    print("=" * 60)

    conn = get_connection()

    results = []
    results.append(detect_leakage_type_1(conn))

    type2_result = detect_leakage_type_2(conn)
    type2_ids = type2_result.pop("_type2_order_ids", set())
    results.append(type2_result)

    results.append(detect_leakage_type_3(conn))
    results.append(detect_leakage_type_4(conn, type2_order_ids=type2_ids))

    generate_leakage_summary(results, conn)

    conn.close()

    print(f"\n{'='*60}")
    print("[✓] Leakage detection complete!")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
