
USE BusinessPulseDB;
GO

CREATE OR ALTER VIEW dbo.vw_customer_rfm AS

WITH reference_date AS (

    SELECT
        DATEADD(DAY, 1, MAX(full_date)) AS analysis_date
    FROM dbo.vw_sales

),

customer_metrics AS (

    SELECT
        s.customer_id,

        MAX(s.full_date) AS last_purchase,

        DATEDIFF(
            DAY,
            MAX(s.full_date),
            r.analysis_date
        ) AS recency,

        COUNT(DISTINCT s.invoice_id) AS frequency,

        SUM(s.total_amount) AS monetary

    FROM dbo.vw_sales AS s

    CROSS JOIN reference_date AS r

    WHERE s.known_customer = 1

    GROUP BY
        s.customer_id,
        r.analysis_date

),

rfm_scores AS (

    SELECT
        *,

        NTILE(5) OVER (
            ORDER BY recency DESC, customer_id
        ) AS r_score,

        NTILE(5) OVER (
            ORDER BY frequency ASC, customer_id
        ) AS f_score,

        NTILE(5) OVER (
            ORDER BY monetary ASC, customer_id
        ) AS m_score

    FROM customer_metrics

)

SELECT
    customer_id,
    last_purchase,
    recency,
    frequency,
    monetary,

    r_score,
    f_score,
    m_score,

    CONCAT(
        r_score,
        f_score,
        m_score
    ) AS rfm_score,

    r_score + f_score + m_score AS total_score,

    CASE

        WHEN r_score >= 4
            AND f_score >= 4
            AND m_score >= 4
            THEN 'Champions'

        WHEN r_score >= 3
            AND f_score >= 4
            THEN 'Loyal Customers'

        WHEN r_score >= 4
            AND frequency = 1
            THEN 'New Customers'

        WHEN r_score >= 4
            AND f_score BETWEEN 2 AND 3
            THEN 'Potential Loyalists'

        WHEN r_score <= 2
            AND (f_score >= 3 OR m_score >= 4)
            THEN 'At Risk'

        WHEN r_score <= 2
            AND f_score <= 2
            THEN 'Hibernating'

        ELSE 'Regular Customers'

    END AS customer_segment

FROM rfm_scores;
GO

SELECT TOP 20 *
FROM dbo.vw_customer_rfm
ORDER BY total_score DESC, monetary DESC;

SELECT
    customer_segment,

    COUNT(*) AS total_customers,

    ROUND(
        AVG(CAST(recency AS FLOAT)), 2
    ) AS avg_recency,

    ROUND(
        AVG(CAST(frequency AS FLOAT)), 2
    ) AS avg_frequency,

    ROUND(
        AVG(monetary), 2
    ) AS avg_monetary,

    SUM(monetary) AS total_revenue,

    ROUND(
        COUNT(*) * 100.0 /
        SUM(COUNT(*)) OVER (),
        2
    ) AS customer_percentage

FROM dbo.vw_customer_rfm

GROUP BY customer_segment

ORDER BY total_revenue DESC;