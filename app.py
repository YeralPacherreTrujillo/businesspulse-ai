import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from sqlalchemy import text

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
from database import engine  # noqa: E402

VALIDATION_WAPE = "27.2%"  # validacion rolling a 28 dias (src/forecast_horizon.py)
TYPE_LABELS = {"spike": "Pico", "drop": "Caída", "negative_net": "Ingreso neto negativo"}

st.set_page_config(page_title="BusinessPulse AI", page_icon="📈", layout="wide")


@st.cache_data(ttl=300, show_spinner=False)
def q(sql: str) -> pd.DataFrame:
    with engine.connect() as conn:
        return pd.read_sql(text(sql), conn)


def money(x: float) -> str:
    return f"-£{abs(x):,.0f}" if x < 0 else f"£{x:,.0f}"


def na_or(value, fmt) -> str:
    return "n/d" if pd.isna(value) else fmt(value)


with st.sidebar:
    st.title("BusinessPulse AI")
    st.caption("ETL, Data Warehouse, pronóstico, anomalías y clusters para comercio minorista.")
    if st.button("Actualizar datos"):
        st.cache_data.clear()
        st.rerun()
    st.caption("Aplicación de solo lectura: no modifica la base de datos.")

try:
    q("SELECT 1 AS ok")
except Exception as err:
    st.error("No se pudo conectar con SQL Server. Comprueba que el servicio esté en "
             "marcha y que el archivo .env esté configurado.")
    with st.expander("Detalle técnico"):
        st.code(f"{type(err).__name__}: {str(err)[:300]}")
    st.stop()

st.title("BusinessPulse AI")
st.caption("Retail Business Intelligence · dataset Online Retail II (UCI, CC BY 4.0)")

tab_sum, tab_fc, tab_an, tab_cl, tab_pr = st.tabs(
    ["Resumen", "Pronóstico", "Anomalías", "Clientes", "Productos"]
)

# ---------------------------------------------------------------- Resumen
with tab_sum:
    k = q("""
        SELECT
          SUM(CASE WHEN transaction_type = 'sale' THEN total_amount ELSE 0 END) AS gross,
          SUM(CASE WHEN transaction_type = 'cancellation' THEN total_amount ELSE 0 END) AS canc,
          SUM(CASE WHEN transaction_type IN ('sale','cancellation')
                   THEN total_amount ELSE 0 END) AS net
        FROM dbo.fact_transactions
    """).iloc[0]
    n_cust = int(q("SELECT COUNT(*) AS n FROM dbo.customer_rfm")["n"].iloc[0])
    last = q("SELECT MAX(invoice_date) AS d FROM dbo.fact_transactions")["d"].iloc[0]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Ingresos netos", money(k["net"]))
    c2.metric("Ingresos brutos", money(k["gross"]))
    c3.metric("Tasa de cancelación", f"{-k['canc'] / k['gross'] * 100:.1f}%")
    c4.metric("Clientes identificados", f"{n_cust:,}")
    st.caption(f"Datos hasta {pd.to_datetime(last):%Y-%m-%d %H:%M}")

    st.subheader("Resumen ejecutivo")
    ins = q("SELECT * FROM dbo.vw_latest_ai_insight ORDER BY section_order, item_no")
    if ins.empty:
        st.info("Todavía no hay un resumen guardado. Ejecuta el pipeline.")
    else:
        head = ins.iloc[0]
        st.warning("Generado por IA (Gemini) a partir de cifras calculadas en SQL Server. "
                   "Pendiente de revisión humana: las cifras se verifican automáticamente, "
                   "pero la interpretación puede contener errores.")
        st.markdown(f"**{head['headline']}**")
        st.caption(f"{head['verification']} · modelo {head['model']} · generado "
                   f"{pd.to_datetime(head['generated_at']):%Y-%m-%d %H:%M} UTC")
        for _, grp in ins.groupby("section_order", sort=True):
            st.markdown(f"**{grp['section'].iloc[0]}**")
            for item in grp.sort_values("item_no")["item"]:
                st.markdown(item)

# -------------------------------------------------------------- Pronóstico
with tab_fc:
    fc = q("""
        SELECT forecast_date, forecast_value, lower_80, upper_80, generated_on
        FROM dbo.sales_forecast
        WHERE generated_on = (SELECT MAX(generated_on) FROM dbo.sales_forecast)
        ORDER BY forecast_date
    """)
    hist = q("SELECT full_date, net_revenue FROM dbo.vw_daily_net_revenue ORDER BY full_date")
    if fc.empty:
        st.info("Todavía no hay un pronóstico guardado. Ejecuta el pipeline.")
    else:
        hist["full_date"] = pd.to_datetime(hist["full_date"])
        fc["forecast_date"] = pd.to_datetime(fc["forecast_date"])
        last_day = hist["full_date"].max()
        recent28 = hist[hist["full_date"] > last_day - pd.Timedelta(days=28)]

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Total pronosticado", money(fc["forecast_value"].sum()))
        c2.metric("Días operativos pronosticados", len(fc))
        c3.metric("Promedio por día operativo (pronóstico)", money(fc["forecast_value"].mean()))
        c4.metric("Promedio por día operativo (últimas 4 semanas)",
                  money(recent28["net_revenue"].mean()))
        st.caption("El total cubre solo días operativos (sin sábados ni cierre navideño) y no es "
                   "comparable con el de otros periodos. Para comparar, usa el promedio por día. "
                   "La baja frente a las últimas semanas responde a la estacionalidad de fin de "
                   "diciembre y principios de enero.")

        days = st.slider("Días de historia a mostrar", 30, 365, 90)
        shown = hist[hist["full_date"] > last_day - pd.Timedelta(days=days)]

        fig = go.Figure()
        fig.add_trace(go.Scatter(x=shown["full_date"], y=shown["net_revenue"],
                                 name="Real", mode="lines"))
        fig.add_trace(go.Scatter(x=fc["forecast_date"], y=fc["upper_80"], mode="lines",
                                 line=dict(width=0), showlegend=False, hoverinfo="skip"))
        fig.add_trace(go.Scatter(x=fc["forecast_date"], y=fc["lower_80"], mode="lines",
                                 line=dict(width=0), fill="tonexty", name="Rango 80%",
                                 fillcolor="rgba(255,127,14,0.2)", hoverinfo="skip"))
        fig.add_trace(go.Scatter(x=fc["forecast_date"], y=fc["forecast_value"],
                                 name="Pronóstico", mode="lines+markers",
                                 line=dict(color="#ff7f0e")))
        fig.update_layout(yaxis_title="Ingreso neto diario (GBP)",
                          legend=dict(orientation="h"), margin=dict(l=0, r=0, t=30, b=0))
        st.plotly_chart(fig)

        st.caption(f"Ensamble Ridge + HistGradientBoosting · error típico diario de validación: "
                   f"{VALIDATION_WAPE} · generado el {pd.to_datetime(fc['generated_on'].iloc[0]).date()}")
        st.dataframe(pd.DataFrame({
            "Fecha": fc["forecast_date"].dt.strftime("%Y-%m-%d"),
            "Pronóstico": fc["forecast_value"].map(money),
            "Mínimo (80%)": fc["lower_80"].map(money),
            "Máximo (80%)": fc["upper_80"].map(money),
        }), hide_index=True)

# --------------------------------------------------------------- Anomalías
with tab_an:
    an = q("""
        SELECT anomaly_date, actual_revenue, expected_revenue, anomaly_type, is_anomaly,
               total_orders, cancel_pct, avg_order_value
        FROM dbo.sales_anomalies ORDER BY anomaly_date
    """)
    if an.empty:
        st.info("Todavía no hay anomalías guardadas. Ejecuta el pipeline.")
    else:
        an["anomaly_date"] = pd.to_datetime(an["anomaly_date"])
        an["is_anomaly"] = an["is_anomaly"].astype(bool)
        flagged = an[an["is_anomaly"]]

        c1, c2, c3, c4, c5 = st.columns(5)
        c1.metric("Días evaluados", len(an))
        c2.metric("Días marcados", len(flagged))
        c3.metric("Picos", int((flagged["anomaly_type"] == "spike").sum()))
        c4.metric("Caídas", int((flagged["anomaly_type"] == "drop").sum()))
        c5.metric("Ingresos negativos", int((flagged["anomaly_type"] == "negative_net").sum()))

        fig = go.Figure()
        fig.add_trace(go.Scatter(x=an["anomaly_date"], y=an["actual_revenue"],
                                 name="Ingreso real", mode="lines"))
        fig.add_trace(go.Scatter(x=an["anomaly_date"], y=an["expected_revenue"],
                                 name="Esperado (modelo)", mode="lines", opacity=0.7))
        fig.add_trace(go.Scatter(x=flagged["anomaly_date"], y=flagged["actual_revenue"],
                                 name="Marcados", mode="markers",
                                 marker=dict(color="red", size=9)))
        fig.update_layout(yaxis_title="Ingreso neto diario (GBP)",
                          legend=dict(orientation="h"), margin=dict(l=0, r=0, t=30, b=0))
        st.plotly_chart(fig)

        st.caption("Un día se marca cuando su ingreso se aleja más de 3 desviaciones robustas de lo "
                   "esperado para ese día de la semana y época del año. Es una pista para revisar, no "
                   "una explicación. El modelo no conoce los feriados.")
        st.dataframe(pd.DataFrame({
            "Fecha": flagged["anomaly_date"].dt.strftime("%Y-%m-%d"),
            "Tipo": flagged["anomaly_type"].map(TYPE_LABELS),
            "Ingreso real": flagged["actual_revenue"].map(money),
            "Ingreso esperado": flagged["expected_revenue"].map(money),
            "Pedidos": flagged["total_orders"],
            "Cancelaciones sobre ventas": flagged["cancel_pct"].map(
                lambda v: na_or(v, lambda x: f"{abs(x):.1f}%")),
            "Ticket promedio (aprox.)": flagged["avg_order_value"].map(
                lambda v: na_or(v, money)),
        }), hide_index=True)

# ---------------------------------------------------------------- Clientes
with tab_cl:
    cl = q("""
        SELECT c.customer_id, c.cluster_id, c.cluster_name, c.rfm_segment,
               r.recency, r.frequency, r.monetary
        FROM dbo.customer_clusters c
        JOIN dbo.customer_rfm r ON r.customer_id = c.customer_id
    """)
    if cl.empty:
        st.info("Todavía no hay clusters guardados. Ejecuta el pipeline.")
    else:
        order = (cl[["cluster_id", "cluster_name"]].drop_duplicates()
                 .sort_values("cluster_id")["cluster_name"].tolist())
        g = cl.groupby("cluster_name")
        prof = pd.DataFrame({
            "Clientes": g.size(),
            "% de clientes": g.size() / len(cl) * 100,
            "% de ingresos": g["monetary"].sum() / cl["monetary"].sum() * 100,
            "Días desde la última compra (mediana)": g["recency"].median(),
            "Compras por cliente (mediana)": g["frequency"].median(),
            "Gasto por cliente (mediana)": g["monetary"].median(),
        }).loc[order]

        top = prof.iloc[0]
        st.metric(f"{order[0]}: clientes → ingresos",
                  f"{top['% de clientes']:.1f}% → {top['% de ingresos']:.1f}%")

        share = (prof[["% de ingresos", "% de clientes"]].reset_index()
                 .melt(id_vars="cluster_name", var_name="Métrica", value_name="Porcentaje"))
        fig = px.bar(share, x="cluster_name", y="Porcentaje", color="Métrica", barmode="group",
                     category_orders={"cluster_name": order}, labels={"cluster_name": "Grupo"})
        fig.update_layout(legend=dict(orientation="h"), margin=dict(l=0, r=0, t=30, b=0))
        st.plotly_chart(fig)

        st.dataframe(prof.style.format({
            "Clientes": "{:,.0f}", "% de clientes": "{:.1f}%", "% de ingresos": "{:.1f}%",
            "Días desde la última compra (mediana)": "{:.0f}",
            "Compras por cliente (mediana)": "{:.0f}",
            "Gasto por cliente (mediana)": "£{:,.0f}",
        }))

        st.subheader("Segmento RFM contra cluster")
        ct = pd.crosstab(cl["rfm_segment"], cl["cluster_name"])[order]
        st.plotly_chart(px.imshow(ct, text_auto=True, aspect="auto",
                                  color_continuous_scale="Blues",
                                  labels=dict(x="Cluster", y="Segmento RFM", color="Clientes")))
        st.caption("K-Means agrupa por cercanía en recencia, frecuencia y gasto (en escala "
                   "logarítmica). Valida y simplifica el RFM, pero no hay grupos naturalmente "
                   "separados. Los nombres son una interpretación del perfil de cada grupo.")

# --------------------------------------------------------------- Productos
with tab_pr:
    metric = st.radio("Ordenar por", ["Ingresos netos", "Unidades netas"], horizontal=True)
    order_col = {"Ingresos netos": "net_revenue", "Unidades netas": "net_units"}[metric]
    prod = q(f"""
        SELECT TOP 10 p.product_name, SUM(f.total_amount) AS net_revenue,
               SUM(f.quantity) AS net_units
        FROM dbo.fact_transactions f
        JOIN dbo.vw_dim_product p ON p.product_key = f.product_key
        WHERE f.transaction_type IN ('sale', 'cancellation') AND p.is_merchandise = 1
        GROUP BY p.product_name
        ORDER BY {order_col} DESC
    """)
    fig = px.bar(prod, x=order_col, y="product_name", orientation="h",
                 labels={"product_name": "", "net_revenue": "Ingresos netos (GBP)",
                         "net_units": "Unidades netas"})
    fig.update_yaxes(autorange="reversed")
    fig.update_layout(margin=dict(l=0, r=0, t=30, b=0))
    st.plotly_chart(fig)
    st.caption("Solo mercancía (se excluyen envíos, cargos y ajustes), con cifras netas de "
               "cancelaciones. No coincide con los ingresos totales del Resumen, que incluyen "
               "todo lo facturado.")