
from pathlib import Path
import uuid
import os

import pandas as pd
from sqlalchemy import text
from sqlalchemy.types import (
    String,
    BigInteger,
    Integer,
    DateTime,
    Numeric,
    CHAR
)

from database import engine


BASE_DIR = Path(__file__).resolve().parent.parent
FILE_PATH = Path(
    os.getenv(
        "ETL_INPUT_FILE",
        str(BASE_DIR / "data" / "processed" / "transactions.csv")
    )
)

BATCH_SIZE = 10000


def cargar_incremental():

    print("Iniciando carga incremental...")

    if not FILE_PATH.exists():
        raise FileNotFoundError(
            f"No se encontro el archivo: {FILE_PATH}"
        )

    # 1. Leer transacciones procesadas
    df = pd.read_csv(
        FILE_PATH,
        dtype={
            "invoice_id": "string",
            "product_id": "string",
            "product_name": "string",
            "customer_id": "Int64",
            "country": "string",
            "transaction_type": "string",
            "source_row_hash": "string"
        },
        parse_dates=["invoice_date"]
    )

    columnas = [
        "invoice_id",
        "product_id",
        "product_name",
        "customer_id",
        "country",
        "invoice_date",
        "quantity",
        "unit_price",
        "total_amount",
        "transaction_type",
        "source_row_hash"
    ]

    faltantes = set(columnas) - set(df.columns)

    if faltantes:
        raise ValueError(
            f"Faltan columnas en el CSV: {faltantes}"
        )

    df = df[columnas].copy()

    if df.empty:
        raise ValueError("El archivo no contiene transacciones.")

    if df["source_row_hash"].isna().any():
        raise ValueError("Existen hashes nulos.")

    if df["source_row_hash"].duplicated().any():
        raise ValueError("Existen hashes duplicados.")

    if df.isna()[[
        "invoice_id",
        "product_id",
        "product_name",
        "country",
        "invoice_date",
        "quantity",
        "unit_price",
        "total_amount",
        "transaction_type"
    ]].any().any():
        raise ValueError(
            "Existen valores nulos en campos obligatorios."
        )

    df["invoice_id"] = df["invoice_id"].str.strip()
    df["product_id"] = df["product_id"].str.strip().str.upper()
    df["product_name"] = df["product_name"].str.strip().str.upper()
    df["country"] = df["country"].str.strip()

    df["quantity"] = df["quantity"].astype(int)

    print(f"Registros recibidos: {len(df):,}")

    # Nombre único para la tabla temporal de staging
    stage_table = f"etl_stage_{uuid.uuid4().hex}"

    # Tipos SQL para la tabla de staging
    tipos_sql = {
        "invoice_id": String(50),
        "product_id": String(50),
        "product_name": String(255),
        "customer_id": BigInteger(),
        "country": String(100),
        "invoice_date": DateTime(),
        "quantity": Integer(),
        "unit_price": Numeric(18, 4),
        "total_amount": Numeric(18, 2),
        "transaction_type": String(30),
        "source_row_hash": CHAR(64)
    }

    with engine.begin() as conn:

        # 2. Crear staging y cargar el archivo
        print("Preparando staging...")

        df.to_sql(
            stage_table,
            con=conn,
            schema="dbo",
            if_exists="fail",
            index=False,
            chunksize=BATCH_SIZE,
            dtype=tipos_sql
        )

        # 3. Identificar registros nuevos
        nuevos = conn.execute(
            text(f"""
                SELECT COUNT_BIG(*)
                FROM dbo.{stage_table} s
                WHERE NOT EXISTS (
                    SELECT 1
                    FROM dbo.etl_processed_rows h
                    WHERE h.source_row_hash = s.source_row_hash
                )
            """)
        ).scalar()

        print(f"Transacciones nuevas: {nuevos:,}")

        if nuevos == 0:
            conn.execute(
                text(f"DROP TABLE dbo.{stage_table}")
            )

            print("\nNo hay transacciones nuevas.")
            print("El Data Warehouse permanece sin cambios.")

            return

        # 4. Insertar nuevos productos
        conn.execute(
            text(f"""
                INSERT INTO dbo.dim_product (
                    product_id,
                    product_name
                )
                SELECT
                    s.product_id,
                    MAX(s.product_name)
                FROM dbo.{stage_table} s
                WHERE NOT EXISTS (
                    SELECT 1
                    FROM dbo.etl_processed_rows h
                    WHERE h.source_row_hash = s.source_row_hash
                )
                AND NOT EXISTS (
                    SELECT 1
                    FROM dbo.dim_product p
                    WHERE p.product_id = s.product_id
                )
                GROUP BY s.product_id;
            """)
        )

        # 5. Insertar nuevos clientes conocidos
        conn.execute(
            text(f"""
                INSERT INTO dbo.dim_customer (
                    customer_id,
                    known_customer
                )
                SELECT DISTINCT
                    s.customer_id,
                    1
                FROM dbo.{stage_table} s
                WHERE s.customer_id IS NOT NULL
                AND NOT EXISTS (
                    SELECT 1
                    FROM dbo.etl_processed_rows h
                    WHERE h.source_row_hash = s.source_row_hash
                )
                AND NOT EXISTS (
                    SELECT 1
                    FROM dbo.dim_customer c
                    WHERE c.customer_id = s.customer_id
                );
            """)
        )

        # 6. Insertar nuevos paises
        conn.execute(
            text(f"""
                INSERT INTO dbo.dim_country (country)
                SELECT DISTINCT s.country
                FROM dbo.{stage_table} s
                WHERE NOT EXISTS (
                    SELECT 1
                    FROM dbo.etl_processed_rows h
                    WHERE h.source_row_hash = s.source_row_hash
                )
                AND NOT EXISTS (
                    SELECT 1
                    FROM dbo.dim_country c
                    WHERE c.country = s.country
                );
            """)
        )

        # 7. Insertar nuevas fechas
        conn.execute(
            text("SET LANGUAGE English;")
        )

        conn.execute(
            text(f"""
                INSERT INTO dbo.dim_date (
                    date_key,
                    full_date,
                    year,
                    month,
                    quarter,
                    day,
                    day_of_week,
                    year_month
                )
                SELECT
                    CONVERT(
                        INT,
                        CONVERT(CHAR(8), d.full_date, 112)
                    ),
                    d.full_date,
                    YEAR(d.full_date),
                    MONTH(d.full_date),
                    DATEPART(QUARTER, d.full_date),
                    DAY(d.full_date),
                    DATENAME(WEEKDAY, d.full_date),
                    CONVERT(CHAR(7), d.full_date, 120)
                FROM (
                    SELECT DISTINCT
                        CAST(s.invoice_date AS DATE) AS full_date
                    FROM dbo.{stage_table} s
                    WHERE NOT EXISTS (
                        SELECT 1
                        FROM dbo.etl_processed_rows h
                        WHERE h.source_row_hash = s.source_row_hash
                    )
                ) d
                WHERE NOT EXISTS (
                    SELECT 1
                    FROM dbo.dim_date dd
                    WHERE dd.full_date = d.full_date
                );
            """)
        )

        # 8. Insertar nuevas transacciones
        resultado = conn.execute(
            text(f"""
                INSERT INTO dbo.fact_transactions (
                    invoice_id,
                    product_key,
                    customer_key,
                    country_key,
                    date_key,
                    invoice_date,
                    quantity,
                    unit_price,
                    total_amount,
                    transaction_type
                )
                SELECT
                    s.invoice_id,
                    p.product_key,
                    COALESCE(
                        c.customer_key,
                        unknown_customer.customer_key
                    ),
                    co.country_key,
                    d.date_key,
                    s.invoice_date,
                    s.quantity,
                    s.unit_price,
                    s.total_amount,
                    s.transaction_type

                FROM dbo.{stage_table} s

                INNER JOIN dbo.dim_product p
                    ON p.product_id = s.product_id

                LEFT JOIN dbo.dim_customer c
                    ON c.customer_id = s.customer_id

                CROSS JOIN (
                    SELECT customer_key
                    FROM dbo.dim_customer
                    WHERE customer_id IS NULL
                ) unknown_customer

                INNER JOIN dbo.dim_country co
                    ON co.country = s.country

                INNER JOIN dbo.dim_date d
                    ON d.full_date = CAST(s.invoice_date AS DATE)

                WHERE NOT EXISTS (
                    SELECT 1
                    FROM dbo.etl_processed_rows h
                    WHERE h.source_row_hash = s.source_row_hash
                );
            """)
        )

        transacciones_insertadas = resultado.rowcount

        if transacciones_insertadas != nuevos:
            raise RuntimeError(
                "La cantidad de transacciones insertadas "
                "no coincide con las nuevas identificadas."
            )

        # 9. Registrar hashes de las nuevas transacciones
        conn.execute(
            text(f"""
                INSERT INTO dbo.etl_processed_rows (
                    source_row_hash,
                    source_file
                )
                SELECT
                    s.source_row_hash,
                    :source_file
                FROM dbo.{stage_table} s
                WHERE NOT EXISTS (
                    SELECT 1
                    FROM dbo.etl_processed_rows h
                    WHERE h.source_row_hash = s.source_row_hash
                );
            """),
            {"source_file": FILE_PATH.name}
        )

        # 10. Verificar registros del control
        hashes_registrados = conn.execute(
            text(f"""
                SELECT COUNT_BIG(*)
                FROM dbo.etl_processed_rows h
                INNER JOIN dbo.{stage_table} s
                    ON s.source_row_hash = h.source_row_hash
                WHERE NOT EXISTS (
                    SELECT 1
                    FROM dbo.etl_processed_rows h2
                    WHERE h2.source_row_hash = s.source_row_hash
                    AND h2.source_file = :source_file
                )
            """),
            {"source_file": FILE_PATH.name}
        ).scalar()

        # El control se valida por cantidad total insertada
        total_fact = conn.execute(
            text("SELECT COUNT_BIG(*) FROM dbo.fact_transactions")
        ).scalar()

        total_control = conn.execute(
            text("SELECT COUNT_BIG(*) FROM dbo.etl_processed_rows")
        ).scalar()

        if total_control < total_fact:
            raise RuntimeError(
                "El control de hashes presenta menos registros "
                "que la tabla de hechos."
            )

        # 11. Eliminar staging
        conn.execute(
            text(f"DROP TABLE dbo.{stage_table}")
        )

    print("\n===== CARGA INCREMENTAL FINALIZADA =====")
    print(f"Transacciones nuevas: {transacciones_insertadas:,}")
    print(f"Total en fact_transactions: {total_fact:,}")
    print(f"Total de hashes registrados: {total_control:,}")
    print("Data Warehouse actualizado correctamente.")


if __name__ == "__main__":
    cargar_incremental()
