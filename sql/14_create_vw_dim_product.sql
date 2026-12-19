USE BusinessPulseDB;
GO

CREATE OR ALTER VIEW dbo.vw_dim_product AS
SELECT
    p.product_key,
    p.product_id,
    CASE WHEN p.product_name LIKE 'MAILOUT%'
         THEN p.product_name + N' (' + p.product_id + N')'
         ELSE p.product_name END AS product_name,
    CASE WHEN p.product_id LIKE '[0-9][0-9][0-9][0-9][0-9]%'
         THEN 1 ELSE 0 END AS is_merchandise
FROM dbo.dim_product AS p;
GO