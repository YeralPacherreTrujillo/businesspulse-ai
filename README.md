# BusinessPulse AI

Solución de análisis empresarial que transforma datos de ventas en información para la toma de decisiones: ETL incremental, Data Warehouse en SQL Server, dashboards en Power BI, análisis RFM de clientes y pronóstico de ingresos con Machine Learning.

> **Estado:** desarrollo en progreso.

## Qué incluye hoy

- **Limpieza y ETL** con Python y Pandas: duplicados, valores faltantes, clasificación de ventas, cancelaciones y ajustes, e identificador hash SHA-256 por transacción.
- **Data Warehouse** dimensional en SQL Server (`BusinessPulseDB`): una tabla de hechos y cuatro dimensiones (producto, cliente, país y fecha).
- **ETL incremental** con control de hashes: detecta solo las transacciones nuevas, las inserta dentro de una transacción SQL y no duplica lo ya cargado.
- **KPIs en SQL:** ingresos brutos y netos, pedidos, ticket promedio, tasa de cancelación, y análisis por producto, cliente, país y periodo.
- **Segmentación RFM** de 5,878 clientes en siete segmentos.
- **Dashboards en Power BI** (4 páginas): Executive Overview, Product Analytics, Customer Intelligence y Sales Forecast.
- **Pronóstico de ingresos netos** a 28 días.

## Pronóstico de ventas

Modelo de ensamble (Ridge + HistGradientBoosting) con variables de calendario: día de la semana, estacionalidad anual y niveles recientes de ventas.

| | |
|---|---|
| Horizonte | 28 días |
| Validación | rolling, 13 cortes de 28 días |
| Error (WAPE) a 28 días | 27.2 % |
| Mejora frente al mejor baseline | ~23 % menos de error absoluto |

El error diario es alto porque los pedidos mayoristas irregulares mueven el total de un día completo. Los resultados se guardan en `dbo.sales_forecast`, con un rango del 80 % calculado de forma empírica a partir de la validación.

![Pronóstico de ingresos netos](reports/sales_forecast.png)

## Datos

Se usa el dataset **Online Retail II** del [UCI Machine Learning Repository](https://archive.ics.uci.edu/dataset/502/online+retail+ii): 1,067,371 registros originales (1,033,036 tras la limpieza), de diciembre de 2009 a diciembre de 2011, 5,878 clientes identificados, 5,131 productos y 43 países, con importes en libras esterlinas (GBP).

Los datos **no están incluidos en el repositorio**. Descarga el archivo y colócalo en `data/online_retail_II.xlsx`.

## Tecnologías

Python, Pandas, scikit-learn, SQLAlchemy, PyODBC, SQL Server, Power BI (DAX), Git.

## Estructura

```text
BusinessPulse-AI/
├── src/          # ETL, carga incremental y modelos de pronóstico
├── sql/          # esquema, vistas, KPIs, RFM y tablas de control
├── dashboards/   # BusinessPulse_AI.pbix
├── reports/      # gráficos generados
├── models/
├── automation/
└── requirements.txt
```

## Cómo ejecutarlo

**Requisitos:** Python 3.14.7 o superior, SQL Server (se usó Express) con autenticación de Windows, un driver ODBC para SQL Server y Power BI Desktop.

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Copia `.env.example` como `.env` y completa el servidor, la base de datos y el driver.

Limpieza de datos y carga del Data Warehouse:

```bash
python src/clean_data.py
# Crear la base y ejecutar los scripts de sql/ en orden numérico
python src/load_data.py          # carga inicial, ejecutar solo una vez
python src/seed_etl_history.py   # registra los hashes históricos
```

Carga incremental de datos nuevos:

```bash
python src/load_incremental.py
```

Pronóstico de ventas:

```bash
python src/extract_daily_revenue.py
python src/forecast_final.py
python src/save_forecast.py
```

## Hoja de ruta

- [x] Limpieza, Data Warehouse, KPIs y RFM
- [x] ETL incremental
- [x] Dashboards en Power BI
- [x] Pronóstico de ventas
- [ ] Detección de anomalías
- [ ] Segmentación de clientes con K-Means
- [ ] Recomendaciones con IA generativa (Gemini)
- [ ] Automatización con n8n
- [ ] Interfaz web para subir archivos y consultar resultados