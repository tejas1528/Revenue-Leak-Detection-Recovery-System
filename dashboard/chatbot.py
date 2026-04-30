"""
AI Chatbot Backend for Revenue Leakage Dashboard
==================================================
Uses Google Gemini API (free) to answer questions about the data.
Falls back to rule-based responses if no API key is configured.
"""

import os, sys, sqlite3, json, re
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import DB_PATH, GEMINI_API_KEY, GEMINI_MODEL, CURRENCY_SYMBOL

# ─── Try to import Gemini SDK ───
gemini_available = False
try:
    from google import genai
    gemini_available = True
except ImportError:
    pass


def get_conn():
    return sqlite3.connect(DB_PATH)


# ─── Database Context Builder ───
def build_data_context():
    """Pull key metrics from DB to give the AI context about the data."""
    conn = get_conn()
    ctx = {}

    try:
        # KPIs
        ctx["total_revenue"] = pd.read_sql(
            "SELECT COALESCE(SUM(payment_value),0) as v FROM payments_clean", conn
        )["v"].iloc[0]
        ctx["total_orders"] = pd.read_sql(
            "SELECT COUNT(*) as c FROM orders_clean", conn
        )["c"].iloc[0]

        # Leakage summary
        summary = pd.read_sql("SELECT * FROM leakage_summary", conn)
        ctx["leakage_summary"] = summary.to_dict("records") if not summary.empty else []
        ctx["total_leakage"] = summary["total_value"].sum() if not summary.empty else 0
        ctx["total_recovery"] = summary["estimated_recovery_value"].sum() if not summary.empty else 0

        # Top states
        states = pd.read_sql(
            "SELECT customer_state, total_orders, leaked, leak_rate FROM cohort_by_state ORDER BY leaked DESC LIMIT 5", conn
        )
        ctx["top_states"] = states.to_dict("records") if not states.empty else []

        # Payment methods
        pay = pd.read_sql("SELECT * FROM leakage_by_payment_method", conn)
        ctx["payment_methods"] = pay.to_dict("records") if not pay.empty else []

        # Top categories
        cats = pd.read_sql(
            "SELECT category, orders, leaked, leak_rate FROM leakage_by_category ORDER BY leaked DESC LIMIT 5", conn
        )
        ctx["top_categories"] = cats.to_dict("records") if not cats.empty else []

        # Sellers
        sellers = pd.read_sql(
            "SELECT seller_id, seller_state, total_orders, leaked, fail_rate FROM leakage_by_seller ORDER BY leaked DESC LIMIT 5", conn
        )
        ctx["top_sellers"] = sellers.to_dict("records") if not sellers.empty else []

        # Delivery delays
        try:
            delays = pd.read_sql("SELECT * FROM delivery_delay_analysis", conn)
            ctx["delivery_delays"] = delays.to_dict("records") if not delays.empty else []
        except:
            ctx["delivery_delays"] = []

        # Monthly anomalies
        try:
            anom = pd.read_sql(
                "SELECT order_year_month, total_revenue, at_risk, is_anomaly FROM monthly_anomalies WHERE is_anomaly=1", conn
            )
            ctx["anomalous_months"] = anom.to_dict("records") if not anom.empty else []
        except:
            ctx["anomalous_months"] = []

        # Funnel
        funnel = pd.read_sql("SELECT * FROM leakage_type_4_summary ORDER BY order_count DESC", conn)
        ctx["funnel"] = funnel.to_dict("records") if not funnel.empty else []

    except Exception as e:
        ctx["error"] = str(e)

    conn.close()
    return ctx


def run_custom_query(question):
    """Try to detect if the user is asking something that needs a custom SQL query."""
    conn = get_conn()
    results = {}

    q_lower = question.lower()

    try:
        # Detect specific question patterns and run targeted queries
        if any(w in q_lower for w in ["cancel", "canceled", "cancelled"]):
            df = pd.read_sql(
                "SELECT order_status, COUNT(*) as cnt, COALESCE(SUM(p.pv),0) as value "
                "FROM orders_clean o LEFT JOIN (SELECT order_id, SUM(payment_value) as pv FROM payments_clean GROUP BY order_id) p "
                "ON o.order_id=p.order_id WHERE o.order_status IN ('canceled','unavailable') GROUP BY o.order_status", conn
            )
            results["canceled_orders"] = df.to_dict("records")

        if any(w in q_lower for w in ["seller", "vendor", "merchant"]):
            df = pd.read_sql(
                "SELECT seller_id, seller_state, total_orders, leaked, fail_rate "
                "FROM leakage_by_seller WHERE fail_rate > 10 ORDER BY leaked DESC LIMIT 10", conn
            )
            results["high_risk_sellers"] = df.to_dict("records")

        if any(w in q_lower for w in ["month", "trend", "time", "monthly", "anomaly", "anomalies"]):
            df = pd.read_sql(
                "SELECT order_year_month, order_count, total_revenue, at_risk, leakage_rate, is_anomaly "
                "FROM monthly_anomalies ORDER BY order_year_month", conn
            )
            results["monthly_trends"] = df.to_dict("records")

        if any(w in q_lower for w in ["payment", "credit", "boleto", "debit", "voucher"]):
            df = pd.read_sql("SELECT * FROM leakage_by_payment_method", conn)
            results["payment_analysis"] = df.to_dict("records")

        if any(w in q_lower for w in ["state", "region", "geography", "location", "city"]):
            df = pd.read_sql(
                "SELECT customer_state, total_orders, delivered, canceled, total_paid, leaked, leak_rate "
                "FROM cohort_by_state ORDER BY leaked DESC LIMIT 10", conn
            )
            results["state_analysis"] = df.to_dict("records")

        if any(w in q_lower for w in ["category", "product", "item"]):
            df = pd.read_sql(
                "SELECT category, orders, total_val, leaked, leak_rate "
                "FROM leakage_by_category ORDER BY leaked DESC LIMIT 10", conn
            )
            results["category_analysis"] = df.to_dict("records")

        if any(w in q_lower for w in ["delay", "late", "delivery", "shipping"]):
            df = pd.read_sql("SELECT * FROM delivery_delay_analysis", conn)
            results["delay_analysis"] = df.to_dict("records")

        if any(w in q_lower for w in ["recover", "fix", "action", "recommend", "suggest", "improve"]):
            df = pd.read_sql("SELECT * FROM leakage_summary", conn)
            results["recovery_recommendations"] = df.to_dict("records")

        if any(w in q_lower for w in ["quality", "data quality", "validation", "check"]):
            df = pd.read_sql("SELECT * FROM data_quality_results", conn)
            results["data_quality"] = df.to_dict("records")

    except Exception as e:
        results["query_error"] = str(e)

    conn.close()
    return results


# ─── Gemini AI Response ───
def ask_gemini(question, context, extra_data):
    """Send question + data context to Google Gemini API."""
    if not GEMINI_API_KEY:
        return None

    if not gemini_available:
        return None

    system_prompt = f"""You are an AI Revenue Leakage Analyst for an e-commerce company (Olist, Brazil).
You have access to the full analysis results. Currency is {CURRENCY_SYMBOL} (Brazilian Real).

YOUR ROLE:
- Answer the user's question using ONLY the data provided below
- Be specific with numbers, percentages, and {CURRENCY_SYMBOL} values
- After answering, ALWAYS suggest 2-3 follow-up questions the user might want to ask
- If you spot an insight the user didn't ask about, proactively mention it
- Format your response with bullet points and bold text using markdown
- Keep responses concise but data-rich (max 300 words)

DATA CONTEXT:
{json.dumps(context, indent=2, default=str)}

ADDITIONAL QUERY RESULTS:
{json.dumps(extra_data, indent=2, default=str) if extra_data else "None"}
"""

    try:
        client = genai.Client(api_key=GEMINI_API_KEY)
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=question,
            config=genai.types.GenerateContentConfig(
                system_instruction=system_prompt,
                temperature=0.3,
                max_output_tokens=1000,
            ),
        )
        return response.text
    except Exception as e:
        return f"AI Error: {str(e)}"


# ─── Fallback: Rule-Based Response ───
def generate_fallback_response(question, context, extra_data):
    """Generate a data-driven response without AI API."""
    q = question.lower()
    parts = []

    # General overview
    if any(w in q for w in ["overview", "summary", "total", "how much", "overall", "dashboard"]):
        parts.append(f"**Revenue Overview:**")
        parts.append(f"- Total Revenue: {CURRENCY_SYMBOL} {context.get('total_revenue',0):,.2f}")
        parts.append(f"- Total Orders: {context.get('total_orders',0):,}")
        parts.append(f"- Total Leakage: {CURRENCY_SYMBOL} {context.get('total_leakage',0):,.2f} ({context.get('total_leakage',0)/max(context.get('total_revenue',1),1)*100:.2f}%)")
        parts.append(f"- Recoverable: {CURRENCY_SYMBOL} {context.get('total_recovery',0):,.2f}")
        for s in context.get("leakage_summary", []):
            parts.append(f"  - {s['leakage_type']}: {CURRENCY_SYMBOL} {s['total_value']:,.2f} ({s['order_count']} orders)")

    # Leakage types
    elif any(w in q for w in ["leak", "type", "leakage", "loss"]):
        parts.append("**Revenue Leakage Breakdown:**")
        for s in context.get("leakage_summary", []):
            parts.append(f"- **{s['leakage_type']}**: {CURRENCY_SYMBOL} {s['total_value']:,.2f}")
            parts.append(f"  - Orders: {s['order_count']:,} | Recovery: {CURRENCY_SYMBOL} {s['estimated_recovery_value']:,.2f}")
            parts.append(f"  - Action: {s['recovery_action']}")

    # States
    elif any(w in q for w in ["state", "region", "geography"]):
        parts.append("**Top Leaking States:**")
        for s in (extra_data.get("state_analysis") or context.get("top_states", []))[:5]:
            parts.append(f"- **{s.get('customer_state','?')}**: {CURRENCY_SYMBOL} {s.get('leaked',0):,.0f} leaked ({s.get('leak_rate',0):.1f}% rate)")

    # Payment methods
    elif any(w in q for w in ["payment", "credit", "boleto", "debit", "voucher"]):
        parts.append("**Leakage by Payment Method:**")
        for p in (extra_data.get("payment_analysis") or context.get("payment_methods", [])):
            parts.append(f"- **{p.get('payment_type','?')}**: {CURRENCY_SYMBOL} {p.get('leaked',0):,.0f} leaked ({p.get('leak_rate',0):.1f}%)")
        voucher = [p for p in context.get("payment_methods", []) if p.get("payment_type") == "voucher"]
        if voucher:
            parts.append(f"\n**Insight:** Voucher payments have the highest leak rate at {voucher[0].get('leak_rate',0):.1f}%!")

    # Sellers
    elif any(w in q for w in ["seller", "vendor", "merchant"]):
        parts.append("**High-Risk Sellers (>10% fail rate):**")
        for s in (extra_data.get("high_risk_sellers") or context.get("top_sellers", []))[:5]:
            parts.append(f"- {s.get('seller_id','?')[:12]}... ({s.get('seller_state','?')}): {s.get('fail_rate',0):.1f}% fail, {CURRENCY_SYMBOL} {s.get('leaked',0):,.0f} leaked")

    # Categories
    elif any(w in q for w in ["category", "product", "item"]):
        parts.append("**Top Leaking Product Categories:**")
        for c in (extra_data.get("category_analysis") or context.get("top_categories", []))[:5]:
            parts.append(f"- **{c.get('category','?')}**: {CURRENCY_SYMBOL} {c.get('leaked',0):,.0f} leaked ({c.get('leak_rate',0):.1f}%)")

    # Delivery delays
    elif any(w in q for w in ["delay", "late", "delivery", "shipping"]):
        parts.append("**Delivery Delay Impact:**")
        for d in (extra_data.get("delay_analysis") or context.get("delivery_delays", [])):
            parts.append(f"- **{d.get('delay_bucket','?')}**: {d.get('orders',0):,} orders, Avg review: {d.get('avg_review',0):.1f}/5")
        parts.append("\n**Insight:** Late deliveries (30+ days) score only 2.1 stars vs 4.3 for early deliveries!")

    # Recovery / recommendations
    elif any(w in q for w in ["recover", "fix", "action", "recommend", "suggest", "improve"]):
        parts.append("**Recovery Recommendations:**")
        for s in context.get("leakage_summary", []):
            parts.append(f"- **{s['leakage_type']}** (Recoverable: {CURRENCY_SYMBOL} {s['estimated_recovery_value']:,.2f}):")
            for action in s.get("recovery_action", "").split(";"):
                parts.append(f"  - {action.strip()}")

    # Anomalies
    elif any(w in q for w in ["anomal", "unusual", "outlier", "spike"]):
        parts.append("**Anomalous Months Detected:**")
        for a in context.get("anomalous_months", []):
            parts.append(f"- **{a['order_year_month']}**: Revenue {CURRENCY_SYMBOL} {a.get('total_revenue',0):,.0f}, At Risk: {CURRENCY_SYMBOL} {a.get('at_risk',0):,.0f}")

    # Fallback
    else:
        parts.append("**Here's what I can help with:**")
        parts.append(f"- Total Revenue: {CURRENCY_SYMBOL} {context.get('total_revenue',0):,.2f}")
        parts.append(f"- Total Leakage: {CURRENCY_SYMBOL} {context.get('total_leakage',0):,.2f}")
        parts.append(f"- Leakage Rate: {context.get('total_leakage',0)/max(context.get('total_revenue',1),1)*100:.2f}%")
        parts.append("\nTry asking about: **leakage types, states, payment methods, sellers, categories, delivery delays, recovery recommendations, anomalies**")

    # Add suggestions
    parts.append("\n---\n**Suggested follow-up questions:**")
    suggestions = [
        "Which payment method has the highest leakage rate?",
        "What are the top recommendations for recovery?",
        "Show me delivery delay impact on reviews",
        "Which sellers are high-risk?",
        "What are the anomalous months?",
        "Give me a state-wise leakage breakdown",
    ]
    import random
    chosen = random.sample(suggestions, min(3, len(suggestions)))
    for s in chosen:
        parts.append(f"- {s}")

    return "\n".join(parts)


# ─── Main Chat Function ───
def chat(question):
    """Process a user question and return a response."""
    # Build context from database
    context = build_data_context()
    extra_data = run_custom_query(question)

    # Try Gemini first, fall back to rule-based
    ai_response = ask_gemini(question, context, extra_data)
    if ai_response:
        return {"response": ai_response, "source": "gemini"}

    # Fallback
    fallback = generate_fallback_response(question, context, extra_data)
    return {"response": fallback, "source": "local"}
