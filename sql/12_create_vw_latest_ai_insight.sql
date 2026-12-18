USE BusinessPulseDB;
GO

CREATE OR ALTER VIEW dbo.vw_latest_ai_insight AS
WITH latest AS (
    SELECT TOP 1 insight_id, generated_at, model, headline, summary,
           findings, risks, recommendations,
           CASE WHEN numbers_verified = 1
                THEN N'Cifras verificadas contra los datos'
                ELSE N'Cifras con avisos de verificacion' END AS verification
    FROM dbo.ai_insights
    ORDER BY insight_id DESC
),
sections AS (
    SELECT 0 AS section_order, N'1. Resumen' AS section, summary AS body FROM latest
    UNION ALL SELECT 1, N'2. Hallazgos', findings FROM latest
    UNION ALL SELECT 2, N'3. Riesgos', risks FROM latest
    UNION ALL SELECT 3, N'4. Recomendaciones', recommendations FROM latest
),
split AS (
    SELECT section_order, section, 1 AS item_no,
           CASE WHEN CHARINDEX(CHAR(10), body) = 0 THEN body
                ELSE LEFT(body, CHARINDEX(CHAR(10), body) - 1) END AS item,
           CASE WHEN CHARINDEX(CHAR(10), body) = 0 THEN NULL
                ELSE SUBSTRING(body, CHARINDEX(CHAR(10), body) + 1, LEN(body)) END AS rest
    FROM sections
    UNION ALL
    SELECT section_order, section, item_no + 1,
           CASE WHEN CHARINDEX(CHAR(10), rest) = 0 THEN rest
                ELSE LEFT(rest, CHARINDEX(CHAR(10), rest) - 1) END,
           CASE WHEN CHARINDEX(CHAR(10), rest) = 0 THEN NULL
                ELSE SUBSTRING(rest, CHARINDEX(CHAR(10), rest) + 1, LEN(rest)) END
    FROM split
    WHERE rest IS NOT NULL
)
SELECT l.insight_id, l.generated_at, l.model, l.headline, l.verification,
       s.section_order, s.section, s.item_no,
        CASE WHEN s.section_order = 0
            THEN REPLACE(s.item, NCHAR(8226) + N' ', N'')
            ELSE CAST(s.item_no AS NVARCHAR(3)) + N'. '
                 + REPLACE(s.item, NCHAR(8226) + N' ', N'') END AS item
FROM split s
CROSS JOIN latest l;
GO