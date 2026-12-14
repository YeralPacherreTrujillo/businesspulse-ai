USE BusinessPulseDB;
GO

IF OBJECT_ID('dbo.etl_processed_rows', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.etl_processed_rows (
        source_row_hash CHAR(64) NOT NULL,
        source_file NVARCHAR(260) NOT NULL,
        loaded_at DATETIME2(0) NOT NULL
            CONSTRAINT DF_etl_processed_rows_loaded_at
            DEFAULT SYSUTCDATETIME(),

        CONSTRAINT PK_etl_processed_rows
            PRIMARY KEY (source_row_hash)
    );
END;
GO

SELECT COUNT_BIG(*) AS registered_hashes
FROM dbo.etl_processed_rows;
GO