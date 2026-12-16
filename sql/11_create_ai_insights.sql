IF OBJECT_ID('dbo.ai_insights', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.ai_insights (
        insight_id         BIGINT IDENTITY(1,1) PRIMARY KEY,
        generated_at       DATETIME2      NOT NULL DEFAULT SYSUTCDATETIME(),
        model              VARCHAR(60)    NOT NULL,
        headline           NVARCHAR(300)  NOT NULL,
        summary            NVARCHAR(MAX)  NOT NULL,
        findings           NVARCHAR(MAX)  NOT NULL,
        risks              NVARCHAR(MAX)  NOT NULL,
        recommendations    NVARCHAR(MAX)  NOT NULL,
        numbers_verified   BIT            NOT NULL,
        unverified_numbers NVARCHAR(500)  NULL,
        facts_json         NVARCHAR(MAX)  NOT NULL
    );
END