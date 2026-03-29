# Power BI Dashboard Structure & DAX Measures
# Project: Brokerage Client Revenue & Churn Analysis
# Author: Suyash Thakuri

# ============================================================
# DATA MODEL (Star Schema)
# ============================================================
#
#  FACT TABLE:
#    fact_transactions  (trade_id, client_id, trade_date, product,
#                        direction, trade_value, brokerage_fee,
#                        aum_at_trade, account_tier, month, quarter)
#
#  DIMENSION TABLES:
#    dim_clients   (client_id, client_name, account_tier,
#                   suburb, state, products_held, product_count,
#                   onboard_date, churn_risk_actual)
#
#    dim_date      (date, year, month_num, month_name,
#                   quarter, day_of_week, is_weekday)
#
#  RELATIONSHIPS:
#    fact_transactions[client_id]  → dim_clients[client_id]   (Many-to-One)
#    fact_transactions[trade_date] → dim_date[date]            (Many-to-One)
#
# ============================================================
# HOW TO LOAD DATA IN POWER BI
# ============================================================
# 1. Open Power BI Desktop
# 2. Home → Get Data → Text/CSV
# 3. Load clients.csv and transactions.csv
# 4. In Power Query:
#    - transactions: set trade_date to Date type
#    - clients: set onboard_date to Date type
# 5. Create relationship: transactions[client_id] → clients[client_id]
# 6. Create dim_date using the DAX table below
# ============================================================


# ============================================================
# DAX — CALCULATED TABLES
# ============================================================

# Date dimension table
# Paste into: Modelling → New Table
"""
dim_date =
ADDCOLUMNS(
    CALENDAR(DATE(2023,1,1), DATE(2024,12,31)),
    "Year",          YEAR([Date]),
    "Month_Num",     MONTH([Date]),
    "Month_Name",    FORMAT([Date], "MMM YYYY"),
    "Quarter",       "Q" & QUARTER([Date]) & " " & YEAR([Date]),
    "Day_of_Week",   WEEKDAY([Date], 2),
    "Is_Weekday",    IF(WEEKDAY([Date], 2) <= 5, "Weekday", "Weekend")
)
"""

# ============================================================
# DAX — MEASURES (paste into the fact_transactions table)
# ============================================================

# ── REVENUE MEASURES ──────────────────────────────────────

"""
Total Revenue =
ROUND(SUM(fact_transactions[brokerage_fee]), 2)
"""

"""
Total Trades =
COUNTROWS(fact_transactions)
"""

"""
Active Clients =
DISTINCTCOUNT(fact_transactions[client_id])
"""

"""
Avg Revenue Per Client =
DIVIDE([Total Revenue], [Active Clients], 0)
"""

"""
Avg Fee Per Trade =
DIVIDE([Total Revenue], [Total Trades], 0)
"""

"""
Revenue MoM Growth % =
VAR CurrentMonth = [Total Revenue]
VAR PriorMonth =
    CALCULATE(
        [Total Revenue],
        DATEADD(dim_date[Date], -1, MONTH)
    )
RETURN
    DIVIDE(CurrentMonth - PriorMonth, PriorMonth, 0)
"""

"""
Revenue YoY Growth % =
VAR CurrentYear = [Total Revenue]
VAR PriorYear =
    CALCULATE(
        [Total Revenue],
        DATEADD(dim_date[Date], -1, YEAR)
    )
RETURN
    DIVIDE(CurrentYear - PriorYear, PriorYear, 0)
"""

"""
Revenue Last 90 Days =
CALCULATE(
    [Total Revenue],
    DATESINPERIOD(dim_date[Date], MAX(dim_date[Date]), -90, DAY)
)
"""

"""
Revenue Prior 90 Days =
CALCULATE(
    [Total Revenue],
    DATESINPERIOD(dim_date[Date],
        MAX(dim_date[Date]) - 90, -90, DAY)
)
"""

"""
Revenue Trend % =
DIVIDE(
    [Revenue Last 90 Days] - [Revenue Prior 90 Days],
    [Revenue Prior 90 Days],
    0
)
"""

# ── PARETO / CONCENTRATION MEASURES ──────────────────────

"""
Top 20% Clients Revenue =
VAR Top20Count =
    ROUND(DISTINCTCOUNT(fact_transactions[client_id]) * 0.2, 0)
VAR TopClients =
    TOPN(
        Top20Count,
        SUMMARIZE(fact_transactions, dim_clients[client_id]),
        [Total Revenue]
    )
RETURN
    CALCULATE([Total Revenue], KEEPFILTERS(TopClients))
"""

"""
Revenue Concentration % =
DIVIDE([Top 20% Clients Revenue], [Total Revenue], 0)
"""

# ── CHURN RISK MEASURES ───────────────────────────────────

"""
Days Since Last Trade =
VAR LastTrade =
    MAX(fact_transactions[trade_date])
VAR Today = DATE(2024, 12, 31)
RETURN
    DATEDIFF(LastTrade, Today, DAY)
"""

"""
At-Risk Clients Count =
CALCULATE(
    [Active Clients],
    FILTER(
        SUMMARIZE(
            fact_transactions,
            dim_clients[client_id],
            "Days_Inactive", [Days Since Last Trade]
        ),
        [Days_Inactive] > 60
    )
)
"""

"""
High Value At-Risk Revenue =
CALCULATE(
    [Total Revenue],
    FILTER(
        SUMMARIZE(
            fact_transactions,
            dim_clients[client_id],
            "Days_Inactive",   [Days Since Last Trade],
            "Client_Revenue",  [Total Revenue]
        ),
        [Days_Inactive] > 60 &&
        [Client_Revenue] > PERCENTILE.INC(
            SUMMARIZE(fact_transactions,
                dim_clients[client_id],
                "Rev", [Total Revenue]),
            [Rev], 0.75)
    )
)
"""

# ── KPI CARD FORMATTING ───────────────────────────────────

"""
Revenue Display =
"A$" & FORMAT([Total Revenue] / 1000, "0.0") & "K"
"""

"""
MoM Arrow =
VAR Growth = [Revenue MoM Growth %]
RETURN
    IF(Growth > 0, "▲ " & FORMAT(Growth, "0.0%"),
    IF(Growth < 0, "▼ " & FORMAT(ABS(Growth), "0.0%"),
    "— 0.0%"))
"""


# ============================================================
# DASHBOARD LAYOUT — 4 PAGES
# ============================================================

"""
PAGE 1: EXECUTIVE SUMMARY
─────────────────────────
Top row (KPI cards):
  • Total Revenue (A$)
  • Active Clients
  • Avg Revenue Per Client
  • At-Risk Clients Count

Main visual (centre):
  • Stacked area chart: Monthly Revenue by Account Tier (24 months)

Bottom row:
  • Donut: Revenue share by Account Tier
  • Bar chart: Top 10 clients by revenue
  • KPI: Revenue MoM Growth % with arrow indicator


PAGE 2: CLIENT SEGMENTS
────────────────────────
Left panel:
  • Matrix: Client count and revenue by Account Tier × Product Count
  • Scatter: Revenue vs Days Inactive (size = AUM, colour = Tier)

Right panel:
  • Bar: Revenue by Account Tier with YoY comparison
  • Slicer: Account Tier
  • Table: Top 20 clients with revenue rank and % share


PAGE 3: REVENUE ANALYSIS
──────────────────────────
Top:
  • Line chart: Revenue trend with 3-month rolling average
  • Cards: Revenue Last 90 Days | Prior 90 Days | Trend %

Middle:
  • Clustered bar: Revenue by product × tier
  • Donut: Product revenue share

Bottom:
  • Table: Monthly revenue by tier with MoM growth


PAGE 4: AT-RISK CLIENTS
────────────────────────
Top (alert cards):
  • High-risk clients count
  • Revenue at risk (A$)
  • Clients inactive 60+ days

Main visual:
  • Conditional formatting table:
    Columns: Client Name | Tier | Total Revenue | Days Inactive
             | Rev Trend % | Risk Band | Recommended Action
    Formatting: Red rows = High Risk, Amber = Medium Risk

Bottom:
  • Bar: At-risk revenue by account tier
  • Slicer: Risk Band filter
  • Slicer: Days Inactive threshold (30 / 60 / 90+)
"""


# ============================================================
# CONDITIONAL FORMATTING RULES
# ============================================================

"""
Days Inactive colour scale:
  0–30 days   → Green  (#1a6b4a)
  31–60 days  → Amber  (#e07b39)
  60+ days    → Red    (#c0392b)

Revenue Trend % colour:
  Positive    → Green  (#1a6b4a)
  -1 to -25%  → Amber  (#e07b39)
  < -25%      → Red    (#c0392b)

Risk Band:
  Low Risk    → Green
  Medium Risk → Amber
  High Risk   → Red
"""
