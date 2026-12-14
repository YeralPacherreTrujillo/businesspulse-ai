IF OBJECT_ID('dbo.sales_forecast', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.sales_forecast (
        forecast_id    BIGINT IDENTITY(1,1) PRIMARY KEY,
        forecast_date  DATE           NOT NULL,
        forecast_value DECIMAL(18,2)  NOT NULL,
        lower_80       DECIMAL(18,2)  NOT NULL,
        upper_80       DECIMAL(18,2)  NOT NULL,
        model          VARCHAR(50)    NOT NULL,
        horizon_days   INT            NOT NULL,
        generated_on   DATE           NOT NULL,
        CONSTRAINT UQ_sales_forecast
            UNIQUE (model, generated_on, forecast_date)
    );
END