
from pathlib import Path
import pandas as pd

# Ruta del dataset
BASE_DIR = Path(__file__).resolve().parent.parent
FILE_PATH = BASE_DIR / "data" / "online_retail_II.xlsx"

# Identificar las hojas del archivo Excel
excel = pd.ExcelFile(FILE_PATH)

print("\n===== HOJAS DEL ARCHIVO =====")
print(excel.sheet_names)

# Cargar y unir todas las hojas
df = pd.concat(
    [pd.read_excel(excel, sheet_name=hoja)
     for hoja in excel.sheet_names],
    ignore_index=True
)

# Dimensiones del dataset
print("\n===== DIMENSIONES =====")
print(f"Filas: {df.shape[0]:,}")
print(f"Columnas: {df.shape[1]}")

# Primeros registros
print("\n===== PRIMEROS REGISTROS =====")
print(df.head().to_string())

# Nombres de las columnas
print("\n===== COLUMNAS =====")
print(df.columns.tolist())

# Tipos de datos
print("\n===== TIPOS DE DATOS =====")
print(df.dtypes)

# Valores nulos
print("\n===== VALORES NULOS =====")
print(df.isnull().sum())

# Porcentaje de valores nulos
print("\n===== PORCENTAJE DE NULOS =====")
print((df.isnull().mean() * 100).round(2))

# Registros duplicados
print("\n===== DUPLICADOS =====")
print(df.duplicated().sum())

# Estadísticas descriptivas
print("\n===== ESTADISTICAS DESCRIPTIVAS =====")
print(df.describe())

# Consumo de memoria
print("\n===== CONSUMO DE MEMORIA =====")
memoria = df.memory_usage(deep=True).sum() / 1024**2
print(f"{memoria:.2f} MB")
