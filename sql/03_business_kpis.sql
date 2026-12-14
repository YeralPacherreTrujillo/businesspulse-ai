
USE BusinessPulseDB;
GO

-- KPI 1: Indicadores comerciales generales

SELECT
    SUM(total_amount) AS gross_revenue,
    COUNT(DISTINCT invoice_id) AS total_orders,
    COUNT(DISTINCT customer_id) AS known_customers,
    COUNT(DISTINCT product_id) AS products_sold,
    SUM(CAST(quantity AS BIGINT)) AS units_sold,

    ROUND(
        SUM(total_amount) /
        NULLIF(COUNT(DISTINCT invoice_id), 0),
        2
    ) AS average_order_value

FROM dbo.vw_sales;


-- KPI 2: Ventas mensuales

SELECT
    year_month,
    SUM(total_amount) AS revenue,
    COUNT(DISTINCT invoice_id) AS total_orders

FROM dbo.vw_sales

GROUP BY year_month
ORDER BY year_month;


-- KPI 3: Top 10 productos por ingresos

SELECT TOP 10
    product_id,
    product_name,
    SUM(quantity) AS units_sold,
    SUM(total_amount) AS revenue

FROM dbo.vw_sales

GROUP BY product_id, product_name
ORDER BY revenue DESC;


-- KPI 4: Top 10 paises por ingresos

SELECT TOP 10
    country,
    SUM(total_amount) AS revenue,
    COUNT(DISTINCT invoice_id) AS total_orders

FROM dbo.vw_sales

GROUP BY country
ORDER BY revenue DESC;


-- KPI 5: Crecimiento mensual de ventas

WITH monthly_sales AS (

    SELECT
        year_month,
        SUM(total_amount) AS revenue

    FROM dbo.vw_sales

    GROUP BY year_month

),

growth AS (

    SELECT
        year_month,
        revenue,

        LAG(revenue) OVER (
            ORDER BY year_month
        ) AS previous_revenue

    FROM monthly_sales

)

SELECT
    year_month,
    revenue,
    previous_revenue,

    ROUND(
        (revenue - previous_revenue) * 100.0 /
        NULLIF(previous_revenue, 0),
        2
    ) AS growth_percentage

FROM growth

ORDER BY year_month;


-- KPI 6: Ingresos y cancelaciones

SELECT

    SUM(CASE
        WHEN transaction_type = 'sale'
        THEN total_amount ELSE 0
    END) AS gross_revenue,

    SUM(CASE
        WHEN transaction_type = 'cancellation'
        THEN total_amount ELSE 0
    END) AS cancellation_amount,

    SUM(CASE
        WHEN transaction_type IN ('sale', 'cancellation')
        THEN total_amount ELSE 0
    END) AS estimated_net_revenue

FROM dbo.vw_transactions;


-- KPI 7: Top 10 clientes por compras

SELECT TOP 10
    customer_id,
    COUNT(DISTINCT invoice_id) AS total_orders,
    SUM(total_amount) AS total_spent

FROM dbo.vw_sales

WHERE known_customer = 1

GROUP BY customer_id
ORDER BY total_spent DESC;
