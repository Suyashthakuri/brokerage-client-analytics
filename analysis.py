"""
============================================================
Brokerage Client Revenue & Churn Analysis
ASX Retail Brokerage — Client Analytics Project
Author: Suyash Thakuri
Tools:  Python (pandas, numpy, matplotlib, seaborn, scikit-learn)
============================================================
"""

# ── IMPORTS ─────────────────────────────────────────────
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import seaborn as sns
from sklearn.preprocessing import MinMaxScaler
import warnings
import os

warnings.filterwarnings("ignore")
os.makedirs("outputs", exist_ok=True)

# ── STYLE ────────────────────────────────────────────────
ACCENT   = "#1a6b4a"
ACCENT2  = "#2d9b6e"
WARNING  = "#e07b39"
DANGER   = "#c0392b"
NEUTRAL  = "#6b7a8d"
BG       = "#fafbfc"

plt.rcParams.update({
    "figure.facecolor":  BG,
    "axes.facecolor":    BG,
    "axes.spines.top":   False,
    "axes.spines.right": False,
    "font.family":       "sans-serif",
    "axes.titlesize":    13,
    "axes.titleweight":  "bold",
    "axes.labelsize":    11,
    "xtick.labelsize":   10,
    "ytick.labelsize":   10,
})

# ── LOAD DATA ────────────────────────────────────────────
print("=" * 60)
print("BROKERAGE CLIENT REVENUE & CHURN ANALYSIS")
print("=" * 60)

clients = pd.read_csv("clients.csv", parse_dates=["onboard_date"])
tx      = pd.read_csv("transactions.csv", parse_dates=["trade_date"])

tx["month_dt"] = pd.to_datetime(tx["month"])

print(f"\nDataset loaded:")
print(f"  Clients:      {len(clients):,}")
print(f"  Transactions: {len(tx):,}")
print(f"  Date range:   {tx.trade_date.min().date()} → {tx.trade_date.max().date()}")
print(f"  Total revenue: A${tx.brokerage_fee.sum():,.0f}")

# ── SECTION 1: REVENUE CONCENTRATION (PARETO) ────────────
print("\n" + "=" * 60)
print("SECTION 1: REVENUE CONCENTRATION")
print("=" * 60)

client_rev = (
    tx.groupby("client_id")
    .agg(
        total_revenue  = ("brokerage_fee", "sum"),
        total_trades   = ("trade_id", "count"),
        last_trade     = ("trade_date", "max"),
        active_months  = ("month", "nunique"),
    )
    .reset_index()
    .merge(clients[["client_id","client_name","account_tier",
                     "product_count","churn_risk_actual"]], on="client_id")
    .sort_values("total_revenue", ascending=False)
    .reset_index(drop=True)
)

client_rev["revenue_rank"]       = client_rev.index + 1
client_rev["revenue_share_pct"]  = client_rev["total_revenue"] / client_rev["total_revenue"].sum() * 100
client_rev["cumulative_pct"]     = client_rev["revenue_share_pct"].cumsum()

# Find the 80% threshold
top80_mask = client_rev["cumulative_pct"] <= 80
n_top80    = top80_mask.sum()
rev_top80  = client_rev.loc[top80_mask, "total_revenue"].sum()

print(f"\nPareto Analysis:")
print(f"  Top {n_top80} clients ({n_top80/len(client_rev)*100:.0f}%) generate "
      f"A${rev_top80:,.0f} ({rev_top80/client_rev.total_revenue.sum()*100:.0f}% of total revenue)")
print(f"  Bottom {len(client_rev)-n_top80} clients generate "
      f"A${client_rev.loc[~top80_mask,'total_revenue'].sum():,.0f}")

# Pareto chart
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5))
fig.suptitle("Revenue Concentration Analysis", fontsize=14, fontweight="bold", y=1.02)

# Left: cumulative revenue curve
ax1.plot(client_rev["revenue_rank"], client_rev["cumulative_pct"],
         color=ACCENT, linewidth=2.5)
ax1.axhline(80, color=WARNING, linestyle="--", alpha=0.8, linewidth=1.5, label="80% threshold")
ax1.axvline(n_top80, color=DANGER, linestyle="--", alpha=0.8, linewidth=1.5,
            label=f"Top {n_top80} clients")
ax1.fill_between(client_rev["revenue_rank"][:n_top80],
                 client_rev["cumulative_pct"][:n_top80],
                 alpha=0.12, color=ACCENT)
ax1.set_xlabel("Number of Clients (ranked by revenue)")
ax1.set_ylabel("Cumulative Revenue %")
ax1.set_title("Pareto Curve — Revenue Concentration")
ax1.legend(fontsize=9)
ax1.yaxis.set_major_formatter(mticker.PercentFormatter())

# Right: revenue by tier
tier_rev = client_rev.groupby("account_tier")["total_revenue"].sum().sort_values(ascending=True)
colours  = [ACCENT if t == "Premium" else ACCENT2 if t == "Gold"
            else NEUTRAL if t == "Silver" else "#c8d8e8" for t in tier_rev.index]
bars = ax2.barh(tier_rev.index, tier_rev.values, color=colours, edgecolor="none", height=0.55)
ax2.set_xlabel("Total Brokerage Revenue (A$)")
ax2.set_title("Revenue by Account Tier")
ax2.xaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"${x:,.0f}"))
for bar, val in zip(bars, tier_rev.values):
    ax2.text(val + 500, bar.get_y() + bar.get_height()/2,
             f"A${val:,.0f}", va="center", fontsize=9)

plt.tight_layout()
plt.savefig("outputs/01_revenue_concentration.png", dpi=150, bbox_inches="tight")
plt.close()
print("\n  Chart saved: outputs/01_revenue_concentration.png")

# ── SECTION 2: CHURN RISK SCORING ────────────────────────
print("\n" + "=" * 60)
print("SECTION 2: CHURN RISK SCORING")
print("=" * 60)

ref_date = pd.Timestamp("2024-12-31")

# Build churn features
churn_features = tx.groupby("client_id").agg(
    last_trade_date  = ("trade_date",    "max"),
    total_revenue    = ("brokerage_fee", "sum"),
    total_trades     = ("trade_id",      "count"),
    avg_aum          = ("aum_at_trade",  "mean"),
).reset_index()

# Days inactive
churn_features["days_inactive"] = (
    ref_date - churn_features["last_trade_date"]
).dt.days

# Revenue trend: last 90 days vs prior 90 days
last_90  = tx[tx["trade_date"] >= ref_date - pd.Timedelta(days=90)]
prior_90 = tx[(tx["trade_date"] >= ref_date - pd.Timedelta(days=180)) &
              (tx["trade_date"] <  ref_date - pd.Timedelta(days=90))]

rev_last  = last_90.groupby("client_id")["brokerage_fee"].sum().rename("rev_last_90d")
rev_prior = prior_90.groupby("client_id")["brokerage_fee"].sum().rename("rev_prior_90d")

churn_features = (churn_features
    .merge(rev_last,  on="client_id", how="left")
    .merge(rev_prior, on="client_id", how="left")
    .fillna({"rev_last_90d": 0, "rev_prior_90d": 0})
)

churn_features["rev_trend_pct"] = np.where(
    churn_features["rev_prior_90d"] > 0,
    (churn_features["rev_last_90d"] - churn_features["rev_prior_90d"])
    / churn_features["rev_prior_90d"] * 100,
    -100
)

# Churn risk score (0-100)
scaler = MinMaxScaler(feature_range=(0, 40))
churn_features["score_inactivity"] = scaler.fit_transform(
    churn_features[["days_inactive"]].clip(0, 180)
)

churn_features["score_rev_decline"] = np.where(
    churn_features["rev_trend_pct"] < -50, 35,
    np.where(churn_features["rev_trend_pct"] < -25, 20,
    np.where(churn_features["rev_trend_pct"] < 0,   10, 0))
)

# AUM stability (clients with lower avg AUM relative to their tier get extra risk)
churn_features["score_aum"] = np.where(
    churn_features["avg_aum"] < churn_features["avg_aum"].quantile(0.25), 25,
    np.where(churn_features["avg_aum"] < churn_features["avg_aum"].quantile(0.50), 12, 0)
)

churn_features["churn_score"] = (
    churn_features["score_inactivity"] +
    churn_features["score_rev_decline"] +
    churn_features["score_aum"]
).clip(0, 100).round(1)

churn_features["risk_band"] = pd.cut(
    churn_features["churn_score"],
    bins  = [0, 30, 60, 100],
    labels= ["Low Risk", "Medium Risk", "High Risk"]
)

# Merge with client data
churn_full = churn_features.merge(
    clients[["client_id","client_name","account_tier","churn_risk_actual"]], on="client_id"
)

# Summary
print(f"\nChurn Risk Distribution:")
print(churn_full["risk_band"].value_counts())

high_risk_rev = churn_full[churn_full["risk_band"] == "High Risk"]["total_revenue"].sum()
print(f"\nRevenue at risk (High Risk clients): A${high_risk_rev:,.0f}")
print(f"High Risk clients: {(churn_full['risk_band']=='High Risk').sum()}")

# Churn score distribution chart
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5))
fig.suptitle("Churn Risk Analysis", fontsize=14, fontweight="bold")

# Score distribution
ax1.hist(churn_full["churn_score"], bins=30, color=ACCENT, edgecolor="white",
         linewidth=0.5, alpha=0.85)
ax1.axvline(30, color=WARNING, linestyle="--", linewidth=1.5, label="Low/Medium boundary")
ax1.axvline(60, color=DANGER,  linestyle="--", linewidth=1.5, label="Medium/High boundary")
ax1.set_xlabel("Churn Risk Score (0–100)")
ax1.set_ylabel("Number of Clients")
ax1.set_title("Churn Score Distribution")
ax1.legend(fontsize=9)

# Revenue at risk by band
risk_rev = churn_full.groupby("risk_band", observed=True)["total_revenue"].sum()
colours  = [ACCENT, WARNING, DANGER]
bars = ax2.bar(risk_rev.index, risk_rev.values, color=colours, edgecolor="none", width=0.5)
ax2.set_ylabel("Total Revenue (A$)")
ax2.set_title("Revenue at Risk by Churn Band")
ax2.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"${x:,.0f}"))
for bar, val in zip(bars, risk_rev.values):
    ax2.text(bar.get_x() + bar.get_width()/2, val + 1000,
             f"A${val:,.0f}", ha="center", fontsize=9, fontweight="bold")

plt.tight_layout()
plt.savefig("outputs/02_churn_risk.png", dpi=150, bbox_inches="tight")
plt.close()
print("\n  Chart saved: outputs/02_churn_risk.png")

# ── SECTION 3: MONTHLY REVENUE TREND ─────────────────────
print("\n" + "=" * 60)
print("SECTION 3: MONTHLY REVENUE TREND")
print("=" * 60)

monthly = (
    tx.groupby(["month_dt","account_tier"])
    .agg(revenue=("brokerage_fee","sum"), trades=("trade_id","count"))
    .reset_index()
)

total_monthly = tx.groupby("month_dt")["brokerage_fee"].sum().reset_index()
total_monthly.columns = ["month_dt", "total_revenue"]

peak_month = total_monthly.loc[total_monthly["total_revenue"].idxmax()]
print(f"\n  Peak revenue month: {peak_month['month_dt'].strftime('%B %Y')} "
      f"— A${peak_month['total_revenue']:,.0f}")

fig, ax = plt.subplots(figsize=(14, 5))
tier_order  = ["Premium", "Gold", "Silver", "Standard"]
tier_colors = [ACCENT, ACCENT2, NEUTRAL, "#c8d8e8"]

pivot = monthly.pivot(index="month_dt", columns="account_tier", values="revenue").fillna(0)
pivot = pivot.reindex(columns=[t for t in tier_order if t in pivot.columns])

pivot.plot.area(ax=ax, color=tier_colors[:len(pivot.columns)],
                alpha=0.85, linewidth=0)
ax.set_xlabel("")
ax.set_ylabel("Monthly Brokerage Revenue (A$)")
ax.set_title("Monthly Revenue by Account Tier")
ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"${x:,.0f}"))
ax.legend(title="Account Tier", loc="upper left", fontsize=9)

plt.tight_layout()
plt.savefig("outputs/03_monthly_revenue.png", dpi=150, bbox_inches="tight")
plt.close()
print("  Chart saved: outputs/03_monthly_revenue.png")

# ── SECTION 4: PRODUCT MIX ANALYSIS ─────────────────────
print("\n" + "=" * 60)
print("SECTION 4: PRODUCT MIX ANALYSIS")
print("=" * 60)

product_rev = (
    tx.groupby(["product","account_tier"])
    .agg(revenue=("brokerage_fee","sum"), trades=("trade_id","count"))
    .reset_index()
)

top_products = (
    tx.groupby("product")["brokerage_fee"].sum()
    .sort_values(ascending=False)
)
print(f"\nRevenue by product:")
for prod, rev in top_products.items():
    pct = rev / tx["brokerage_fee"].sum() * 100
    print(f"  {prod:<20} A${rev:>10,.0f}  ({pct:.1f}%)")

# Product adoption rates by tier
for tier in ["Premium","Gold","Silver","Standard"]:
    tier_clients = clients[clients["account_tier"] == tier]
    avg_products = tier_clients["product_count"].mean()
    print(f"\n  {tier}: avg {avg_products:.1f} products per client")

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5))
fig.suptitle("Product Mix Analysis", fontsize=14, fontweight="bold")

# Revenue by product
product_totals = product_rev.groupby("product")["revenue"].sum().sort_values()
colours = [ACCENT if i == len(product_totals)-1 else
           ACCENT2 if i == len(product_totals)-2 else NEUTRAL
           for i in range(len(product_totals))]
ax1.barh(product_totals.index, product_totals.values,
         color=colours, edgecolor="none", height=0.55)
ax1.set_xlabel("Total Revenue (A$)")
ax1.set_title("Revenue by Product")
ax1.xaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"${x:,.0f}"))

# Avg products per client by tier
avg_prods = (clients.groupby("account_tier")["product_count"]
             .mean().reindex(["Premium","Gold","Silver","Standard"]))
ax2.bar(avg_prods.index, avg_prods.values,
        color=[ACCENT, ACCENT2, NEUTRAL, "#c8d8e8"], edgecolor="none", width=0.5)
ax2.set_ylabel("Avg Products Per Client")
ax2.set_title("Product Adoption by Tier")
ax2.axhline(avg_prods.mean(), color=WARNING, linestyle="--",
            linewidth=1.5, label=f"Portfolio avg: {avg_prods.mean():.1f}")
ax2.legend(fontsize=9)
for i, (tier, val) in enumerate(avg_prods.items()):
    ax2.text(i, val + 0.05, f"{val:.1f}", ha="center", fontsize=10, fontweight="bold")

plt.tight_layout()
plt.savefig("outputs/04_product_mix.png", dpi=150, bbox_inches="tight")
plt.close()
print("\n  Chart saved: outputs/04_product_mix.png")

# ── SECTION 5: AT-RISK WATCHLIST ─────────────────────────
print("\n" + "=" * 60)
print("SECTION 5: HIGH-VALUE AT-RISK WATCHLIST")
print("=" * 60)

watchlist = (
    churn_full
    .merge(clients[["client_id","suburb","state","products_held"]], on="client_id")
    .query("total_revenue > @churn_full.total_revenue.quantile(0.75)")
    .query("churn_score > 40")
    .sort_values("total_revenue", ascending=False)
    .head(20)
)[["client_name","account_tier","total_revenue","churn_score",
   "days_inactive","rev_trend_pct","risk_band"]]

print(f"\nTop 20 High-Value At-Risk Clients:")
print(watchlist.to_string(index=False))

at_risk_revenue = watchlist["total_revenue"].sum()
print(f"\nTotal revenue at risk in watchlist: A${at_risk_revenue:,.0f}")

# ── EXECUTIVE SUMMARY ────────────────────────────────────
print("\n" + "=" * 60)
print("EXECUTIVE SUMMARY")
print("=" * 60)

total_rev     = tx["brokerage_fee"].sum()
n_clients     = len(clients)
high_risk_n   = (churn_full["risk_band"] == "High Risk").sum()
high_risk_rev = churn_full[churn_full["risk_band"] == "High Risk"]["total_revenue"].sum()
single_prod   = (clients["product_count"] == 1).sum()

print(f"""
BROKERAGE CLIENT REVENUE & CHURN ANALYSIS
ASX Retail Brokerage | 24-Month Analysis | {len(tx):,} Transactions

KEY FINDINGS
─────────────────────────────────────────────────────
1. REVENUE CONCENTRATION
   Total portfolio revenue:  A${total_rev:,.0f}
   Top {n_top80} clients generate 80% of revenue ({n_top80/n_clients*100:.0f}% of client base)
   Premium tier revenue:     A${(client_rev[client_rev.account_tier=='Premium']['total_revenue'].sum()):,.0f}

2. CHURN RISK
   High-risk clients:        {high_risk_n} clients
   Revenue at risk:          A${high_risk_rev:,.0f} ({high_risk_rev/total_rev*100:.0f}% of total)
   Immediate action needed:  {(churn_full[(churn_full['risk_band']=='High Risk') & (churn_full['days_inactive']>60)]).shape[0]} clients inactive 60+ days

3. PRODUCT ADOPTION
   Single-product clients:   {single_prod} ({single_prod/n_clients*100:.0f}% of base)
   Cross-sell opportunity:   Converting to 2 products at Premium rates = significant uplift
   Highest revenue product:  {top_products.index[0]} (A${top_products.iloc[0]:,.0f})

RECOMMENDATIONS
─────────────────────────────────────────────────────
1. IMMEDIATE (this week):
   Contact the {high_risk_n} high-risk clients before further disengagement.
   Priority: clients with 60+ days inactivity AND top-quartile revenue.

2. SHORT-TERM (this month):
   Launch cross-sell campaign targeting {single_prod} single-product clients.
   Focus on Premium and Gold tier first — highest revenue upside.

3. ONGOING:
   Implement monthly churn score refresh to catch at-risk clients early.
   Target: reduce high-risk pool by 30% within 90 days.
""")

# Save watchlist
watchlist.to_csv("outputs/at_risk_watchlist.csv", index=False)
print("Watchlist saved: outputs/at_risk_watchlist.csv")
print("\nAll outputs saved to /outputs folder.")
print("=" * 60)
