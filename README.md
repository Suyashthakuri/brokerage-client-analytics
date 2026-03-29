# Brokerage Client Revenue & Churn Analysis
### End-to-end client analytics for an ASX retail brokerage — SQL · Python · Power BI

---

## The Business Problem

An ASX retail brokerage manages 500+ active client accounts across equity, ETF, and CFD products. The sales team has no visibility into which clients generate the most revenue, which are showing signs of disengagement, or where to focus retention effort.

**Three questions this analysis answers:**
1. Which 20% of clients generate 80% of brokerage revenue?
2. Which high-value clients are showing churn signals right now?
3. What actions should the sales team take this week?

---

## Key Findings

| Finding | Detail |
|---|---|
| **Revenue concentration** | Top 11% of clients (56 accounts) generate 80% of total revenue |
| **Revenue at risk** | A$344,855 in revenue held by high-risk clients showing disengagement |
| **Immediate action** | 217 clients inactive 60+ days — outreach required before further churn |
| **Cross-sell gap** | Single-product clients represent significant untapped revenue at Premium fee rates |
| **Top product** | ASX Equities drives 29% of brokerage revenue — highest of any product |

---

## Executive Recommendation

> **Protecting the top 56 clients protects 80% of portfolio revenue.**
>
> Recommended actions:
> 1. **This week** — Contact 217 high-risk clients inactive 60+ days before further disengagement accelerates
> 2. **This month** — Cross-sell campaign targeting single-product clients in Premium and Gold tiers
> 3. **Ongoing** — Monthly churn score refresh to catch at-risk clients before they go dark

---

## Dashboard Preview

**4-page Power BI dashboard:**

| Page | Content |
|---|---|
| Executive Summary | Revenue KPIs, monthly trend, top 10 clients, at-risk count |
| Client Segments | Pareto analysis, scatter by revenue vs inactivity, tier breakdown |
| Revenue Analysis | Product mix, monthly revenue by tier, MoM and YoY trends |
| At-Risk Watchlist | Conditional formatting table with recommended sales actions |

---

## Repository Structure

```
brokerage-client-analytics/
│
├── data/
│   ├── clients.csv                 # 500 client records — tier, AUM, products, location
│   └── transactions.csv            # 23,500+ transactions — trade date, product, fees, AUM
│
├── sql/
│   └── analysis_queries.sql        # 5 SQL queries — segmentation, churn, trends, watchlist
│
├── python/
│   └── analysis.py                 # Full analysis — Pareto, churn scoring, product mix
│
├── powerbi/
│   └── powerbi_structure_dax.py    # Dashboard layout + all DAX measures
│
├── outputs/
│   ├── 01_revenue_concentration.png
│   ├── 02_churn_risk.png
│   ├── 03_monthly_revenue.png
│   ├── 04_product_mix.png
│   └── at_risk_watchlist.csv
│
└── README.md
```

---

## SQL Queries Overview

| Query | Business Question | Techniques Used |
|---|---|---|
| `01_client_revenue_segmentation` | Which clients generate 80% of revenue? | CTEs, window functions, RANK(), cumulative sum |
| `02_churn_risk_detection` | Which high-value clients are at risk? | Conditional aggregation, JULIANDAY, CASE scoring |
| `03_monthly_revenue_trend` | Where is revenue growing or declining? | LAG(), rolling averages, time-series partitioning |
| `04_product_mix_adoption` | Which products do high-value clients use? | LIKE pattern matching, adoption rate calculation |
| `05_at_risk_watchlist` | Who should the sales team call this week? | Multi-condition filtering, revenue threshold, LIMIT |

---

## Python Analysis Overview

```python
# Libraries used
pandas      # Data manipulation and aggregation
numpy       # Numerical calculations
matplotlib  # Chart generation
seaborn     # Statistical visualisations
scikit-learn # MinMaxScaler for churn score normalisation
```

**Analysis sections:**
1. Revenue concentration and Pareto analysis
2. Churn risk scoring (inactivity + revenue decline + AUM stability)
3. Monthly revenue trend and seasonality
4. Product mix and cross-sell opportunity
5. High-value at-risk client watchlist

---

## How to Run

```bash
# 1. Clone the repository
git clone https://github.com/Suyashthakuri/brokerage-client-analytics

# 2. Install dependencies
pip install pandas numpy matplotlib seaborn scikit-learn

# 3. Generate dataset (or use existing CSVs in /data)
python generate_data.py

# 4. Run full analysis
python analysis.py

# 5. Load CSVs into Power BI Desktop
# Follow instructions in powerbi_structure_dax.py
```

---

## Skills Demonstrated

| Category | Skills |
|---|---|
| SQL | CTEs, window functions (RANK, LAG, SUM OVER), conditional aggregation, date arithmetic |
| Python | pandas groupby/agg, feature engineering, churn scoring, matplotlib/seaborn visualisation |
| Power BI | Star schema data model, DAX measures, conditional formatting, drill-through, slicers |
| Analytics | Pareto analysis, RFM-style segmentation, churn risk modelling, revenue trend analysis |
| Business | Executive recommendation, sales team prioritisation, revenue protection framing |

---

## Dataset Description

**clients.csv** — 500 synthetic client records

| Column | Description |
|---|---|
| client_id | Unique identifier (CLT0001–CLT0500) |
| client_name | Synthetic Australian name |
| account_tier | Premium / Gold / Silver / Standard |
| suburb, state | Australian location |
| aum | Assets under management (A$) |
| products_held | Pipe-separated product list |
| product_count | Number of products held |
| onboard_date | Account opening date |

**transactions.csv** — 23,500+ synthetic transactions

| Column | Description |
|---|---|
| trade_id | Unique trade identifier |
| client_id | Links to clients.csv |
| trade_date | Date of trade (2023-01-01 to 2024-12-31) |
| product | ASX Equities / US Equities / ETFs / CFDs / Options / Managed Funds |
| direction | BUY or SELL |
| trade_value | Value of trade (A$) |
| brokerage_fee | Fee earned on trade (A$) — minimum A$9.95 |
| aum_at_trade | Client AUM at time of trade |

---

*All data in this repository is entirely synthetic and generated for portfolio demonstration purposes. No real client data was used.*

---

*Part of a broader analytics portfolio — see also:*
- *[ASX General Insurer KPI Dashboard](https://github.com/Suyashthakuri/asx-insurer-kpi-dashboard-)* — Power BI, SQL, DAX
- *[FP&A Budget vs Actual Report](https://github.com/Suyashthakuri/fpa-variance-report)* — Power BI, FP&A modelling
- *[Financial Tools Portfolio](https://github.com/Suyashthakuri/Investment-Banking)* — Excel VBA, DCF, Fixed Income
