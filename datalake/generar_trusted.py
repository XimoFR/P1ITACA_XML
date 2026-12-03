"""Genera la zona trusted: convierte los JSON de raw a Parquet.

No se limpian datos (eso lo hará Spark en el Bloque 4). Solo se unifican los nombres
de las columnas y se pasa la nota a número, porque lo necesita la práctica de Iceberg.
"""
import io
import json
import os

import boto3
import pandas as pd
from botocore.client import Config
from dotenv import load_dotenv

load_dotenv()

BUCKET = "datalake"
RAW = "raw/itaca"
TRUSTED = "trusted/itaca"

# Nombre de la tabla en raw -> nombre en trusted (contenidos son los módulos)
TABLAS = {
    "cursos": "cursos",
    "alumnos": "alumnos",
    "contenidos": "modulos",
    "calificaciones": "calificaciones",
}
# Nombre de la columna en ITACA -> nombre en trusted
RENOMBRAR = {
    "cursos": {"Anyo": "anyo"},
    "alumnos": {"Anyo": "anyo", "NIA": "nia"},
    "contenidos": {"Anyo": "anyo", "codigo": "modulo", "nombre_cas": "nombre_modulo"},
    "calificaciones": {"Anyo": "anyo", "alumno": "nia", "contenido": "modulo",
                       "nota_numerica": "nota"},
}

s3 = boto3.client(
    "s3",
    endpoint_url="http://localhost:9000",
    aws_access_key_id="admin",
    aws_secret_access_key=os.getenv("MINIO_PASSWORD"),
    config=Config(signature_version="s3v4"),
    region_name="us-east-1",
)


def listar(prefijo: str) -> list[dict]:
    objetos = []
    for pagina in s3.get_paginator("list_objects_v2").paginate(Bucket=BUCKET, Prefix=prefijo):
        objetos += pagina.get("Contents", [])
    return objetos


total_raw = 0
total_trusted = 0

for tabla_raw, tabla_trusted in TABLAS.items():
    # Un fichero por partición: si hay varias fechas de ingesta, la más reciente
    ultimos = {}
    for objeto in sorted(listar(f"{RAW}/{tabla_raw}/"), key=lambda o: o["Key"]):
        particion = objeto["Key"].split("/")[-2]  # anyo=2025-2026
        ultimos[particion] = objeto

    bytes_raw = 0
    bytes_trusted = 0
    for particion, objeto in ultimos.items():
        cuerpo = s3.get_object(Bucket=BUCKET, Key=objeto["Key"])["Body"].read()
        df = pd.DataFrame(json.loads(cuerpo)).rename(columns=RENOMBRAR[tabla_raw])
        df["anyo"] = particion.split("=")[1]  # mismo valor que la partición
        if "nota" in df.columns:
            df["nota"] = pd.to_numeric(df["nota"], errors="coerce").astype("float64")
        for columna in df.columns:
            if df[columna].isna().all():  # columna vacía: se guarda como texto
                df[columna] = df[columna].astype("string")

        buffer = io.BytesIO()
        df.to_parquet(buffer, engine="pyarrow", compression="snappy", index=False)
        clave = f"{TRUSTED}/{tabla_trusted}/{particion}/{tabla_trusted}.parquet"
        s3.put_object(Bucket=BUCKET, Key=clave, Body=buffer.getvalue())
        print(f"Generado {clave} ({len(df)} registros)")
        bytes_raw += objeto["Size"]
        bytes_trusted += buffer.getbuffer().nbytes

    print(f"  {tabla_trusted}: JSON {bytes_raw / 1024:.0f} KB -> Parquet {bytes_trusted / 1024:.0f} KB")
    total_raw += bytes_raw
    total_trusted += bytes_trusted

print(f"TOTAL: JSON {total_raw / 1024:.0f} KB -> Parquet {total_trusted / 1024:.0f} KB "
      f"({total_raw / total_trusted:.1f} veces menos)")
