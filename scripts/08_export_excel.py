"""
Step 8: Export Analysis to Excel Workbook
==========================================
Creates a professional Excel report with multiple sheets.
Usage: python scripts/08_export_excel.py
"""
import os, sys, sqlite3
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import DB_PATH, REPORTS_DIR

def get_conn():
    if not os.path.exists(DB_PATH):
        print("[✗] DB not found!"); sys.exit(1)
    return sqlite3.connect(DB_PATH)

def export():
    print("="*60 + "\n  EXCEL EXPORT\n" + "="*60)
    conn = get_conn()
    os.makedirs(REPORTS_DIR, exist_ok=True)
    
    excel_path = os.path.join(REPORTS_DIR, "revenue_leakage_report.xlsx")
    
    # Define sheets to export
    sheets = {
        "Leakage Summary":       "SELECT * FROM leakage_summary",
        "Data Quality":          "SELECT * FROM data_quality_results",
        "Data Dictionary":       "SELECT * FROM data_dictionary",
        "Monthly Trends":        "SELECT * FROM monthly_anomalies ORDER BY order_year_month",
        "By State":              "SELECT * FROM cohort_by_state ORDER BY leaked DESC",
        "By Product Category":   "SELECT * FROM leakage_by_category ORDER BY leaked DESC",
        "By Payment Method":     "SELECT * FROM leakage_by_payment_method",
        "By Seller":             "SELECT * FROM leakage_by_seller ORDER BY leaked DESC",
        "Delivery Delays":       "SELECT * FROM delivery_delay_analysis",
        "Order Anomalies":       "SELECT * FROM order_anomalies WHERE is_anomaly=1 ORDER BY order_value DESC",
        "Type1 Unpaid":          "SELECT * FROM leakage_type_1",
        "Type2 Undelivered":     "SELECT * FROM leakage_type_2",
        "Type3 Mismatch":        "SELECT * FROM leakage_type_3 ORDER BY abs_difference DESC",
        "Funnel Summary":        "SELECT * FROM leakage_type_4_summary ORDER BY order_count DESC",
    }
    
    with pd.ExcelWriter(excel_path, engine="openpyxl") as writer:
        for sheet_name, query in sheets.items():
            try:
                df = pd.read_sql(query, conn)
                df.to_excel(writer, sheet_name=sheet_name, index=False)
                print(f"  [✓] {sheet_name}: {len(df):,} rows")
            except Exception as e:
                print(f"  [!] {sheet_name}: Skipped ({e})")
    
    conn.close()
    
    file_size = os.path.getsize(excel_path) / 1024
    print(f"\n[✓] Excel report saved: {excel_path} ({file_size:.0f} KB)")

if __name__ == "__main__":
    export()
