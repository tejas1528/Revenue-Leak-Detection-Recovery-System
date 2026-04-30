"""
Step 6: Generate Visualizations (Charts as PNG/HTML)
=====================================================
Creates all charts using matplotlib/seaborn/plotly and saves them.
Usage: python scripts/06_generate_charts.py
"""
import os, sys, sqlite3
import pandas as pd, numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import DB_PATH, REPORTS_DIR, CURRENCY_SYMBOL

CHARTS_DIR = os.path.join(REPORTS_DIR, "charts")

def get_conn():
    if not os.path.exists(DB_PATH):
        print("[✗] DB not found!"); sys.exit(1)
    return sqlite3.connect(DB_PATH)

def setup():
    os.makedirs(CHARTS_DIR, exist_ok=True)
    plt.style.use("seaborn-v0_8-darkgrid")
    plt.rcParams.update({"figure.figsize":(12,6), "font.size":11, "axes.titlesize":14})

def chart_leakage_summary(conn):
    """Pie + Bar chart of leakage by type."""
    df = pd.read_sql("SELECT * FROM leakage_summary", conn)
    if df.empty: return
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 7))
    colors = ["#e74c3c","#e67e22","#f1c40f","#3498db"]
    # Filter out zero-value slices for pie chart
    df_pie = df[df["total_value"] > 0]
    if not df_pie.empty:
        ax1.pie(df_pie["total_value"], labels=df_pie["leakage_type"], autopct="%1.1f%%",
                colors=colors[:len(df_pie)], startangle=140, textprops={"fontsize":10})
    ax1.set_title("Revenue Leakage Distribution by Type")
    # Bar (show all including zero)
    bars = ax2.barh(df["leakage_type"], df["total_value"], color=colors[:len(df)])
    ax2.set_xlabel(f"Leaked Value ({CURRENCY_SYMBOL})")
    ax2.set_title("Revenue Leakage by Type")
    for bar, val in zip(bars, df["total_value"]):
        ax2.text(bar.get_width()+50, bar.get_y()+bar.get_height()/2,
                 f"{CURRENCY_SYMBOL}{val:,.0f}", va="center", fontsize=10)
    plt.tight_layout()
    plt.savefig(os.path.join(CHARTS_DIR, "01_leakage_summary.png"), dpi=150, bbox_inches="tight")
    plt.close()
    print("  [✓] 01_leakage_summary.png")

def chart_monthly_revenue(conn):
    """Monthly revenue trend with anomalies highlighted."""
    try:
        df = pd.read_sql("SELECT * FROM monthly_anomalies ORDER BY order_year_month", conn)
    except: return
    if df.empty: return
    fig, ax = plt.subplots(figsize=(16, 6))
    ax.plot(df["order_year_month"], df["total_revenue"], "b-o", label="Revenue", linewidth=2)
    ax.fill_between(range(len(df)), df["at_risk"], alpha=0.3, color="red", label="At Risk Revenue")
    # Highlight anomalies
    anom = df[df["is_anomaly"]==1]
    if not anom.empty:
        ax.scatter(anom["order_year_month"], anom["total_revenue"], c="red", s=200, zorder=5,
                   marker="X", label="Anomaly", edgecolors="black")
    ax.set_xlabel("Month"); ax.set_ylabel(f"Revenue ({CURRENCY_SYMBOL})")
    ax.set_title("Monthly Revenue Trend with Anomaly Detection")
    ax.legend(); plt.xticks(rotation=45)
    plt.tight_layout()
    plt.savefig(os.path.join(CHARTS_DIR, "02_monthly_revenue.png"), dpi=150, bbox_inches="tight")
    plt.close()
    print("  [✓] 02_monthly_revenue.png")

def chart_state_leakage(conn):
    """Top 10 states by leakage."""
    try:
        df = pd.read_sql("SELECT * FROM cohort_by_state ORDER BY leaked DESC LIMIT 10", conn)
    except: return
    if df.empty: return
    fig, ax = plt.subplots(figsize=(12, 6))
    colors = sns.color_palette("Reds_r", len(df))
    bars = ax.barh(df["customer_state"], df["leaked"], color=colors)
    ax.set_xlabel(f"Leaked Revenue ({CURRENCY_SYMBOL})"); ax.set_title("Top 10 States by Revenue Leakage")
    for bar, val in zip(bars, df["leaked"]):
        ax.text(bar.get_width()+20, bar.get_y()+bar.get_height()/2,
                f"{CURRENCY_SYMBOL}{val:,.0f}", va="center", fontsize=9)
    plt.tight_layout()
    plt.savefig(os.path.join(CHARTS_DIR, "03_state_leakage.png"), dpi=150, bbox_inches="tight")
    plt.close()
    print("  [✓] 03_state_leakage.png")

def chart_payment_method(conn):
    """Payment method leakage comparison."""
    try:
        df = pd.read_sql("SELECT * FROM leakage_by_payment_method", conn)
    except: return
    if df.empty: return
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6))
    colors = ["#2ecc71","#3498db","#9b59b6","#e74c3c","#95a5a6"]
    ax1.bar(df["payment_type"], df["total_paid"], color=colors[:len(df)], alpha=0.7, label="Total Paid")
    ax1.bar(df["payment_type"], df["leaked"], color="red", alpha=0.5, label="Leaked")
    ax1.set_ylabel(f"Value ({CURRENCY_SYMBOL})"); ax1.set_title("Payment Value: Total vs Leaked"); ax1.legend()
    ax2.bar(df["payment_type"], df["leak_rate"], color=colors[:len(df)])
    ax2.set_ylabel("Leakage Rate (%)"); ax2.set_title("Leakage Rate by Payment Method")
    plt.tight_layout()
    plt.savefig(os.path.join(CHARTS_DIR, "04_payment_method.png"), dpi=150, bbox_inches="tight")
    plt.close()
    print("  [✓] 04_payment_method.png")

def chart_category_leakage(conn):
    """Top 10 product categories by leakage."""
    try:
        df = pd.read_sql("SELECT * FROM leakage_by_category ORDER BY leaked DESC LIMIT 10", conn)
    except: return
    if df.empty: return
    fig, ax = plt.subplots(figsize=(14, 6))
    ax.barh(df["category"].str[:25], df["leaked"], color=sns.color_palette("YlOrRd", len(df)))
    ax.set_xlabel(f"Leaked Value ({CURRENCY_SYMBOL})"); ax.set_title("Top 10 Product Categories by Revenue Leakage")
    plt.tight_layout()
    plt.savefig(os.path.join(CHARTS_DIR, "05_category_leakage.png"), dpi=150, bbox_inches="tight")
    plt.close()
    print("  [✓] 05_category_leakage.png")

def chart_order_funnel(conn):
    """Order status funnel."""
    try:
        df = pd.read_sql("SELECT * FROM leakage_type_4_summary ORDER BY order_count DESC", conn)
    except: return
    if df.empty: return
    fig, ax = plt.subplots(figsize=(10, 6))
    colors = ["#2ecc71" if s=="delivered" else "#e74c3c" for s in df["order_status"]]
    ax.barh(df["order_status"], df["order_count"], color=colors)
    ax.set_xlabel("Order Count"); ax.set_title("Order Status Distribution (Funnel)")
    for i, (cnt, val) in enumerate(zip(df["order_count"], df["item_total"])):
        ax.text(cnt+50, i, f"{cnt:,} orders ({CURRENCY_SYMBOL}{val:,.0f})", va="center", fontsize=9)
    plt.tight_layout()
    plt.savefig(os.path.join(CHARTS_DIR, "06_order_funnel.png"), dpi=150, bbox_inches="tight")
    plt.close()
    print("  [✓] 06_order_funnel.png")

def chart_recovery_potential(conn):
    """Recovery potential by leakage type."""
    try:
        df = pd.read_sql("SELECT * FROM leakage_summary", conn)
    except: return
    if df.empty: return
    fig, ax = plt.subplots(figsize=(12, 6))
    x = range(len(df))
    w = 0.35
    ax.bar([i-w/2 for i in x], df["total_value"], w, label="Total Leakage", color="#e74c3c", alpha=0.8)
    ax.bar([i+w/2 for i in x], df["estimated_recovery_value"], w, label="Recoverable", color="#2ecc71", alpha=0.8)
    ax.set_xticks(list(x)); ax.set_xticklabels(df["leakage_type"], rotation=15, ha="right")
    ax.set_ylabel(f"Value ({CURRENCY_SYMBOL})"); ax.set_title("Leakage vs Recovery Potential")
    ax.legend()
    plt.tight_layout()
    plt.savefig(os.path.join(CHARTS_DIR, "07_recovery_potential.png"), dpi=150, bbox_inches="tight")
    plt.close()
    print("  [✓] 07_recovery_potential.png")

def chart_seller_leakage(conn):
    """Top 10 sellers by leaked value."""
    try:
        df = pd.read_sql("SELECT * FROM leakage_by_seller ORDER BY leaked DESC LIMIT 10", conn)
    except: return
    if df.empty: return
    fig, ax = plt.subplots(figsize=(14, 6))
    labels = [f"{sid[:8]}..({st})" for sid, st in zip(df["seller_id"], df["seller_state"])]
    ax.barh(labels, df["leaked"], color=sns.color_palette("OrRd_r", len(df)))
    ax.set_xlabel(f"Leaked Value ({CURRENCY_SYMBOL})"); ax.set_title("Top 10 Sellers by Revenue Leakage")
    for bar, rate in zip(ax.patches, df["fail_rate"]):
        ax.text(bar.get_width()+20, bar.get_y()+bar.get_height()/2,
                f"{rate:.1f}% fail", va="center", fontsize=9, color="#e74c3c")
    plt.tight_layout()
    plt.savefig(os.path.join(CHARTS_DIR, "08_seller_leakage.png"), dpi=150, bbox_inches="tight")
    plt.close()
    print("  [✓] 08_seller_leakage.png")

def chart_delivery_delays(conn):
    """Delivery delay distribution and impact."""
    try:
        df = pd.read_sql("SELECT * FROM delivery_delay_analysis", conn)
    except: return
    if df.empty: return
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6))
    colors = ["#2ecc71","#27ae60","#f39c12","#e67e22","#e74c3c","#c0392b"]
    ax1.bar(df["delay_bucket"].astype(str), df["orders"], color=colors[:len(df)])
    ax1.set_xlabel("Delay Bucket"); ax1.set_ylabel("Orders")
    ax1.set_title("Order Distribution by Delivery Delay")
    plt.setp(ax1.xaxis.get_majorticklabels(), rotation=30, ha="right")
    ax2.bar(df["delay_bucket"].astype(str), df["avg_review"], color=colors[:len(df)])
    ax2.set_xlabel("Delay Bucket"); ax2.set_ylabel("Avg Review Score")
    ax2.set_title("Customer Satisfaction vs Delivery Delay")
    ax2.set_ylim(0, 5.5)
    plt.setp(ax2.xaxis.get_majorticklabels(), rotation=30, ha="right")
    plt.tight_layout()
    plt.savefig(os.path.join(CHARTS_DIR, "09_delivery_delays.png"), dpi=150, bbox_inches="tight")
    plt.close()
    print("  [✓] 09_delivery_delays.png")

def main():
    print("="*60+"\n  CHART GENERATION (v2 — Optimized)\n"+"="*60)
    setup()
    conn = get_conn()
    chart_leakage_summary(conn)
    chart_monthly_revenue(conn)
    chart_state_leakage(conn)
    chart_payment_method(conn)
    chart_category_leakage(conn)
    chart_order_funnel(conn)
    chart_recovery_potential(conn)
    chart_seller_leakage(conn)
    chart_delivery_delays(conn)
    conn.close()
    print(f"\n[✓] All charts saved to: {CHARTS_DIR}")

if __name__ == "__main__":
    main()

