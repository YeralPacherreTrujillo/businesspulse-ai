TRUNCATE TABLE dbo.customer_rfm;

INSERT INTO dbo.customer_rfm (
    customer_id, last_purchase, recency, frequency, monetary,
    r_score, f_score, m_score, rfm_score, total_score,
    customer_segment, customer_key
)
SELECT
    v.customer_id, v.last_purchase, v.recency, v.frequency, v.monetary,
    v.r_score, v.f_score, v.m_score, v.rfm_score, v.total_score,
    v.customer_segment, d.customer_key
FROM dbo.vw_customer_rfm v
INNER JOIN dbo.dim_customer d ON d.customer_id = v.customer_id;

IF (SELECT COUNT(*) FROM dbo.customer_rfm) <> (SELECT COUNT(*) FROM dbo.vw_customer_rfm)
    THROW 50001, 'customer_rfm no coincide con vw_customer_rfm: hay clientes sin dim_customer.', 1;