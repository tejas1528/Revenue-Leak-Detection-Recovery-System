"""
Interactive Web Dashboard for Revenue Leakage
==============================================
A Flask-based dashboard with interactive Plotly charts.
Usage: python dashboard/app.py
Then open http://127.0.0.1:5000 in your browser.
"""
import os, sys, sqlite3, json
import pandas as pd
from flask import Flask, render_template_string, request, jsonify

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import DB_PATH, DASHBOARD_HOST, DASHBOARD_PORT, CURRENCY_SYMBOL
from dashboard.chatbot import chat as chatbot_chat

app = Flask(__name__)


def get_conn():
    return sqlite3.connect(DB_PATH)

def safe_query(query):
    try:
        conn = get_conn()
        df = pd.read_sql(query, conn)
        conn.close()
        return df
    except Exception as e:
        print(f"Query error: {e}")
        return pd.DataFrame()

@app.route("/")
def dashboard():
    # Gather all data
    conn = get_conn()
    
    # KPIs
    total_rev = pd.read_sql("SELECT COALESCE(SUM(payment_value),0) as v FROM payments_clean", conn)["v"].iloc[0]
    total_orders = pd.read_sql("SELECT COUNT(*) as c FROM orders_clean", conn)["c"].iloc[0]
    
    summary = pd.read_sql("SELECT * FROM leakage_summary", conn)
    total_leak = summary["total_value"].sum() if not summary.empty else 0
    total_recov = summary["estimated_recovery_value"].sum() if not summary.empty else 0
    leak_pct = total_leak / total_rev * 100 if total_rev > 0 else 0
    
    # Monthly trend
    monthly = pd.read_sql("""SELECT order_year_month as month, 
        COALESCE(SUM(total_revenue),0) as revenue, COALESCE(SUM(at_risk),0) as at_risk,
        COALESCE(SUM(order_count),0) as orders
        FROM monthly_anomalies GROUP BY order_year_month ORDER BY 1""", conn)
    
    # Payment methods
    pay_methods = pd.read_sql("SELECT * FROM leakage_by_payment_method", conn)
    
    # States
    states = pd.read_sql("SELECT * FROM cohort_by_state ORDER BY leaked DESC LIMIT 10", conn)
    
    # Categories
    cats = pd.read_sql("SELECT * FROM leakage_by_category ORDER BY leaked DESC LIMIT 10", conn)
    
    # Funnel
    funnel = pd.read_sql("SELECT * FROM leakage_type_4_summary ORDER BY order_count DESC", conn)
    
    conn.close()
    
    # Convert to JSON for charts
    monthly_json = monthly.to_dict("list") if not monthly.empty else {"month":[],"revenue":[],"at_risk":[],"orders":[]}
    pay_json = pay_methods.to_dict("list") if not pay_methods.empty else {"payment_type":[],"total_paid":[],"leaked":[],"leak_rate":[]}
    states_json = states.to_dict("list") if not states.empty else {"customer_state":[],"leaked":[]}
    cats_json = cats.to_dict("list") if not cats.empty else {"category":[],"leaked":[]}
    funnel_json = funnel.to_dict("list") if not funnel.empty else {"order_status":[],"order_count":[]}
    summary_json = summary.to_dict("records") if not summary.empty else []
    
    return render_template_string(DASHBOARD_HTML,
        currency=CURRENCY_SYMBOL,
        total_rev=f"{total_rev:,.2f}",
        total_orders=f"{total_orders:,}",
        total_leak=f"{total_leak:,.2f}",
        total_recov=f"{total_recov:,.2f}",
        leak_pct=f"{leak_pct:.2f}",
        monthly=json.dumps(monthly_json),
        pay_methods=json.dumps(pay_json),
        states=json.dumps(states_json),
        cats=json.dumps(cats_json),
        funnel=json.dumps(funnel_json),
        summary=json.dumps(summary_json),
    )

@app.route("/api/chat", methods=["POST"])
def api_chat():
    data = request.get_json()
    question = data.get("question", "").strip()
    if not question:
        return jsonify({"response": "Please ask a question.", "source": "error"})
    result = chatbot_chat(question)
    return jsonify(result)

DASHBOARD_HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Revenue Leak Detection Dashboard</title>
    <script src="https://cdn.plot.ly/plotly-2.27.0.min.js"></script>
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap" rel="stylesheet">
    <style>
        * { margin:0; padding:0; box-sizing:border-box; }
        body {
            font-family: 'Inter', sans-serif;
            background: linear-gradient(135deg, #0f0c29 0%, #1a1a2e 50%, #16213e 100%);
            color: #e0e0e0;
            min-height: 100vh;
        }
        .header {
            background: rgba(255,255,255,0.05);
            backdrop-filter: blur(20px);
            border-bottom: 1px solid rgba(255,255,255,0.1);
            padding: 20px 40px;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }
        .header h1 {
            font-size: 22px;
            font-weight: 700;
            background: linear-gradient(90deg, #00d2ff, #7b2ff7);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }
        .header .subtitle { font-size: 13px; color: #888; }
        .container { max-width: 1400px; margin: 0 auto; padding: 30px 20px; }

        /* KPI Cards */
        .kpi-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
            gap: 20px;
            margin-bottom: 30px;
        }
        .kpi-card {
            background: rgba(255,255,255,0.06);
            border: 1px solid rgba(255,255,255,0.1);
            border-radius: 16px;
            padding: 24px;
            backdrop-filter: blur(10px);
            transition: transform 0.2s, box-shadow 0.2s;
        }
        .kpi-card:hover {
            transform: translateY(-4px);
            box-shadow: 0 8px 30px rgba(0,210,255,0.15);
        }
        .kpi-card .label { font-size: 12px; color: #aaa; text-transform: uppercase; letter-spacing: 1px; }
        .kpi-card .value { font-size: 28px; font-weight: 700; margin: 8px 0 4px; }
        .kpi-card.revenue .value { color: #2ecc71; }
        .kpi-card.orders .value { color: #3498db; }
        .kpi-card.leakage .value { color: #e74c3c; }
        .kpi-card.recovery .value { color: #f39c12; }
        .kpi-card.rate .value { color: #e74c3c; }
        .kpi-card .detail { font-size: 11px; color: #777; }

        /* Chart Grid */
        .chart-grid {
            display: grid;
            grid-template-columns: repeat(2, 1fr);
            gap: 20px;
            margin-bottom: 30px;
        }
        .chart-card {
            background: rgba(255,255,255,0.06);
            border: 1px solid rgba(255,255,255,0.1);
            border-radius: 16px;
            padding: 20px;
            backdrop-filter: blur(10px);
        }
        .chart-card.full-width { grid-column: 1 / -1; }
        .chart-card h3 {
            font-size: 15px;
            font-weight: 600;
            margin-bottom: 15px;
            color: #fff;
        }

        /* Summary Table */
        .summary-table {
            width: 100%;
            border-collapse: collapse;
            margin-top: 10px;
        }
        .summary-table th {
            background: rgba(255,255,255,0.1);
            padding: 12px 16px;
            text-align: left;
            font-size: 12px;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            color: #aaa;
        }
        .summary-table td {
            padding: 12px 16px;
            border-bottom: 1px solid rgba(255,255,255,0.06);
            font-size: 14px;
        }
        .summary-table tr:hover { background: rgba(255,255,255,0.04); }

        .badge {
            padding: 4px 10px;
            border-radius: 20px;
            font-size: 11px;
            font-weight: 600;
        }
        .badge-red { background: rgba(231,76,60,0.2); color: #e74c3c; }
        .badge-green { background: rgba(46,204,113,0.2); color: #2ecc71; }
        .badge-yellow { background: rgba(243,156,18,0.2); color: #f39c12; }

        @media (max-width: 768px) {
            .chart-grid { grid-template-columns: 1fr; }
            .kpi-grid { grid-template-columns: repeat(2, 1fr); }
            .chatbot { width: 95vw; right: 2.5vw; }
        }

        /* Chatbot */
        .chat-toggle {
            position: fixed; bottom: 30px; right: 30px; z-index: 1000;
            width: 60px; height: 60px; border-radius: 50%; border: none;
            background: linear-gradient(135deg, #00d2ff, #7b2ff7);
            color: #fff; font-size: 28px; cursor: pointer;
            box-shadow: 0 4px 20px rgba(0,210,255,0.4);
            transition: transform 0.3s, box-shadow 0.3s;
            display: flex; align-items: center; justify-content: center;
        }
        .chat-toggle:hover { transform: scale(1.1); box-shadow: 0 6px 30px rgba(123,47,247,0.5); }
        .chat-toggle.active { background: linear-gradient(135deg, #e74c3c, #c0392b); }

        .chatbot {
            position: fixed; bottom: 100px; right: 30px; z-index: 999;
            width: 420px; max-height: 550px;
            background: rgba(15,12,41,0.97);
            border: 1px solid rgba(255,255,255,0.15);
            border-radius: 20px; display: none; flex-direction: column;
            backdrop-filter: blur(30px);
            box-shadow: 0 10px 40px rgba(0,0,0,0.5);
            overflow: hidden;
            animation: slideUp 0.3s ease;
        }
        @keyframes slideUp { from { opacity:0; transform:translateY(20px); } to { opacity:1; transform:translateY(0); } }
        .chatbot.open { display: flex; }
        .chatbot-header {
            padding: 16px 20px; border-bottom: 1px solid rgba(255,255,255,0.1);
            display: flex; align-items: center; gap: 10px;
        }
        .chatbot-header .dot { width:10px; height:10px; border-radius:50%; background:#2ecc71; animation: pulse 2s infinite; }
        @keyframes pulse { 0%,100%{ opacity:1; } 50%{ opacity:0.4; } }
        .chatbot-header h4 { font-size:14px; color:#fff; margin:0; }
        .chatbot-header .badge-ai { font-size:10px; padding:2px 8px; border-radius:10px; background:rgba(0,210,255,0.2); color:#00d2ff; }

        .chat-messages {
            flex: 1; overflow-y: auto; padding: 16px; min-height: 300px; max-height: 380px;
            scrollbar-width: thin; scrollbar-color: rgba(255,255,255,0.1) transparent;
        }
        .chat-msg { margin-bottom: 14px; max-width: 92%; animation: fadeIn 0.3s ease; }
        @keyframes fadeIn { from { opacity:0; } to { opacity:1; } }
        .chat-msg.user { margin-left: auto; }
        .chat-msg .bubble {
            padding: 10px 14px; border-radius: 14px; font-size: 13px; line-height: 1.5;
        }
        .chat-msg.user .bubble {
            background: linear-gradient(135deg, #7b2ff7, #00d2ff);
            color: #fff; border-bottom-right-radius: 4px;
        }
        .chat-msg.bot .bubble {
            background: rgba(255,255,255,0.08); color: #ddd;
            border-bottom-left-radius: 4px; border: 1px solid rgba(255,255,255,0.06);
        }
        .chat-msg.bot .bubble strong { color: #00d2ff; }
        .chat-msg.bot .bubble hr { border: none; border-top: 1px solid rgba(255,255,255,0.1); margin: 8px 0; }
        .chat-msg .src { font-size: 10px; color: #666; margin-top: 4px; }

        .chat-input-area {
            padding: 12px 16px; border-top: 1px solid rgba(255,255,255,0.1);
            display: flex; gap: 8px;
        }
        .chat-input-area input {
            flex: 1; background: rgba(255,255,255,0.08); border: 1px solid rgba(255,255,255,0.1);
            border-radius: 12px; padding: 10px 14px; color: #fff; font-size: 13px;
            font-family: 'Inter', sans-serif; outline: none;
        }
        .chat-input-area input::placeholder { color: #666; }
        .chat-input-area input:focus { border-color: rgba(0,210,255,0.4); }
        .chat-input-area button {
            background: linear-gradient(135deg, #00d2ff, #7b2ff7); border: none;
            border-radius: 12px; padding: 10px 16px; color: #fff; cursor: pointer;
            font-size: 14px; transition: opacity 0.2s;
        }
        .chat-input-area button:hover { opacity: 0.85; }
        .chat-input-area button:disabled { opacity: 0.4; cursor: not-allowed; }

        .quick-btns { padding: 0 16px 10px; display: flex; gap: 6px; flex-wrap: wrap; }
        .quick-btn {
            background: rgba(255,255,255,0.06); border: 1px solid rgba(255,255,255,0.1);
            border-radius: 20px; padding: 5px 12px; color: #aaa; font-size: 11px;
            cursor: pointer; transition: all 0.2s; font-family: 'Inter', sans-serif;
        }
        .quick-btn:hover { background: rgba(0,210,255,0.15); color: #00d2ff; border-color: rgba(0,210,255,0.3); }
        .typing-indicator { display:inline-block; }
        .typing-indicator span { display:inline-block; width:6px; height:6px; border-radius:50%;
            background:#00d2ff; margin:0 2px; animation:bounce 1.4s infinite ease-in-out; }
        .typing-indicator span:nth-child(2) { animation-delay:0.2s; }
        .typing-indicator span:nth-child(3) { animation-delay:0.4s; }
        @keyframes bounce { 0%,80%,100%{transform:translateY(0)} 40%{transform:translateY(-8px)} }
    </style>
</head>
<body>
    <div class="header">
        <div>
            <h1>⚡ Revenue Leak Detection & Recovery</h1>
            <div class="subtitle">Olist E-Commerce Analysis Dashboard | Real-time Monitoring</div>
        </div>
        <div class="subtitle">Last updated: <span id="timestamp"></span></div>
    </div>

    <div class="container">
        <!-- KPI Cards -->
        <div class="kpi-grid">
            <div class="kpi-card revenue">
                <div class="label">Total Revenue</div>
                <div class="value">{{ currency }} {{ total_rev }}</div>
                <div class="detail">All successful payments</div>
            </div>
            <div class="kpi-card orders">
                <div class="label">Total Orders</div>
                <div class="value">{{ total_orders }}</div>
                <div class="detail">All order records</div>
            </div>
            <div class="kpi-card leakage">
                <div class="label">Total Leakage</div>
                <div class="value">{{ currency }} {{ total_leak }}</div>
                <div class="detail">{{ leak_pct }}% of revenue</div>
            </div>
            <div class="kpi-card recovery">
                <div class="label">Recoverable</div>
                <div class="value">{{ currency }} {{ total_recov }}</div>
                <div class="detail">Estimated recovery</div>
            </div>
            <div class="kpi-card rate">
                <div class="label">Leakage Rate</div>
                <div class="value">{{ leak_pct }}%</div>
                <div class="detail">Revenue at risk</div>
            </div>
        </div>

        <!-- Charts Row 1 -->
        <div class="chart-grid">
            <div class="chart-card full-width">
                <h3>📈 Monthly Revenue Trend with Risk Detection</h3>
                <div id="chart-monthly" style="height:350px"></div>
            </div>
            <div class="chart-card">
                <h3>🍩 Leakage Distribution by Type</h3>
                <div id="chart-pie" style="height:350px"></div>
            </div>
            <div class="chart-card">
                <h3>📊 Order Status Funnel</h3>
                <div id="chart-funnel" style="height:350px"></div>
            </div>
            <div class="chart-card">
                <h3>💳 Leakage by Payment Method</h3>
                <div id="chart-payment" style="height:350px"></div>
            </div>
            <div class="chart-card">
                <h3>🌎 Top 10 States by Leaked Revenue</h3>
                <div id="chart-states" style="height:350px"></div>
            </div>
        </div>

        <!-- Leakage Summary Table -->
        <div class="chart-card full-width" style="margin-bottom:30px">
            <h3>📋 Leakage Summary & Recovery Recommendations</h3>
            <table class="summary-table" id="summary-table">
                <thead>
                    <tr>
                        <th>Leakage Type</th>
                        <th>Orders</th>
                        <th>Value at Risk</th>
                        <th>% Revenue</th>
                        <th>Recovery</th>
                        <th>Action</th>
                    </tr>
                </thead>
                <tbody></tbody>
            </table>
        </div>
    </div>

    <script>
        document.getElementById("timestamp").textContent = new Date().toLocaleString();
        const BG = "rgba(0,0,0,0)";
        const LAYOUT = {paper_bgcolor:BG, plot_bgcolor:BG, font:{color:"#ccc",family:"Inter"},
            margin:{l:50,r:20,t:10,b:50}, xaxis:{gridcolor:"rgba(255,255,255,0.06)"},
            yaxis:{gridcolor:"rgba(255,255,255,0.06)"}};

        // Monthly Revenue
        const m = {{ monthly | safe }};
        Plotly.newPlot("chart-monthly", [
            {x:m.month, y:m.revenue, type:"scatter", mode:"lines+markers", name:"Revenue",
             line:{color:"#00d2ff",width:3}, marker:{size:6}},
            {x:m.month, y:m.at_risk, type:"bar", name:"At Risk", marker:{color:"rgba(231,76,60,0.4)"}}
        ], {...LAYOUT, barmode:"overlay", legend:{font:{size:11}}}, {responsive:true});

        // Pie Chart
        const s = {{ summary | safe }};
        if(s.length > 0) {
            Plotly.newPlot("chart-pie", [{
                values: s.map(r=>r.total_value), labels: s.map(r=>r.leakage_type),
                type:"pie", hole:0.5, textinfo:"percent+label", textfont:{size:11},
                marker:{colors:["#e74c3c","#e67e22","#f1c40f","#3498db"]}
            }], {...LAYOUT, showlegend:false}, {responsive:true});
        }

        // Funnel
        const f = {{ funnel | safe }};
        Plotly.newPlot("chart-funnel", [{
            y:f.order_status, x:f.order_count, type:"bar", orientation:"h",
            marker:{color:f.order_status.map(s=>s==="delivered"?"#2ecc71":"#e74c3c")}
        }], {...LAYOUT, yaxis:{...LAYOUT.yaxis, autorange:"reversed"}}, {responsive:true});

        // Payment Method
        const p = {{ pay_methods | safe }};
        Plotly.newPlot("chart-payment", [
            {x:p.payment_type, y:p.total_paid, name:"Total Paid", type:"bar",
             marker:{color:"rgba(52,152,219,0.7)"}},
            {x:p.payment_type, y:p.leaked, name:"Leaked", type:"bar",
             marker:{color:"rgba(231,76,60,0.7)"}}
        ], {...LAYOUT, barmode:"group", legend:{font:{size:11}}}, {responsive:true});

        // States
        const st = {{ states | safe }};
        Plotly.newPlot("chart-states", [{
            y:st.customer_state, x:st.leaked, type:"bar", orientation:"h",
            marker:{color:"#e74c3c", opacity:0.8}
        }], {...LAYOUT, yaxis:{...LAYOUT.yaxis, autorange:"reversed"}}, {responsive:true});

        // Summary Table
        const tbody = document.querySelector("#summary-table tbody");
        s.forEach(r => {
            const tr = document.createElement("tr");
            tr.innerHTML = `
                <td><span class="badge badge-red">${r.leakage_type}</span></td>
                <td>${r.order_count.toLocaleString()}</td>
                <td>{{ currency }} ${r.total_value.toLocaleString(undefined,{minimumFractionDigits:2})}</td>
                <td>${r.leakage_pct_of_revenue}%</td>
                <td><span class="badge badge-green">{{ currency }} ${r.estimated_recovery_value.toLocaleString(undefined,{minimumFractionDigits:2})}</span></td>
                <td style="font-size:12px;max-width:300px">${r.recovery_action}</td>`;
            tbody.appendChild(tr);
        });
    </script>

    <!-- Chatbot Widget -->
    <button class="chat-toggle" id="chatToggle" title="AI Assistant">&#x1F4AC;</button>
    <div class="chatbot" id="chatbot">
        <div class="chatbot-header">
            <div class="dot"></div>
            <h4>Revenue AI Assistant</h4>
            <span class="badge-ai">Powered by Gemini</span>
        </div>
        <div class="chat-messages" id="chatMessages">
            <div class="chat-msg bot">
                <div class="bubble">
                    <strong>Hello!</strong> I'm your Revenue Leakage AI Assistant.<br>
                    Ask me anything about your data — leakage types, trends, recovery actions, or drill into specific segments.<br>
                    <hr>Try the quick buttons below or type your own question.
                </div>
            </div>
        </div>
        <div class="quick-btns" id="quickBtns">
            <button class="quick-btn" data-q="Give me an overall leakage summary">Overview</button>
            <button class="quick-btn" data-q="Which payment method leaks the most?">Payments</button>
            <button class="quick-btn" data-q="Show me high-risk sellers">Sellers</button>
            <button class="quick-btn" data-q="How do delivery delays affect reviews?">Delays</button>
            <button class="quick-btn" data-q="What are your top recovery recommendations?">Recovery</button>
            <button class="quick-btn" data-q="Which states have the highest leakage?">States</button>
        </div>
        <div class="chat-input-area">
            <input type="text" id="chatInput" placeholder="Ask about revenue leakage..." autocomplete="off">
            <button id="chatSend">&#x27A4;</button>
        </div>
    </div>

    <script>
    // Chatbot Logic
    const toggle = document.getElementById('chatToggle');
    const chatbot = document.getElementById('chatbot');
    const messages = document.getElementById('chatMessages');
    const input = document.getElementById('chatInput');
    const sendBtn = document.getElementById('chatSend');

    toggle.addEventListener('click', () => {
        chatbot.classList.toggle('open');
        toggle.classList.toggle('active');
        if(chatbot.classList.contains('open')) input.focus();
    });

    // Markdown-like formatting
    function formatResponse(text) {
        return text
            .replace(/\\*\\*(.+?)\\*\\*/g, '<strong>$1</strong>')
            .replace(/^- (.+)$/gm, '&bull; $1')
            .replace(/^#{1,3} (.+)$/gm, '<strong>$1</strong>')
            .replace(/---/g, '<hr>')
            .replace(/\\n/g, '<br>');
    }

    function addMessage(text, type, source) {
        const div = document.createElement('div');
        div.className = `chat-msg ${type}`;
        let html = `<div class="bubble">${type==='bot' ? formatResponse(text) : text}</div>`;
        if(source) html += `<div class="src">${source==='gemini' ? 'Gemini AI' : 'Local Analytics'}</div>`;
        div.innerHTML = html;
        messages.appendChild(div);
        messages.scrollTop = messages.scrollHeight;
    }

    function showTyping() {
        const div = document.createElement('div');
        div.className = 'chat-msg bot';
        div.id = 'typing';
        div.innerHTML = '<div class="bubble"><div class="typing-indicator"><span></span><span></span><span></span></div></div>';
        messages.appendChild(div);
        messages.scrollTop = messages.scrollHeight;
    }

    function removeTyping() {
        const el = document.getElementById('typing');
        if(el) el.remove();
    }

    async function sendMessage(question) {
        if(!question.trim()) return;
        addMessage(question, 'user');
        input.value = '';
        sendBtn.disabled = true;
        showTyping();

        try {
            const res = await fetch('/api/chat', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({question})
            });
            const data = await res.json();
            removeTyping();
            addMessage(data.response, 'bot', data.source);
        } catch(err) {
            removeTyping();
            addMessage('Sorry, something went wrong. Please try again.', 'bot');
        }
        sendBtn.disabled = false;
        input.focus();
    }

    sendBtn.addEventListener('click', () => sendMessage(input.value));
    input.addEventListener('keydown', (e) => { if(e.key==='Enter') sendMessage(input.value); });

    document.querySelectorAll('.quick-btn').forEach(btn => {
        btn.addEventListener('click', () => sendMessage(btn.dataset.q));
    });
    </script>

</body>
</html>
"""

if __name__ == "__main__":
    print(f"Starting dashboard at http://{DASHBOARD_HOST}:{DASHBOARD_PORT}")
    print(f"Press Ctrl+C to stop")
    app.run(host=DASHBOARD_HOST, port=DASHBOARD_PORT, debug=True)
