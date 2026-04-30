"""
Step 5: Advanced Analysis — Anomaly Detection, Cohorts, Segmentation
=====================================================================
Usage: python scripts/05_advanced_analysis.py
"""
import os, sys, sqlite3
import pandas as pd, numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler
import warnings
warnings.filterwarnings("ignore")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import DB_PATH, REPORTS_DIR, ANOMALY_CONTAMINATION, ZSCORE_THRESHOLD, CURRENCY_SYMBOL

def get_conn():
    if not os.path.exists(DB_PATH):
        print("[✗] DB not found. Run previous scripts first!"); sys.exit(1)
    return sqlite3.connect(DB_PATH)

def time_series_anomalies(conn):
    print("\n── 1. TIME-SERIES ANOMALY DETECTION ──")
    q = """SELECT o.order_year_month, COUNT(DISTINCT o.order_id) as order_count,
           COALESCE(SUM(p.payment_value),0) as total_revenue,
           COUNT(DISTINCT CASE WHEN o.order_status!='delivered' THEN o.order_id END) as non_del,
           COALESCE(SUM(CASE WHEN o.order_status!='delivered' THEN p.payment_value ELSE 0 END),0) as at_risk
        FROM orders_clean o LEFT JOIN payments_clean p ON o.order_id=p.order_id
        WHERE o.order_year_month IS NOT NULL GROUP BY o.order_year_month ORDER BY 1"""
    df = pd.read_sql(q, conn)
    if len(df) < 5:
        print("  Not enough data"); return df
    for c in ["total_revenue","order_count","at_risk"]:
        m,s = df[c].mean(), df[c].std()
        df[f"{c}_zscore"] = (df[c]-m)/s if s>0 else 0
        df[f"{c}_anomaly"] = (abs(df[f"{c}_zscore"])>ZSCORE_THRESHOLD).astype(int)
    X = StandardScaler().fit_transform(df[["order_count","total_revenue","non_del","at_risk"]].fillna(0))
    df["is_anomaly"] = (IsolationForest(contamination=ANOMALY_CONTAMINATION, random_state=42).fit_predict(X)==-1).astype(int)
    df["leakage_rate"] = np.where(df["total_revenue"]>0, df["at_risk"]/df["total_revenue"]*100, 0)
    anom = df[df["is_anomaly"]==1]
    print(f"  Monthly points: {len(df)} | Anomalous: {len(anom)}")
    for _,r in anom.iterrows():
        print(f"    {r['order_year_month']} — Orders:{r['order_count']:,} Rev:{CURRENCY_SYMBOL}{r['total_revenue']:,.0f} AtRisk:{CURRENCY_SYMBOL}{r['at_risk']:,.0f}")
    df.to_sql("monthly_anomalies", conn, if_exists="replace", index=False)
    return df

def cohort_analysis(conn):
    print("\n── 2. CUSTOMER COHORT ANALYSIS ──")
    q = """SELECT c.customer_state, COUNT(DISTINCT o.order_id) as total_orders,
           COUNT(DISTINCT CASE WHEN o.order_status='delivered' THEN o.order_id END) as delivered,
           COUNT(DISTINCT CASE WHEN o.order_status='canceled' THEN o.order_id END) as canceled,
           COALESCE(SUM(p.payment_value),0) as total_paid,
           COALESCE(SUM(CASE WHEN o.order_status!='delivered' THEN p.payment_value ELSE 0 END),0) as leaked
        FROM orders_clean o JOIN customers_clean c ON o.customer_id=c.customer_id
        LEFT JOIN payments_clean p ON o.order_id=p.order_id
        GROUP BY c.customer_state HAVING total_orders>=10 ORDER BY leaked DESC"""
    df = pd.read_sql(q, conn)
    df["leak_rate"] = np.where(df["total_paid"]>0, df["leaked"]/df["total_paid"]*100, 0)
    print(f"  Top 10 states by leaked revenue:")
    for _,r in df.head(10).iterrows():
        print(f"    {r['customer_state']}: {r['total_orders']:,} orders, {CURRENCY_SYMBOL}{r['leaked']:,.0f} leaked ({r['leak_rate']:.1f}%)")
    df.to_sql("cohort_by_state", conn, if_exists="replace", index=False)
    return df

def product_segmentation(conn):
    print("\n── 3. PRODUCT CATEGORY SEGMENTATION ──")
    q = """SELECT pr.product_category_english as category,
           COUNT(DISTINCT oi.order_id) as orders, SUM(oi.total_item_value) as total_val,
           SUM(CASE WHEN o.order_status!='delivered' THEN oi.total_item_value ELSE 0 END) as leaked
        FROM order_items_clean oi JOIN orders_clean o ON oi.order_id=o.order_id
        JOIN products_clean pr ON oi.product_id=pr.product_id
        GROUP BY category HAVING orders>=5 ORDER BY leaked DESC"""
    df = pd.read_sql(q, conn)
    df["leak_rate"] = np.where(df["total_val"]>0, df["leaked"]/df["total_val"]*100, 0)
    print(f"  Top 10 categories:")
    for _,r in df.head(10).iterrows():
        print(f"    {str(r['category'])[:25]}: {r['orders']:,} orders, {CURRENCY_SYMBOL}{r['leaked']:,.0f} leaked ({r['leak_rate']:.1f}%)")
    df.to_sql("leakage_by_category", conn, if_exists="replace", index=False)
    return df

def payment_method_analysis(conn):
    print("\n── 4. PAYMENT METHOD ANALYSIS ──")
    q = """SELECT p.payment_type, COUNT(DISTINCT p.order_id) as orders,
           SUM(p.payment_value) as total_paid,
           SUM(CASE WHEN o.order_status!='delivered' THEN p.payment_value ELSE 0 END) as leaked,
           AVG(p.payment_installments) as avg_inst
        FROM payments_clean p JOIN orders_clean o ON p.order_id=o.order_id
        GROUP BY p.payment_type ORDER BY leaked DESC"""
    df = pd.read_sql(q, conn)
    df["leak_rate"] = np.where(df["total_paid"]>0, df["leaked"]/df["total_paid"]*100, 0)
    for _,r in df.iterrows():
        print(f"    {r['payment_type']}: {r['orders']:,} orders, {CURRENCY_SYMBOL}{r['leaked']:,.0f} leaked ({r['leak_rate']:.1f}%)")
    df.to_sql("leakage_by_payment_method", conn, if_exists="replace", index=False)
    return df

def high_value_anomalies(conn):
    print("\n── 5. HIGH-VALUE ORDER ANOMALIES ──")
    q = """SELECT oi.order_id, o.order_status, SUM(oi.total_item_value) as order_value,
           COALESCE(p.pt,0) as payment_total, COUNT(oi.order_item_id) as items
        FROM order_items_clean oi JOIN orders_clean o ON oi.order_id=o.order_id
        LEFT JOIN (SELECT order_id,SUM(payment_value) as pt FROM payments_clean GROUP BY order_id) p
        ON oi.order_id=p.order_id GROUP BY oi.order_id"""
    df = pd.read_sql(q, conn)
    df["val_diff"] = abs(df["order_value"]-df["payment_total"])
    X = StandardScaler().fit_transform(df[["order_value","payment_total","items","val_diff"]].fillna(0))
    df["is_anomaly"] = (IsolationForest(contamination=ANOMALY_CONTAMINATION, random_state=42).fit_predict(X)==-1).astype(int)
    anom = df[df["is_anomaly"]==1].sort_values("order_value", ascending=False)
    print(f"  Total: {len(df):,} | Anomalous: {len(anom):,} | Anomaly value: {CURRENCY_SYMBOL}{anom['order_value'].sum():,.0f}")
    df.to_sql("order_anomalies", conn, if_exists="replace", index=False)
    return anom

def seller_analysis(conn):
    """Analyze leakage by seller — which sellers cause the most problems."""
    print("\n── 6. SELLER LEAKAGE ANALYSIS ──")
    q = """SELECT 
           s.seller_id, s.seller_city, s.seller_state,
           COUNT(DISTINCT oi.order_id) as total_orders,
           SUM(oi.total_item_value) as total_value,
           COUNT(DISTINCT CASE WHEN o.order_status='delivered' THEN oi.order_id END) as delivered,
           COUNT(DISTINCT CASE WHEN o.order_status IN ('canceled','unavailable') THEN oi.order_id END) as failed,
           SUM(CASE WHEN o.order_status IN ('canceled','unavailable') THEN oi.total_item_value ELSE 0 END) as leaked
        FROM order_items_clean oi
        JOIN orders_clean o ON oi.order_id=o.order_id
        JOIN sellers s ON oi.seller_id=s.seller_id
        GROUP BY s.seller_id HAVING total_orders>=5
        ORDER BY leaked DESC"""
    df = pd.read_sql(q, conn)
    df["fail_rate"] = np.where(df["total_orders"]>0, df["failed"]/df["total_orders"]*100, 0)
    df["leak_rate"] = np.where(df["total_value"]>0, df["leaked"]/df["total_value"]*100, 0)
    
    print(f"  Sellers analyzed: {len(df):,}")
    high_risk = df[df["fail_rate"] > 10]
    print(f"  High-risk sellers (>10% fail rate): {len(high_risk):,}")
    print(f"\n  Top 10 sellers by leaked value:")
    for _,r in df.head(10).iterrows():
        print(f"    {r['seller_id'][:12]}... ({r['seller_state']}): {r['total_orders']:,} orders, "
              f"{CURRENCY_SYMBOL}{r['leaked']:,.0f} leaked ({r['fail_rate']:.1f}% fail)")
    
    df.to_sql("leakage_by_seller", conn, if_exists="replace", index=False)
    return df

def delivery_delay_analysis(conn):
    """Correlate delivery delays with leakage patterns."""
    print("\n── 7. DELIVERY DELAY vs LEAKAGE ──")
    q = """SELECT 
           o.order_id, o.order_status, o.delivery_delay_days,
           COALESCE(p.pt, 0) as payment_total,
           COALESCE(r.review_score, 0) as review_score
        FROM orders_clean o
        LEFT JOIN (SELECT order_id, SUM(payment_value) as pt FROM payments_clean GROUP BY order_id) p
        ON o.order_id=p.order_id
        LEFT JOIN (SELECT order_id, review_score FROM reviews LIMIT 99999) r
        ON o.order_id=r.order_id
        WHERE o.delivery_delay_days IS NOT NULL"""
    df = pd.read_sql(q, conn)
    
    # Bucket delays
    bins = [-999, -7, 0, 7, 14, 30, 999]
    labels = ["7+ early", "On time (early)", "1-7 days late", "8-14 days late", "15-30 days late", "30+ days late"]
    df["delay_bucket"] = pd.cut(df["delivery_delay_days"], bins=bins, labels=labels)
    
    summary = df.groupby("delay_bucket", observed=True).agg(
        orders=("order_id", "count"),
        avg_delay=("delivery_delay_days", "mean"),
        avg_review=("review_score", lambda x: x[x>0].mean() if (x>0).any() else 0),
        total_paid=("payment_total", "sum")
    ).reset_index()
    
    print(f"  Delivered orders with delay data: {len(df):,}")
    print(f"\n  {'Delay Bucket':<22} {'Orders':>8} {'Avg Delay':>10} {'Avg Review':>11} {'Value':>15}")
    print(f"  {'─'*66}")
    for _, r in summary.iterrows():
        print(f"  {str(r['delay_bucket']):<22} {r['orders']:>8,} {r['avg_delay']:>9.1f}d {r['avg_review']:>10.1f}★ {CURRENCY_SYMBOL}{r['total_paid']:>12,.0f}")
    
    summary.to_sql("delivery_delay_analysis", conn, if_exists="replace", index=False)
    return summary

def main():
    print("="*60+"\n  ADVANCED ANALYSIS ENGINE (v2 — Optimized)\n"+"="*60)
    conn = get_conn()
    time_series_anomalies(conn)
    cohort_analysis(conn)
    product_segmentation(conn)
    payment_method_analysis(conn)
    high_value_anomalies(conn)
    seller_analysis(conn)
    delivery_delay_analysis(conn)
    conn.close()
    print(f"\n{'='*60}\n[✓] Advanced analysis complete!\n{'='*60}")

if __name__ == "__main__":
    main()

