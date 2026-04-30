# Revenue Leak Detection & Recovery System

An automated pipeline that identifies, quantifies, and explains revenue leakage in an e-commerce system (Olist Brazilian E-commerce dataset) and recommends recoverable actions.

## 🎯 What It Does

- **Detects 4 types of revenue leakage** from real e-commerce data
- **Quantifies monetary impact** for each leakage type
- **Provides actionable fixes** with estimated recovery amounts
- **Runs as an automated pipeline** — not a one-off analysis
- **Interactive dashboard** with real-time charts

## 📁 Project Structure

```
Revenue Leak Detection & Recovery System/
│
├── config.py                  # Central configuration (paths, thresholds)
├── run_pipeline.py            # ⭐ ONE COMMAND to run everything
├── requirements.txt           # Python dependencies
│
├── datasets/                  # Raw Olist CSV files (already here)
├── data/                      # SQLite database (auto-created)
│
├── scripts/
│   ├── 01_load_data.py        # Load CSVs → SQLite
│   ├── 02_clean_data.py       # Clean, validate, derive columns
│   ├── 03_data_quality.py     # 10 data quality checks
│   ├── 04_leakage_detection.py# Core: 4 leakage types detected
│   ├── 05_advanced_analysis.py# ML anomaly detection, cohorts
│   ├── 06_generate_charts.py  # 7 publication-ready charts
│   └── 07_generate_report.py  # Business decision memo
│
├── sql/
│   ├── data_quality.sql       # Standalone DQ queries
│   └── leak_analysis.sql      # Standalone leakage queries
│
├── notebooks/
│   └── analysis.ipynb         # Interactive Jupyter notebook
│
├── dashboard/
│   └── app.py                 # Flask web dashboard (Plotly)
│
└── reports/                   # Auto-generated outputs
    ├── data_dictionary.csv
    ├── data_quality_report.csv
    ├── leakage_summary.csv
    ├── decision_memo.txt
    └── charts/                # PNG visualizations
```

## 🚀 Quick Start

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Run the Full Pipeline (One Command!)
```bash
python run_pipeline.py
```

This runs all 7 steps automatically:
1. Load data into SQLite
2. Clean & validate data
3. Run data quality checks
4. Detect revenue leakage (4 types)
5. ML anomaly detection & segmentation
6. Generate charts
7. Create decision memo

### 3. View the Dashboard
```bash
python dashboard/app.py
```
Then open http://127.0.0.1:5000 in your browser.

### 4. Explore in Jupyter
```bash
cd notebooks
jupyter notebook analysis.ipynb
```

## 🔍 Leakage Types Detected

| # | Leakage Type | Description |
|---|---|---|
| 1 | Created Not Paid | Orders exist but no payment recorded |
| 2 | Paid Not Delivered | Payment confirmed but never delivered |
| 3 | Payment Mismatch | Order value ≠ payment value |
| 4 | Funnel Drop-off | Orders stuck in processing stages |

## 📊 Outputs

- **`reports/leakage_summary.csv`** — Quantified leakage by type
- **`reports/decision_memo.txt`** — 1-page business report
- **`reports/data_quality_report.csv`** — 10 validation checks
- **`reports/data_dictionary.csv`** — Full schema documentation
- **`reports/charts/`** — 7 PNG visualizations
- **`data/olist.db`** — SQLite database with all analysis tables

## 🛠 Running Individual Steps

You can also run scripts independently:
```bash
python scripts/01_load_data.py        # Just load data
python scripts/04_leakage_detection.py # Just run detection
python scripts/06_generate_charts.py   # Just regenerate charts
```

## ⚙️ Configuration

Edit `config.py` to adjust:
- Payment mismatch tolerance
- Anomaly detection sensitivity
- Currency settings (BRL or INR)
- Dashboard port

## 📦 Tech Stack

- **Database**: SQLite (zero setup)
- **Python**: Pandas, NumPy, Scikit-learn
- **ML**: Isolation Forest, Z-score anomaly detection
- **Visualization**: Matplotlib, Seaborn, Plotly
- **Dashboard**: Flask + Plotly.js
- **Notebook**: Jupyter
