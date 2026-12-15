IF OBJECT_ID('dbo.customer_clusters', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.customer_clusters (
        customer_id   INT         NOT NULL PRIMARY KEY,
        cluster_id    INT         NOT NULL,
        cluster_name  VARCHAR(40) NOT NULL,
        rfm_segment   VARCHAR(30) NOT NULL
    );
END