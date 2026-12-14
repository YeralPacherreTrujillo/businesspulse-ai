
USE BusinessPulseDB;
GO

CREATE OR ALTER VIEW dbo.vw_transactions AS

SELECT
    f.transaction_id,
    f.invoice_id,
    f.invoice_date,

    p.product_id,
    p.product_name,

    c.customer_id,
    c.known_customer,

    co.country,

    d.full_date,
    d.year,
    d.month,
    d.quarter,
    d.day_of_week,
    d.year_month,

    f.quantity,
    f.unit_price,
    f.total_amount,
    f.transaction_type

FROM dbo.fact_transactions AS f

INNER JOIN dbo.dim_product AS p
    ON f.product_key = p.product_key

INNER JOIN dbo.dim_customer AS c
    ON f.customer_key = c.customer_key

INNER JOIN dbo.dim_country AS co
    ON f.country_key = co.country_key

INNER JOIN dbo.dim_date AS d
    ON f.date_key = d.date_key;
GO

CREATE OR ALTER VIEW dbo.vw_sales AS

SELECT *
FROM dbo.vw_transactions
WHERE transaction_type = 'sale';
GO
