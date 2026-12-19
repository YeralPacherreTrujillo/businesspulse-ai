# BusinessPulse AI

Plataforma de análisis para comercio minorista: transforma archivos de ventas en un Data Warehouse, indicadores de negocio, pronóstico de ingresos, detección de anomalías, segmentación de clientes y un resumen ejecutivo generado con IA.

> **Estado:** en desarrollo. El pipeline y los dashboards funcionan de punta a punta con el dataset Online Retail II. Próximos pasos: aplicación web y soporte para otros formatos de datos (ver Hoja de ruta).

## Qué hace

- **ETL incremental:** limpia los datos, identifica cada transacción con un hash SHA-256 y carga solo lo nuevo, sin duplicar. Se probó volviendo a cargar el mismo archivo: detectó 0 transacciones nuevas.
- **Data Warehouse en SQL Server:** modelo dimensional (hechos y dimensiones de producto, cliente, país y fecha).
- **Segmentación RFM** de 5,878 clientes en siete segmentos.
- **Pronóstico de ingresos netos** a 28 días con un ensamble Ridge + HistGradientBoosting.
- **Detección de anomalías** en el ingreso diario, comparando contra lo esperado por el modelo.
- **Clusters K-Means** (k=4) para contrastar con el RFM.
- **Resumen ejecutivo con IA (Gemini):** redacta sobre cifras calculadas en SQL y verifica que cada número del texto exista en los datos.
- **Dashboards en Power BI** (7 páginas): Executive Overview, Product Analytics, Customer Intelligence, Sales Forecast, Anomalies, Customer Clusters y AI Insights.
- **Orquestador:** un solo comando ejecuta toda la cadena y se detiene si un paso crítico falla.

## Arquitectura

```mermaid
flowchart LR
    A[Excel o CSV en data/inbox] --> B[Validación y limpieza]
    B --> C[Carga incremental por hash]
    C --> D[(SQL Server)]
    D --> E[RFM]
    D --> F[Pronóstico]
    D --> G[Anomalías]
    E --> H[Clusters K-Means]
    F --> I[Resumen con IA]
    G --> I
    H --> I
    I --> D
    D --> J[Power BI]
```

## Resultados y límites

| Componente | Resultado | Límite a tener en cuenta |
|---|---|---|
| Pronóstico a 28 días | Error diario (WAPE) de 27.2 %, frente a 35.3 % del mejor baseline: unos 23 % menos de error absoluto (validación rolling, 13 cortes) | El error diario sigue siendo alto: los pedidos mayoristas mueven el total de un día. El modelo no conoce feriados |
| Anomalías | 8 de 304 días marcados (puntaje robusto \|z\| > 3) | Es una pista para revisar, no una explicación de la causa |
| Clusters K-Means | El 20.5 % de los clientes concentra el 74.0 % de los ingresos | Silueta de 0.37: valida y simplifica el RFM, pero no hay grupos naturalmente separados |
| Resumen con IA | Las cifras se comprueban automáticamente | La comprobación no detecta razonamientos débiles: requiere revisión humana |

![Pronóstico de ingresos netos](reports/sales_forecast.png)
![Anomalías en el ingreso diario](reports/sales_anomalies.png)

## Datos

Dataset **Online Retail II** del [UCI Machine Learning Repository](https://archive.ics.uci.edu/dataset/502/online+retail+ii), publicado bajo licencia CC BY 4.0. Crédito: Chen, D. (2012). *Online Retail II*. UCI Machine Learning Repository.

Contiene 1,067,371 registros originales (1,033,036 tras limpiar), de diciembre de 2009 a diciembre de 2011, 5,878 clientes identificados y 43 países, con importes en libras (GBP). Los datos **no están en el repositorio**: descarga el archivo y colócalo en `data/online_retail_II.xlsx`.

## Cómo ejecutarlo

**Requisitos:** Python 3.14.7, SQL Server (se usó Express) con autenticación de Windows, un driver ODBC para SQL Server y, opcionalmente, Power BI Desktop y una clave de la API de Gemini.

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Copia `.env.example` como `.env` y completa el servidor, la base de datos, el driver y, si usarás el resumen con IA, `GEMINI_API_KEY` y `GEMINI_MODEL`.

**Scripts de SQL** (carpeta `sql/`): se ejecutan en SQL Server Management Studio los de esquema, vistas y RFM (`01` a `06`, `08`, `12` y `14`). Los que crean tablas de resultados (`07`, `09`, `10`, `11` y `13`) los ejecuta Python automáticamente.

**Carga inicial** (una sola vez): `python src/clean_data.py`, `python src/load_data.py` y `python src/seed_etl_history.py`.

**Uso diario:** deja el archivo nuevo, con las mismas columnas del original y solo transacciones nuevas, en `data/inbox/` y ejecuta:

```bash
python src/run_pipeline.py
```

Sin archivos en la carpeta, no hace nada. Con un archivo, lo valida, lo carga, refresca el RFM y regenera pronóstico, anomalías, clusters y resumen. Los archivos procesados pasan a `data/archive/` y los que fallan a `data/failed/`. Opciones: `--skip-etl` (solo regenera los modelos) y `--no-ai` (omite Gemini).

## Estructura

```text
src/          ETL, carga incremental, modelos y orquestador
sql/          esquema, vistas, tablas de resultados y refrescos
dashboards/   BusinessPulse_AI.pbix
reports/      gráficos generados
data/         datos locales (no se versionan)
```

## Privacidad y licencias

- A Gemini solo se envían agregados (totales, porcentajes y fechas), nunca facturas ni identificadores de clientes.
- Con la cuota gratuita de la API, Google puede usar el contenido para mejorar sus productos. Para datos reales de un cliente conviene la capa de pago y revisar sus términos vigentes.
- SQL Server Express es gratuito para uso comercial con límites de tamaño. Compartir informes de Power BI exige licencias de pago, y por eso la entrega a terceros se planea con una aplicación web.

## Hoja de ruta

- [x] ETL incremental y Data Warehouse
- [x] RFM, pronóstico, anomalías y clusters
- [x] Resumen ejecutivo con IA
- [x] Dashboards en Power BI
- [x] Orquestador y carpeta de entrada
- [ ] Aplicación web (subir archivos y ver resultados)
- [ ] Mapeo de columnas para otros formatos de datos
- [ ] Autenticación SQL y despliegue con Docker
- [ ] Pruebas automáticas