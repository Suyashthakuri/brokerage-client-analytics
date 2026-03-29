-- ============================================================
-- PROJECT: Brokerage Client Revenue & Churn Analysis
-- CONTEXT: ASX Retail Brokerage
-- AUTHOR:  Suyash Thakuri
-- TOOLS:   SQL (SQLite / PostgreSQL compatible)
-- ============================================================
-- TABLES:
--   clients      (client_id, client_name, account_tier, suburb,
--                 state, aum, products_held, product_count,
--                 onboard_date, churn_risk_actual)
--   transactions (trade_id, client_id, trade_date, month,
--                 quarter, product, direction, trade_value,
--                 brokerage_fee, aum_at_trade, account_tier)
-- ============================================================


-- ============================================================
-- QUERY 1: Client Revenue Segmentation & Pareto Analysis
-- BUSINESS QUESTION: Which clients generate 80% of revenue?
-- ============================================================

WITH client_revenue AS (
    SELECT
        t.client_id,
        c.client_name,
        c.account_tier,
        c.suburb,
        c.state,
        c.product_count,
        COUNT(DISTINCT t.trade_id)                          AS total_trades,
        ROUND(SUM(t.brokerage_fee), 2)                     AS total_revenue,
        ROUND(AVG(t.brokerage_fee), 2)                     AS avg_fee_per_trade,
        ROUND(AVG(t.aum_at_trade), 2)                      AS avg_aum,
        MIN(t.trade_date)                                  AS first_trade,
        MAX(t.trade_date)                                  AS last_trade,
        COUNT(DISTINCT t.month)                            AS active_months
    FROM transactions t
    JOIN clients c ON t.client_id = c.client_id
    GROUP BY t.client_id, c.client_name, c.account_tier,
             c.suburb, c.state, c.product_count
),
ranked AS (
    SELECT *,
        RANK() OVER (ORDER BY total_revenue DESC)          AS revenue_rank,
        ROUND(
            total_revenue * 100.0 /
            SUM(total_revenue) OVER (),
        2)                                                 AS revenue_share_pct,
        ROUND(
            SUM(total_revenue) OVER (ORDER BY total_revenue DESC
                ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)
            * 100.0 / SUM(total_revenue) OVER (),
        2)                                                 AS cumulative_revenue_pct
    FROM client_revenue
)
SELECT
    revenue_rank,
    client_id,
    client_name,
    account_tier,
    total_trades,
    total_revenue,
    revenue_share_pct,
    cumulative_revenue_pct,
    avg_aum,
    active_months,
    last_trade,
    CASE
        WHEN cumulative_revenue_pct <= 80 THEN 'Top 80% Revenue'
        ELSE 'Bottom 20% Revenue'
    END                                                    AS pareto_group
FROM ranked
ORDER BY revenue_rank;


-- ============================================================
-- QUERY 2: Churn Risk Signal Detection
-- BUSINESS QUESTION: Which high-value clients are at risk right now?
-- ============================================================

WITH client_activity AS (
    SELECT
        client_id,
        MAX(trade_date)                                    AS last_trade_date,
        COUNT(DISTINCT trade_id)                           AS total_trades,
        SUM(brokerage_fee)                                 AS total_revenue,
        -- Activity in last 90 days vs prior 90 days
        SUM(CASE WHEN trade_date >= DATE('2024-10-01')
                 THEN brokerage_fee ELSE 0 END)            AS revenue_last_90d,
        SUM(CASE WHEN trade_date BETWEEN DATE('2024-07-01')
                      AND DATE('2024-09-30')
                 THEN brokerage_fee ELSE 0 END)            AS revenue_prior_90d,
        -- Trade frequency trend
        COUNT(CASE WHEN trade_date >= DATE('2024-10-01')
                   THEN 1 END)                             AS trades_last_90d,
        COUNT(CASE WHEN trade_date BETWEEN DATE('2024-07-01')
                        AND DATE('2024-09-30')
                   THEN 1 END)                             AS trades_prior_90d
    FROM transactions
    GROUP BY client_id
),
aum_trend AS (
    SELECT
        client_id,
        FIRST_VALUE(aum_at_trade) OVER (
            PARTITION BY client_id ORDER BY trade_date ASC
        )                                                  AS aum_start,
        LAST_VALUE(aum_at_trade) OVER (
            PARTITION BY client_id ORDER BY trade_date ASC
            ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING
        )                                                  AS aum_end
    FROM transactions
),
aum_change AS (
    SELECT client_id,
        MAX(aum_start)                                     AS aum_start,
        MAX(aum_end)                                       AS aum_end,
        ROUND((MAX(aum_end) - MAX(aum_start))
              * 100.0 / NULLIF(MAX(aum_start), 0), 1)     AS aum_change_pct
    FROM aum_trend
    GROUP BY client_id
)
SELECT
    a.client_id,
    c.client_name,
    c.account_tier,
    a.total_revenue,
    CAST(JULIANDAY('2024-12-31') -
         JULIANDAY(a.last_trade_date) AS INTEGER)          AS days_since_last_trade,
    a.revenue_last_90d,
    a.revenue_prior_90d,
    ROUND((a.revenue_last_90d - a.revenue_prior_90d)
          * 100.0 / NULLIF(a.revenue_prior_90d, 0), 1)    AS revenue_trend_pct,
    a.trades_last_90d,
    a.trades_prior_90d,
    ac.aum_change_pct,
    -- Churn risk score (0-100)
    ROUND(
        LEAST(100,
            -- Inactivity signal (0-40 points)
            CASE WHEN CAST(JULIANDAY('2024-12-31') -
                           JULIANDAY(a.last_trade_date) AS INTEGER) > 90
                 THEN 40
                 WHEN CAST(JULIANDAY('2024-12-31') -
                           JULIANDAY(a.last_trade_date) AS INTEGER) > 60
                 THEN 25
                 WHEN CAST(JULIANDAY('2024-12-31') -
                           JULIANDAY(a.last_trade_date) AS INTEGER) > 30
                 THEN 10
                 ELSE 0 END
            +
            -- Revenue decline signal (0-35 points)
            CASE WHEN (a.revenue_last_90d - a.revenue_prior_90d)
                      * 100.0 / NULLIF(a.revenue_prior_90d, 0) < -50
                 THEN 35
                 WHEN (a.revenue_last_90d - a.revenue_prior_90d)
                      * 100.0 / NULLIF(a.revenue_prior_90d, 0) < -25
                 THEN 20
                 ELSE 0 END
            +
            -- AUM decline signal (0-25 points)
            CASE WHEN ac.aum_change_pct < -20 THEN 25
                 WHEN ac.aum_change_pct < -10 THEN 12
                 ELSE 0 END
        )
    , 1)                                                   AS churn_risk_score,
    CASE
        WHEN CAST(JULIANDAY('2024-12-31') -
                  JULIANDAY(a.last_trade_date) AS INTEGER) > 90
             AND a.total_revenue > 5000
        THEN 'HIGH PRIORITY — Contact this week'
        WHEN CAST(JULIANDAY('2024-12-31') -
                  JULIANDAY(a.last_trade_date) AS INTEGER) > 60
             AND a.total_revenue > 2000
        THEN 'MEDIUM — Contact this month'
        ELSE 'Monitor'
    END                                                    AS sales_action
FROM client_activity a
JOIN clients c ON a.client_id = c.client_id
JOIN aum_change ac ON a.client_id = ac.client_id
ORDER BY a.total_revenue DESC, days_since_last_trade DESC;


-- ============================================================
-- QUERY 3: Monthly Revenue Trend & Seasonality Analysis
-- BUSINESS QUESTION: Where is revenue growing or declining?
-- ============================================================

WITH monthly AS (
    SELECT
        month,
        quarter,
        account_tier,
        COUNT(DISTINCT client_id)                          AS active_clients,
        COUNT(trade_id)                                    AS total_trades,
        ROUND(SUM(brokerage_fee), 2)                      AS monthly_revenue,
        ROUND(AVG(brokerage_fee), 2)                      AS avg_fee,
        ROUND(SUM(trade_value), 2)                        AS total_trade_value
    FROM transactions
    GROUP BY month, quarter, account_tier
),
with_lag AS (
    SELECT *,
        LAG(monthly_revenue) OVER (
            PARTITION BY account_tier ORDER BY month
        )                                                  AS prev_month_revenue,
        ROUND(
            (monthly_revenue - LAG(monthly_revenue) OVER (
                PARTITION BY account_tier ORDER BY month))
            * 100.0 / NULLIF(LAG(monthly_revenue) OVER (
                PARTITION BY account_tier ORDER BY month), 0)
        , 1)                                               AS mom_growth_pct
    FROM monthly
)
SELECT
    month,
    quarter,
    account_tier,
    active_clients,
    total_trades,
    monthly_revenue,
    prev_month_revenue,
    mom_growth_pct,
    avg_fee,
    -- Rolling 3-month average
    ROUND(AVG(monthly_revenue) OVER (
        PARTITION BY account_tier
        ORDER BY month
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ), 2)                                                  AS rolling_3m_avg
FROM with_lag
ORDER BY month, account_tier;


-- ============================================================
-- QUERY 4: Product Mix & Cross-Sell Opportunity Analysis
-- BUSINESS QUESTION: Which products do high-value clients use most?
-- ============================================================

WITH product_revenue AS (
    SELECT
        t.product,
        c.account_tier,
        COUNT(DISTINCT t.client_id)                        AS clients_using,
        COUNT(t.trade_id)                                  AS total_trades,
        ROUND(SUM(t.brokerage_fee), 2)                    AS total_revenue,
        ROUND(AVG(t.brokerage_fee), 2)                    AS avg_fee_per_trade,
        ROUND(SUM(t.brokerage_fee) * 100.0 /
              SUM(SUM(t.brokerage_fee)) OVER (), 2)        AS revenue_share_pct
    FROM transactions t
    JOIN clients c ON t.client_id = c.client_id
    GROUP BY t.product, c.account_tier
),
product_adoption AS (
    SELECT
        c.account_tier,
        COUNT(DISTINCT c.client_id)                        AS total_clients,
        -- Product adoption rates
        ROUND(SUM(CASE WHEN c.products_held LIKE '%ASX Equities%'
                       THEN 1 ELSE 0 END) * 100.0
              / COUNT(*), 1)                               AS asx_equities_adoption_pct,
        ROUND(SUM(CASE WHEN c.products_held LIKE '%US Equities%'
                       THEN 1 ELSE 0 END) * 100.0
              / COUNT(*), 1)                               AS us_equities_adoption_pct,
        ROUND(SUM(CASE WHEN c.products_held LIKE '%ETFs%'
                       THEN 1 ELSE 0 END) * 100.0
              / COUNT(*), 1)                               AS etfs_adoption_pct,
        ROUND(SUM(CASE WHEN c.products_held LIKE '%CFDs%'
                       THEN 1 ELSE 0 END) * 100.0
              / COUNT(*), 1)                               AS cfds_adoption_pct,
        ROUND(SUM(CASE WHEN c.products_held LIKE '%Options%'
                       THEN 1 ELSE 0 END) * 100.0
              / COUNT(*), 1)                               AS options_adoption_pct,
        ROUND(AVG(c.product_count), 1)                    AS avg_products_per_client
    FROM clients c
    GROUP BY c.account_tier
)
SELECT
    pa.account_tier,
    pa.total_clients,
    pa.avg_products_per_client,
    pa.asx_equities_adoption_pct,
    pa.us_equities_adoption_pct,
    pa.etfs_adoption_pct,
    pa.cfds_adoption_pct,
    pa.options_adoption_pct
FROM product_adoption pa
ORDER BY
    CASE pa.account_tier
        WHEN 'Premium'  THEN 1
        WHEN 'Gold'     THEN 2
        WHEN 'Silver'   THEN 3
        WHEN 'Standard' THEN 4
    END;


-- ============================================================
-- QUERY 5: High-Value At-Risk Client Watchlist
-- BUSINESS QUESTION: Who should the sales team call this week?
-- ============================================================

WITH revenue_rank AS (
    SELECT
        client_id,
        ROUND(SUM(brokerage_fee), 2)                      AS total_revenue,
        MAX(trade_date)                                    AS last_trade_date,
        COUNT(DISTINCT trade_id)                           AS total_trades,
        -- Recent activity (last 60 days)
        SUM(CASE WHEN trade_date >= DATE('2024-11-01')
                 THEN brokerage_fee ELSE 0 END)            AS revenue_last_60d,
        COUNT(CASE WHEN trade_date >= DATE('2024-11-01')
                   THEN 1 END)                             AS trades_last_60d,
        RANK() OVER (ORDER BY SUM(brokerage_fee) DESC)    AS revenue_rank
    FROM transactions
    GROUP BY client_id
)
SELECT
    r.revenue_rank,
    r.client_id,
    c.client_name,
    c.account_tier,
    c.suburb || ', ' || c.state                           AS location,
    c.products_held,
    c.product_count,
    r.total_revenue,
    r.total_trades,
    r.last_trade_date,
    CAST(JULIANDAY('2024-12-31') -
         JULIANDAY(r.last_trade_date) AS INTEGER)          AS days_inactive,
    r.revenue_last_60d,
    r.trades_last_60d,
    CASE
        WHEN r.revenue_last_60d = 0
             AND CAST(JULIANDAY('2024-12-31') -
                      JULIANDAY(r.last_trade_date)
                      AS INTEGER) > 60
        THEN '🔴 URGENT — No activity 60+ days'
        WHEN r.revenue_last_60d < r.total_revenue * 0.05
        THEN '🟡 WARNING — Activity significantly below average'
        ELSE '🟢 Active'
    END                                                    AS status,
    CASE
        WHEN r.revenue_last_60d = 0
        THEN 'Call immediately — discuss platform experience and upcoming market opportunities'
        WHEN c.product_count = 1
        THEN 'Introduce complementary products — cross-sell opportunity'
        ELSE 'Quarterly check-in — maintain relationship'
    END                                                    AS recommended_action
FROM revenue_rank r
JOIN clients c ON r.client_id = c.client_id
WHERE r.revenue_rank <= 100          -- Focus on top 100 clients by revenue
  AND (
      r.revenue_last_60d = 0         -- No recent activity
      OR r.revenue_last_60d < r.total_revenue * 0.05  -- Very low activity
      OR c.product_count = 1         -- Single product cross-sell opportunity
  )
ORDER BY r.total_revenue DESC
LIMIT 50;
