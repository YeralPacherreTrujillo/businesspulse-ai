USE BusinessPulseDB;
GO

CREATE OR ALTER VIEW dbo.vw_daily_net_revenue AS
SELECT
    d.full_date,
    SUM(f.total_amount) AS net_revenue
FROM dbo.fact_transactions f
JOIN dbo.dim_date d ON d.date_key = f.date_key
WHERE f.transaction_type IN ('sale', 'cancellation')
  AND d.full_date < (SELECT CAST(MAX(invoice_date) AS DATE)
                     FROM dbo.fact_transactions)
GROUP BY d.full_date;
GO