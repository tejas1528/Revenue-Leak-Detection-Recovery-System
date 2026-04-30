"""
Step 3: Data Quality Framework
===============================
Runs validation checks on the cleaned data and logs results.

Usage:
    python scripts/03_data_quality.py
"""

import os
import sys
import sqlite3
import pandas as pd
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import DB_PATH, REPORTS_DIR


def get_connection():
    if not os.path.exists(DB_PATH):
        print("[✗] Database not found. Run 01_load_data.py first!")
        sys.exit(1)
    return sqlite3.connect(DB_PATH)


def run_check(conn, check_name, query, expected_result=None, severity="WARNING"):
    """Run a single data quality check and return the result."""
    try:
        result = pd.read_sql(query, conn)
        
        if expected_result is not None:
            passed = len(result) == expected_result
        else:
            passed = len(result) == 0  # Default: expect no violations
        
        status = "PASS" if passed else "FAIL"
        icon = "✓" if passed else "✗"
        
        print(f"  [{icon}] {check_name}: {status} ({len(result)} records)")
        
        return {
            "check_name": check_name,
            "status": status,
            "severity": severity,
            "violation_count": len(result),
            "timestamp": datetime.now().isoformat(),
            "query": query.strip()[:200],
        }
    except Exception as e:
        print(f"  [!] {check_name}: ERROR - {e}")
        return {
            "check_name": check_name,
            "status": "ERROR",
            "severity": "CRITICAL",
            "violation_count": -1,
            "timestamp": datetime.now().isoformat(),
            "query": query.strip()[:200],
        }


def run_all_checks():
    """Run the complete data quality framework."""
    
    print("=" * 60)
    print("  DATA QUALITY FRAMEWORK")
    print("=" * 60)
    
    conn = get_connection()
    results = []
    
    # ──────────────────────────────────────────
    # CHECK 1: Duplicate order_ids in orders
    # ──────────────────────────────────────────
    print("\n── Uniqueness Checks ──")
    results.append(run_check(
        conn, "Duplicate order_id in orders_clean",
        """
        SELECT order_id, COUNT(*) as cnt
        FROM orders_clean
        GROUP BY order_id
        HAVING COUNT(*) > 1
        """,
        severity="CRITICAL"
    ))
    
    # ──────────────────────────────────────────
    # CHECK 2: Duplicate order_ids in payments
    # (EXPECTED: Some orders have multiple payment installments)
    # ──────────────────────────────────────────
    results.append(run_check(
        conn, "Orders with multiple payment records (expected)",
        """
        SELECT order_id, COUNT(*) as cnt
        FROM payments_clean
        GROUP BY order_id
        HAVING COUNT(*) > 1
        """,
        expected_result=None,  # We just want to log the count
        severity="INFO"
    ))
    
    # ──────────────────────────────────────────
    # CHECK 3: Negative payment values
    # ──────────────────────────────────────────
    print("\n── Value Validation Checks ──")
    results.append(run_check(
        conn, "Negative payment values",
        """
        SELECT order_id, payment_value
        FROM payments_clean
        WHERE payment_value < 0
        """,
        severity="CRITICAL"
    ))
    
    # ──────────────────────────────────────────
    # CHECK 4: Zero-value payments
    # ──────────────────────────────────────────
    results.append(run_check(
        conn, "Zero-value payments",
        """
        SELECT order_id, payment_value, payment_type
        FROM payments_clean
        WHERE payment_value = 0
        """,
        severity="WARNING"
    ))
    
    # ──────────────────────────────────────────
    # CHECK 5: Orders without payments (Leakage Type 1)
    # ──────────────────────────────────────────
    print("\n── Referential Integrity Checks ──")
    results.append(run_check(
        conn, "Orders without any payment record",
        """
        SELECT o.order_id, o.order_status
        FROM orders_clean o
        LEFT JOIN payments_clean p ON o.order_id = p.order_id
        WHERE p.order_id IS NULL
        """,
        severity="CRITICAL"
    ))
    
    # ──────────────────────────────────────────
    # CHECK 6: Payments without orders
    # ──────────────────────────────────────────
    results.append(run_check(
        conn, "Payments without matching order",
        """
        SELECT p.order_id, p.payment_value
        FROM payments_clean p
        LEFT JOIN orders_clean o ON p.order_id = o.order_id
        WHERE o.order_id IS NULL
        """,
        severity="CRITICAL"
    ))
    
    # ──────────────────────────────────────────
    # CHECK 7: Order items without order
    # ──────────────────────────────────────────
    results.append(run_check(
        conn, "Order items without matching order",
        """
        SELECT oi.order_id
        FROM order_items_clean oi
        LEFT JOIN orders_clean o ON oi.order_id = o.order_id
        WHERE o.order_id IS NULL
        """,
        severity="CRITICAL"
    ))
    
    # ──────────────────────────────────────────
    # CHECK 8: Timestamp sanity
    # ──────────────────────────────────────────
    print("\n── Timestamp Checks ──")
    results.append(run_check(
        conn, "Orders delivered before purchase",
        """
        SELECT order_id, order_purchase_timestamp, order_delivered_customer_date
        FROM orders_clean
        WHERE order_delivered_customer_date < order_purchase_timestamp
          AND order_delivered_customer_date IS NOT NULL
        """,
        severity="WARNING"
    ))
    
    # ──────────────────────────────────────────
    # CHECK 9: Approved before purchased
    # ──────────────────────────────────────────
    results.append(run_check(
        conn, "Orders approved before purchase",
        """
        SELECT order_id, order_purchase_timestamp, order_approved_at
        FROM orders_clean
        WHERE order_approved_at < order_purchase_timestamp
          AND order_approved_at IS NOT NULL
        """,
        severity="WARNING"
    ))
    
    # ──────────────────────────────────────────
    # CHECK 10: Payment value vs item value mismatch
    # ──────────────────────────────────────────
    print("\n── Reconciliation Checks ──")
    results.append(run_check(
        conn, "Payment vs item value mismatch (>R$5 difference)",
        """
        SELECT 
            oi.order_id,
            SUM(oi.total_item_value) as item_total,
            p.payment_total,
            ABS(SUM(oi.total_item_value) - p.payment_total) as diff
        FROM order_items_clean oi
        JOIN (
            SELECT order_id, SUM(payment_value) as payment_total
            FROM payments_clean
            GROUP BY order_id
        ) p ON oi.order_id = p.order_id
        GROUP BY oi.order_id
        HAVING ABS(SUM(oi.total_item_value) - p.payment_total) > 5
        """,
        severity="WARNING"
    ))
    
    # ──────────────────────────────────────────
    # SUMMARY
    # ──────────────────────────────────────────
    results_df = pd.DataFrame(results)
    results_df.to_sql("data_quality_results", conn, if_exists="replace", index=False)
    
    # Save as CSV
    os.makedirs(REPORTS_DIR, exist_ok=True)
    results_path = os.path.join(REPORTS_DIR, "data_quality_report.csv")
    results_df.to_csv(results_path, index=False)
    
    # Print summary
    passed = len(results_df[results_df["status"] == "PASS"])
    failed = len(results_df[results_df["status"] == "FAIL"])
    errors = len(results_df[results_df["status"] == "ERROR"])
    
    print(f"\n{'='*60}")
    print(f"  RESULTS: {passed} PASS  |  {failed} FAIL  |  {errors} ERROR")
    print(f"  Report saved to: {results_path}")
    print(f"{'='*60}")
    
    conn.close()
    return results_df


if __name__ == "__main__":
    run_all_checks()
