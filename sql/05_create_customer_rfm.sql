
USE BusinessPulseDB;
GO

-- Crear la tabla física si todavía no existe
IF OBJECT_ID('dbo.customer_rfm', 'U') IS NULL
BEGIN
    SELECT
        customer_id,
        last_purchase,
        recency,
        frequency,
        monetary,
        r_score,
        f_score,
        m_score,
        rfm_score,
        total_score,
        customer_segment
    INTO dbo.customer_rfm
    FROM dbo.vw_customer_rfm;

    CREATE UNIQUE CLUSTERED INDEX IX_customer_rfm_customer_id
    ON dbo.customer_rfm(customer_id);
END;
ELSE
BEGIN
    -- Actualizar los resultados sin eliminar la tabla
    TRUNCATE TABLE dbo.customer_rfm;

    INSERT INTO dbo.customer_rfm (
        customer_id,
        last_purchase,
        recency,
        frequency,
        monetary,
        r_score,
        f_score,
        m_score,
        rfm_score,
        total_score,
        customer_segment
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
        rfm_score,
        total_score,
        customer_segment
    FROM dbo.vw_customer_rfm;
END;
GO

-- Validar la cantidad de clientes cargados
SELECT COUNT(*) AS total_customers
FROM dbo.customer_rfm;
GO


USE BusinessPulseDB;
GO

-- Incorporar la clave interna del cliente
IF COL_LENGTH('dbo.customer_rfm', 'customer_key') IS NULL
BEGIN
    ALTER TABLE dbo.customer_rfm
    ADD customer_key INT NULL;
END;
GO

-- Asociar cada cliente con su clave de dimensión
UPDATE r
SET r.customer_key = d.customer_key
FROM dbo.customer_rfm r
INNER JOIN dbo.dim_customer d
    ON r.customer_id = d.customer_id;
GO

-- Comprobar que todos los clientes encontraron correspondencia
IF EXISTS (
    SELECT 1
    FROM dbo.customer_rfm
    WHERE customer_key IS NULL
)
BEGIN
    THROW 50001, 'Existen clientes sin correspondencia en dim_customer.', 1;
END;
GO

-- Establecer la clave como obligatoria
ALTER TABLE dbo.customer_rfm
ALTER COLUMN customer_key INT NOT NULL;
GO

-- Garantizar unicidad
IF NOT EXISTS (
    SELECT 1
    FROM sys.indexes
    WHERE name = 'IX_customer_rfm_customer_key'
      AND object_id = OBJECT_ID('dbo.customer_rfm')
)
BEGIN
    CREATE UNIQUE INDEX IX_customer_rfm_customer_key
    ON dbo.customer_rfm(customer_key);
END;
GO

-- Crear la relación en SQL Server
IF NOT EXISTS (
    SELECT 1
    FROM sys.foreign_keys
    WHERE name = 'FK_customer_rfm_dim_customer'
)
BEGIN
    ALTER TABLE dbo.customer_rfm
    ADD CONSTRAINT FK_customer_rfm_dim_customer
    FOREIGN KEY (customer_key)
    REFERENCES dbo.dim_customer(customer_key);
END;
GO

SELECT
    COUNT(*) AS total_customers,
    COUNT(DISTINCT customer_key) AS unique_customer_keys,
    COUNT(customer_key) AS matched_customers
FROM dbo.customer_rfm;
GO
