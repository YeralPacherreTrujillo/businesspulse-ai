import json
import os
import re
import sys
import time
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from google import genai
from google.genai import types
from sqlalchemy import text

from database import engine

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")
DDL_FILE = BASE_DIR / "sql" / "11_create_ai_insights.sql"

FALLBACK_MODELS = ["gemini-3.7-flash", "gemini-3.6-flash", "gemini-2.5-flash"]
WAITS = [0, 5, 15]
VALIDATION_WAPE = "27.2%"  # validacion rolling a 28 dias (forecast_horizon.py)

SYSTEM = """Eres un analista de negocio que redacta para la gerencia de un comercio minorista.
REGLAS ESTRICTAS:
- Usa SOLO las cifras del JSON de datos. No calcules ni inventes ninguna otra.
- Copia cada cifra exactamente como aparece (mismo formato, mismos decimales).
- Las causas que propongas son HIPOTESIS a verificar, nunca hechos.
- Los datos son historicos (diciembre 2009 a diciembre 2011). Cita las fechas tal como aparecen y no hables de 'hoy' ni de 'este año'.
- Menciona la incertidumbre del pronostico usando el error tipico que se te da.
- Redacta en espanol, tono sobrio y concreto, sin adornos ni exageraciones.
- El resumen sintetiza que esta pasando, por que importa y que hacer. No repitas en el resumen las cifras de los hallazgos; usa como maximo 4 cifras.
- Cada hallazgo aporta una interpretacion, no solo repite una cifra.
- Cada recomendacion es una accion concreta (verbo + grupo o fecha) e indica con que dato se medira si funciono.
- No uses calificativos de intensidad (critico, alarmante, grave) que los datos no justifiquen.
- Si el promedio pronosticado es menor al de las ultimas 4 semanas, explicalo con la estacionalidad de la nota.
- No relaciones una anomalia puntual con el error del pronostico.
- ticket_promedio_aprox es aproximado: el conteo incluye facturas de cancelacion.
- No inventes fechas. No propongas fechas limite absolutas; usa plazos relativos (por ejemplo "durante la ventana de pronostico").
- No hables de margen, rentabilidad ni flujo de caja: no hay datos de costos. Las cancelaciones afectan los ingresos netos.
- Solo afirma un cambio de comportamiento de un grupo si los datos lo muestran (recencia, frecuencia o gasto); si no, plantealo como hipotesis.
- La variacion contra el mismo periodo del ano anterior se llama asi; no la llames crecimiento reciente ni mensual.
- Cada vez que cites el total pronosticado, indica junto a el los dias operativos que cubre y aclara que no es comparable con el total de las ultimas 4 semanas (distinta cantidad de dias). Para comparar usa el promedio por dia operativo.
- La diferencia entre promedios por dia operativo se explica por la estacionalidad de la ventana, no por los dias no operativos.
- No recomiendes mantener estable una concentracion que describas como riesgo; recomienda protegerla o reducir la dependencia.
- Las metricas de exito deben poder medirse dentro de la ventana de pronostico; no uses acumulados historicos.
- Cada hallazgo tiene maximo 2 oraciones. Si citas el ticket promedio, escribe solo "aprox." sin explicar el metodo.
- La metrica de exito de una accion dirigida a un grupo debe ser una cifra de ese mismo grupo (su porcentaje de ingresos, sus dias desde la ultima compra, sus compras por cliente). El promedio por dia operativo del pronostico es de toda la empresa: no lo uses como meta de un grupo ni de una accion.
- Reactivacion solo para grupos con dias desde la ultima compra mayores a 90 (Lapsing Mid-Value y Lost / One-time). A los grupos recientes se les propone aumentar la frecuencia de compra.
- No relaciones devoluciones o cancelaciones con un grupo de clientes: los datos de cancelaciones no estan separados por grupo. Las acciones sobre cancelaciones son de proceso o de revision, a nivel de toda la empresa.
- Al citar el total pronosticado en el resumen, escribe "(15 dias operativos)" a continuacion.
- No uses adverbios de intensidad (severamente, gravemente, fuertemente).
- Escribe en español correcto, con tildes y eñes (por ejemplo: año, días, pronóstico, estacionalidad).
- El error típico diario de validación mide cuánto se equivoca el modelo en un día cualquiera. No lo atribuyas a la estacionalidad ni lo presentes como incertidumbre del periodo.
Responde SOLO con un JSON con estas claves:
"titulo": string (maximo 15 palabras),
"resumen": string (maximo 90 palabras),
"hallazgos": lista de 3 a 4 strings,
"riesgos": lista de 2 a 3 strings,
"recomendaciones": lista de 3 strings, cada una ligada a un hallazgo o riesgo."""


def q(sql: str) -> pd.DataFrame:
    with engine.connect() as conn:
        return pd.read_sql(text(sql), conn)


def money(x: float) -> str:
    return f"-£{abs(x):,.0f}" if x < 0 else f"£{x:,.0f}"


def pct(x: float) -> str:
    return f"{x:.1f}%"


def build_facts() -> dict:
    k = q("""
        SELECT
          SUM(CASE WHEN transaction_type = 'sale' THEN total_amount ELSE 0 END) AS gross,
          SUM(CASE WHEN transaction_type = 'cancellation' THEN total_amount ELSE 0 END) AS canc,
          SUM(CASE WHEN transaction_type IN ('sale','cancellation')
                   THEN total_amount ELSE 0 END) AS net
        FROM dbo.fact_transactions
    """).iloc[0]

    daily = q("SELECT full_date, net_revenue FROM dbo.vw_daily_net_revenue")
    s = daily.set_index(pd.to_datetime(daily["full_date"]))["net_revenue"].sort_index()
    last = s.index.max()
    recent = s[last - pd.Timedelta(days=27): last]
    prior = s[last - pd.Timedelta(days=27 + 364): last - pd.Timedelta(days=364)]
    yoy = (recent.sum() / prior.sum() - 1) * 100

    fc = q("""
        SELECT forecast_date, forecast_value
        FROM dbo.sales_forecast
        WHERE generated_on = (SELECT MAX(generated_on) FROM dbo.sales_forecast)
    """)
    fc_avg = fc["forecast_value"].mean()
    rec_avg = recent.mean()

    an = q("""
        SELECT anomaly_date, anomaly_type, actual_revenue, expected_revenue,
               total_orders, cancel_pct, avg_order_value
        FROM dbo.sales_anomalies WHERE is_anomaly = 1 ORDER BY anomaly_date
    """)
    anomalies = [
        {
            "fecha": str(r.anomaly_date)[:10],
            "tipo": {"spike": "pico", "drop": "caida",
                     "negative_net": "ingreso neto negativo"}[r.anomaly_type],
            "ingreso_real": money(r.actual_revenue),
            "ingreso_esperado": money(r.expected_revenue),
            "pedidos": int(r.total_orders),
            "ticket_promedio_aprox": money(r.avg_order_value) if pd.notna(r.avg_order_value) else "n/d",
            "cancelaciones_sobre_ventas": pct(abs(r.cancel_pct)) if pd.notna(r.cancel_pct) else "n/d",
        }
        for r in an.itertuples()
    ]

    cl = q("""
        SELECT c.cluster_id, c.cluster_name, r.recency, r.frequency, r.monetary
        FROM dbo.customer_clusters c
        JOIN dbo.customer_rfm r ON r.customer_id = c.customer_id
    """)
    tot_c, tot_i = len(cl), cl["monetary"].sum()
    clusters = []
    for (cid, name), g in cl.groupby(["cluster_id", "cluster_name"]):
        clusters.append({
            "grupo": name,
            "clientes": f"{len(g):,}",
            "porcentaje_de_clientes": pct(len(g) / tot_c * 100),
            "porcentaje_de_ingresos": pct(g["monetary"].sum() / tot_i * 100),
            "dias_desde_ultima_compra_mediana": f"{g['recency'].median():.0f}",
            "compras_por_cliente_mediana": f"{g['frequency'].median():.0f}",
            "gasto_por_cliente_mediana": money(g["monetary"].median()),
        })

    return {
        "periodo_de_datos": f"{s.index.min():%Y-%m-%d} a {last:%Y-%m-%d} (moneda: libras, GBP)",
        "ingresos_historicos": {
            "ingresos_brutos": money(k.gross),
            "cancelaciones": money(-k.canc),
            "ingresos_netos": money(k.net),
            "tasa_de_cancelacion": pct(-k.canc / k.gross * 100),
        },
        "tendencia_reciente": {
            "ventana": f"{recent.index.min():%Y-%m-%d} a {recent.index.max():%Y-%m-%d}",
            "ingreso_neto_ventana": money(recent.sum()),
            "variacion_vs_mismo_periodo_del_ano_anterior": pct(yoy),
            "promedio_por_dia_operativo": money(rec_avg),
        },
        "pronostico": {
            "ventana": f"{fc['forecast_date'].min()} a {fc['forecast_date'].max()}",
            "dias_operativos_pronosticados": int(len(fc)),
            "total_pronosticado": money(fc["forecast_value"].sum()),
            "promedio_por_dia_operativo": money(fc_avg),
            "error_tipico_diario_de_validacion": VALIDATION_WAPE,
            "nota": ("No incluye sabados ni el cierre navideno; el modelo no conoce "
                     "feriados. La ventana cubre la segunda mitad de diciembre y "
                     "principios de enero, periodo historicamente mas bajo que "
                     "noviembre, por lo que el promedio es menor que el de las "
                     "ultimas 4 semanas por estacionalidad, no necesariamente por "
                     "deterioro del negocio."),
        },
        "anomalias_detectadas": anomalies,
        "clientes_por_grupo": clusters,
    }


def generate(facts: dict, preferred: str) -> tuple[dict, str]:
    client = genai.Client(
        api_key=os.environ["GEMINI_API_KEY"],
        http_options=types.HttpOptions(timeout=60_000),  # milisegundos
    )
    config = types.GenerateContentConfig(
        system_instruction=SYSTEM,
        response_mime_type="application/json",
        temperature=0.2,
    )
    prompt = "DATOS:\n" + json.dumps(facts, ensure_ascii=False, indent=2)
    models = list(dict.fromkeys([preferred, *FALLBACK_MODELS]))

    for model in models:
        for wait in WAITS:
            if wait:
                time.sleep(wait)
            print(f"Llamando a {model}...", flush=True)
            try:
                resp = client.models.generate_content(
                    model=model, contents=prompt, config=config)
                data = json.loads(resp.text)
                need = {"titulo", "resumen", "hallazgos", "riesgos", "recomendaciones"}
                if not need <= data.keys():
                    raise ValueError(f"Faltan claves: {need - data.keys()}")
                return data, model
            except Exception as err:
                print(f"{model} (espera {wait}s): {type(err).__name__} - "
                      f"{str(err)[:100]}")
    raise SystemExit("Ningun modelo respondio. Intenta de nuevo mas tarde.")


NUM = re.compile(r"\d[\d.,]*")


def digits(token: str) -> str:
    return re.sub(r"\D", "", token)


def allowed_numbers(facts: dict) -> set[str]:
    allowed = set()
    for tok in NUM.findall(json.dumps(facts, ensure_ascii=False)):
        tok = tok.rstrip(".,")
        allowed.add(digits(tok))
        if re.fullmatch(r"\d+\.0+", tok):  # 74.0 tambien se acepta como 74
            allowed.add(digits(tok.split(".")[0]))
    return allowed

DATE = re.compile(r"\d{4}-\d{2}-\d{2}")

def unverified_numbers(output: dict, facts: dict) -> list[str]:
    allowed = allowed_numbers(facts)
    allowed_dates = set(DATE.findall(json.dumps(facts, ensure_ascii=False)))
    body = json.dumps(output, ensure_ascii=False)

    bad = set(DATE.findall(body)) - allowed_dates  # fechas que no estan en los datos
    body = DATE.sub(" ", body)                     # las fechas ya se revisaron
    for tok in NUM.findall(body):
        tok = tok.rstrip(".,")
        d = digits(tok)
        if d and int(d) > 10 and d not in allowed:
            bad.add(tok)
    return sorted(bad)


def bullets(items: list) -> str:
    return "\n".join(f"• {i}" for i in items)


if __name__ == "__main__":
    save = "--save" in sys.argv
    facts = build_facts()
    print("Datos enviados a Gemini (solo agregados):")
    print(json.dumps(facts, ensure_ascii=False, indent=2)[:1500], "...\n")

    out, used_model = generate(facts, os.environ["GEMINI_MODEL"])
    bad = unverified_numbers(out, facts)

    print(f"=== {out['titulo']} ===  (modelo: {used_model})\n")
    print(out["resumen"], "\n")
    print("Hallazgos:\n" + bullets(out["hallazgos"]), "\n")
    print("Riesgos:\n" + bullets(out["riesgos"]), "\n")
    print("Recomendaciones:\n" + bullets(out["recomendaciones"]), "\n")

    if bad:
        print(f"AVISO: numeros del texto que NO estan en los datos: {bad}")
    else:
        print("Verificacion: todas las cifras del texto estan en los datos.")

    auto = "--auto" in sys.argv
    if auto or input("\n¿Guardar este resumen en SQL Server? (s/n): ").strip().lower() == "s":
        with engine.begin() as conn:
            conn.exec_driver_sql(DDL_FILE.read_text(encoding="utf-8"))
            conn.execute(text("""
                INSERT INTO dbo.ai_insights
                  (model, headline, summary, findings, risks, recommendations,
                   numbers_verified, unverified_numbers, facts_json)
                VALUES (:model, :h, :s, :f, :r, :rec, :ok, :bad, :facts)
            """), {
                "model": used_model, "h": out["titulo"][:300],
                "s": out["resumen"], "f": bullets(out["hallazgos"]),
                "r": bullets(out["riesgos"]), "rec": bullets(out["recomendaciones"]),
                "ok": not bad, "bad": ", ".join(bad)[:500] or None,
                "facts": json.dumps(facts, ensure_ascii=False),
            })
        print("\nGuardado en dbo.ai_insights.")
    else:
        print("\nNo se guardo nada.")