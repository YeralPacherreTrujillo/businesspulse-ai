import argparse
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
LOG_DIR = BASE_DIR / "logs"
INBOX = BASE_DIR / "data" / "inbox"
ARCHIVE = BASE_DIR / "data" / "archive"
FAILED = BASE_DIR / "data" / "failed"

REQUIRED_COLUMNS = {"Invoice", "StockCode", "Description", "Quantity",
                    "InvoiceDate", "Price", "Customer ID", "Country"}

# (nombre, comando, critico, es_ia)
COMMON_STEPS = [
    ("Actualizar RFM", ["src/refresh_rfm.py"], True, False),
    ("Serie diaria de ingresos", ["src/extract_daily_revenue.py"], True, False),
    ("Pronostico", ["src/forecast_final.py"], True, False),
    ("Guardar pronostico", ["src/save_forecast.py"], True, False),
    ("Anomalias", ["src/detect_anomalies.py"], True, False),
    ("Guardar anomalias", ["src/save_anomalies.py"], True, False),
    ("Clusters K-Means (k=4)", ["src/cluster_customers.py", "4"], True, False),
    ("Guardar clusters", ["src/save_clusters.py"], True, False),
    ("Resumen con IA", ["src/generate_insights.py", "--auto"], False, True),
]


def run_step(cmd: list[str]) -> tuple[int, str]:
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    try:
        proc = subprocess.run(
            [sys.executable, *cmd], cwd=BASE_DIR, env=env,
            stdin=subprocess.DEVNULL,
            capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=3600,
        )
        return proc.returncode, proc.stdout + proc.stderr
    except subprocess.TimeoutExpired:
        return -1, "Tiempo maximo excedido (60 min)"


def find_inbox_files() -> list[Path]:
    for folder in (INBOX, ARCHIVE, FAILED):
        folder.mkdir(parents=True, exist_ok=True)
    return sorted(
        p for p in INBOX.iterdir()
        if p.is_file() and p.suffix.lower() in {".xlsx", ".csv"}
        and not p.name.startswith("~$")
    )


def validate(path: Path) -> str | None:
    try:
        if path.suffix.lower() == ".csv":
            header = pd.read_csv(path, nrows=0)
        else:
            header = pd.read_excel(path, nrows=0)
    except Exception as err:
        return f"No se pudo leer el archivo: {err}"
    missing = REQUIRED_COLUMNS - set(header.columns)
    return f"Faltan columnas: {sorted(missing)}" if missing else None


def move_to(path: Path, folder: Path) -> None:
    target = folder / f"{datetime.now():%Y%m%d_%H%M%S}_{path.name}"
    shutil.move(str(path), str(target))
    print(f"   archivo movido a {target.relative_to(BASE_DIR)}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-etl", action="store_true",
                        help="ignora data/inbox y solo regenera los modelos")
    parser.add_argument("--no-ai", action="store_true",
                        help="omite el resumen con Gemini")
    args = parser.parse_args()

    files = [] if args.skip_etl else find_inbox_files()
    if not files and not args.skip_etl:
        print("Sin archivos nuevos en data/inbox. No hay nada que procesar.")
        return 0

    LOG_DIR.mkdir(exist_ok=True)
    log_path = LOG_DIR / f"pipeline_{datetime.now():%Y%m%d_%H%M%S}.log"
    started = time.time()
    results = []

    with open(log_path, "w", encoding="utf-8") as log:

        def run(name: str, cmd: list[str], critical: bool = True) -> bool:
            """True si el pipeline puede continuar."""
            print(f"-> {name}...", flush=True)
            t0 = time.time()
            code, output = run_step(cmd)
            secs = time.time() - t0
            log.write(f"\n===== {name} | codigo {code} | {secs:.0f}s =====\n{output}\n")
            if code == 0:
                results.append((name, "OK", secs))
                return True
            results.append((name, "FALLO" if critical else "AVISO", secs))
            if critical:
                print("\nUltimas lineas de la salida:")
                print("\n".join(output.strip().splitlines()[-15:]))
            return not critical

        ok = True
        for f in files:
            print(f"\nArchivo nuevo: {f.name}")
            error = validate(f)
            if error:
                print(f"   {error}")
                log.write(f"\n===== Validar {f.name} =====\n{error}\n")
                results.append((f"Validar {f.name}", "FALLO", 0))
                move_to(f, FAILED)
                ok = False
                break
            if not (run(f"Limpieza ({f.name})", ["src/clean_data.py", str(f)])
                    and run(f"Carga incremental ({f.name})",
                            ["src/load_incremental.py"])):
                move_to(f, FAILED)
                ok = False
                break
            move_to(f, ARCHIVE)

        if ok:
            for name, cmd, critical, is_ai in COMMON_STEPS:
                if is_ai and args.no_ai:
                    results.append((name, "OMITIDO", 0))
                    continue
                if not run(name, cmd, critical):
                    ok = False
                    break

    print("\n=== Resumen ===")
    for name, status, secs in results:
        print(f"[{status:<7}] {name:<40} {secs:>5.0f}s")
    print(f"\nTiempo total: {time.time() - started:.0f}s | Log: {log_path}")
    if not ok:
        print("El pipeline se detuvo por un fallo en un paso critico.")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())