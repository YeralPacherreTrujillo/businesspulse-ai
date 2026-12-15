IF OBJECT_ID('dbo.sales_anomalies', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.sales_anomalies (
        anomaly_date     DATE          NOT NULL PRIMARY KEY,
        actual_revenue   DECIMAL(18,2) NOT NULL,
        expected_revenue DECIMAL(18,2) NOT NULL,
        ratio            DECIMAL(10,4) NOT NULL,
        robust_z         DECIMAL(10,4) NULL,
        anomaly_type     VARCHAR(20)   NOT NULL,
        is_anomaly       BIT           NOT NULL,
        total_orders     INT           NOT NULL,
        cancel_pct       DECIMAL(10,2) NULL,
        avg_order_value  DECIMAL(18,2) NULL
    );
END