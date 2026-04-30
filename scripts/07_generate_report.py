"""
Step 7: Generate Decision Memo & Business Report
==================================================
Creates the 1-page business report with findings and recommendations.
Usage: python scripts/07_generate_report.py
"""
import os, sys, sqlite3
import pandas as pd
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import DB_PATH, REPORTS_DIR, CURRENCY_SYMBOL

def get_conn():
    if not os.path.exists(DB_PATH):
        print("[✗] DB not found!"); sys.exit(1)
    return sqlite3.connect(DB_PATH)

def generate_report():
    conn = get_conn()
    os.makedirs(REPORTS_DIR, exist_ok=True)

    # Gather data
    try:
        summary = pd.read_sql("SELECT * FROM leakage_summary", conn)
    except:
        print("[✗] Run 04_leakage_detection.py first!"); return

    total_rev = pd.read_sql("SELECT SUM(payment_value) as t FROM payments_clean", conn)["t"].iloc[0]
    total_orders = pd.read_sql("SELECT COUNT(*) as c FROM orders_clean", conn)["c"].iloc[0]
    total_leakage = summary["total_value"].sum()
    total_recovery = summary["estimated_recovery_value"].sum()
    leak_pct = total_leakage / total_rev * 100 if total_rev > 0 else 0

    # Top state
    try:
        top_state = pd.read_sql("SELECT * FROM cohort_by_state ORDER BY leaked DESC LIMIT 1", conn)
        top_state_name = top_state["customer_state"].iloc[0] if not top_state.empty else "N/A"
        top_state_val = top_state["leaked"].iloc[0] if not top_state.empty else 0
    except:
        top_state_name, top_state_val = "N/A", 0

    # Top category
    try:
        top_cat = pd.read_sql("SELECT * FROM leakage_by_category ORDER BY leaked DESC LIMIT 1", conn)
        top_cat_name = top_cat["category"].iloc[0] if not top_cat.empty else "N/A"
    except:
        top_cat_name = "N/A"

    # Build report
    report = f"""
{'='*70}
             REVENUE LEAK DETECTION & RECOVERY SYSTEM
                        DECISION MEMO
{'='*70}
Date: {datetime.now().strftime('%Y-%m-%d %H:%M')}
Dataset: Olist Brazilian E-commerce (Real-world data)
Period: 2016-2018
{'='*70}

1. PROBLEM STATEMENT
{'─'*70}
Revenue leakage is occurring across multiple stages of the e-commerce
order lifecycle — from order creation to payment processing to delivery.
This analysis identifies, quantifies, and provides actionable recovery
strategies for each leakage type.

2. KEY METRICS
{'─'*70}
  Total Orders:          {total_orders:>12,}
  Total Revenue:         {CURRENCY_SYMBOL} {total_rev:>12,.2f}
  Total Leakage:         {CURRENCY_SYMBOL} {total_leakage:>12,.2f}
  Leakage Rate:          {leak_pct:>12.2f}%
  Recoverable Amount:    {CURRENCY_SYMBOL} {total_recovery:>12,.2f}

3. FINDINGS BY LEAKAGE TYPE
{'─'*70}
"""
    for _, row in summary.iterrows():
        report += f"""
  {row['leakage_type']}
  ├── Orders Affected:    {row['order_count']:>10,}
  ├── Value at Risk:      {CURRENCY_SYMBOL} {row['total_value']:>10,.2f}
  ├── % of Revenue:       {row['leakage_pct_of_revenue']:>10.2f}%
  ├── Recovery Potential:  {CURRENCY_SYMBOL} {row['estimated_recovery_value']:>10,.2f} ({row['estimated_recovery_pct']}%)
  └── Description:        {row['description']}
"""

    report += f"""
4. ROOT CAUSES
{'─'*70}
  a) Payment Processing Gaps
     - Orders created without payment completion
     - Possible cart abandonment or gateway failures

  b) Fulfillment Pipeline Failures
     - Paid orders not reaching delivery stage
     - Logistics bottlenecks in specific regions (top: {top_state_name})

  c) Pricing/Payment Reconciliation Errors
     - Mismatch between item pricing and collected payment
     - Potential discount/voucher calculation issues

  d) Order Processing Bottlenecks
     - Orders stuck in intermediate statuses
     - High-risk category: {top_cat_name}

5. RECOMMENDATIONS
{'─'*70}
"""
    for _, row in summary.iterrows():
        report += f"  ► {row['leakage_type']}:\n"
        for action in row['recovery_action'].split(';'):
            report += f"    • {action.strip()}\n"
        report += f"    → Expected recovery: {CURRENCY_SYMBOL} {row['estimated_recovery_value']:,.2f}\n\n"

    report += f"""
6. EXPECTED IMPACT
{'─'*70}
  If all recommendations are implemented:
  
  ┌─────────────────────────────────────────────┐
  │  Estimated Total Recovery: {CURRENCY_SYMBOL} {total_recovery:>12,.2f}  │
  │  Recovery as % of Leakage: {total_recovery/total_leakage*100 if total_leakage>0 else 0:>11.1f}%  │
  │  Revenue Improvement:      {total_recovery/total_rev*100 if total_rev>0 else 0:>11.2f}%  │
  └─────────────────────────────────────────────┘

7. NEXT STEPS
{'─'*70}
  1. Prioritize Type 2 (Paid Not Delivered) — highest recovery potential
  2. Implement payment gateway retry logic for Type 1
  3. Audit pricing engine for Type 3 mismatches
  4. Set up automated monitoring dashboard
  5. Schedule weekly pipeline runs for continuous tracking

{'='*70}
                     END OF DECISION MEMO
{'='*70}
"""

    # Save report
    report_path = os.path.join(REPORTS_DIR, "decision_memo.txt")
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report)

    print(report)
    print(f"\n[✓] Report saved to: {report_path}")
    conn.close()

if __name__ == "__main__":
    generate_report()
