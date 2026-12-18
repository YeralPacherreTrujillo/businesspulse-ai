from pathlib import Path

from sqlalchemy import text

from database import engine

SQL_FILE = Path(__file__).resolve().parent.parent / "sql" / "13_refresh_customer_rfm.sql"

if __name__ == "__main__":
    # Una sola transaccion: si algo falla, la tabla queda como estaba
    with engine.begin() as conn:
        conn.exec_driver_sql(SQL_FILE.read_text(encoding="utf-8"))
        total = conn.execute(text("SELECT COUNT(*) FROM dbo.customer_rfm")).scalar()
        segments = conn.execute(text("""
            SELECT customer_segment, COUNT(*) AS n
            FROM dbo.customer_rfm
            GROUP BY customer_segment ORDER BY n DESC
        """)).fetchall()

    print(f"customer_rfm actualizada: {total:,} clientes")
    for name, n in segments:
        print(f"  {name}: {n:,}")