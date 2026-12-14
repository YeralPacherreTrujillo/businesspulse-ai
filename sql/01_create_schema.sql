USE BusinessPulseDB;
GO

-- 1. Dimension de productos
CREATE TABLE dim_product (
    product_key INT IDENTITY(1,1) PRIMARY KEY,
    product_id VARCHAR(50) NOT NULL UNIQUE,
    product_name VARCHAR(255) NOT NULL
);
GO

-- 2. Dimension de clientes
CREATE TABLE dim_customer (
    customer_key INT IDENTITY(1,1) PRIMARY KEY,
    customer_id INT NULL UNIQUE,
    known_customer BIT NOT NULL
);
GO

-- 3. Dimension de paises
CREATE TABLE dim_country (
    country_key INT IDENTITY(1,1) PRIMARY KEY,
    country VARCHAR(100) NOT NULL UNIQUE
);
GO

-- 4. Dimension de fechas
CREATE TABLE dim_date (
    date_key INT PRIMARY KEY,
    full_date DATE NOT NULL UNIQUE,
    year INT NOT NULL,
    month INT NOT NULL,
    quarter INT NOT NULL,
    day INT NOT NULL,
    day_of_week VARCHAR(20),
    year_month CHAR(7)
);
GO

-- 5. Tabla de hechos
CREATE TABLE fact_transactions (
    transaction_id BIGINT IDENTITY(1,1) PRIMARY KEY,
    invoice_id VARCHAR(50) NOT NULL,

    product_key INT NOT NULL,
    customer_key INT NOT NULL,
    country_key INT NOT NULL,
    date_key INT NOT NULL,

    invoice_date DATETIME2 NOT NULL,
    quantity INT NOT NULL,
    unit_price DECIMAL(18,4) NOT NULL,
    total_amount DECIMAL(18,2) NOT NULL,
    transaction_type VARCHAR(30) NOT NULL,

    CONSTRAINT FK_fact_product
        FOREIGN KEY (product_key)
        REFERENCES dim_product(product_key),

    CONSTRAINT FK_fact_customer
        FOREIGN KEY (customer_key)
        REFERENCES dim_customer(customer_key),

    CONSTRAINT FK_fact_country
        FOREIGN KEY (country_key)
        REFERENCES dim_country(country_key),

    CONSTRAINT FK_fact_date
        FOREIGN KEY (date_key)
        REFERENCES dim_date(date_key)
);
GO

-- 6. Registrar cliente desconocido
INSERT INTO dim_customer (
    customer_id,
    known_customer
)
VALUES (NULL, 0);
GO
