"""Sube a la zona raw los JSON del Bloque 1, particionados por anyo.

Cada JSON de data/raw tiene los cinco cursos juntos, así que se separa por año.
Los registros no se modifican. Si un objeto ya existe, no se sobrescribe.
"""
import json
import os
from pathlib import Path

import boto3
from botocore.client import Config
from dotenv import load_dotenv

load_dotenv()

BUCKET = "datalake"
PREFIJO = "raw/itaca"
CAMPO_ANYO = "Anyo"
TABLAS = ["cursos", "alumnos", "contenidos", "calificaciones"]

s3 = boto3.client(
    "s3",
    endpoint_url="http://localhost:9000",
    aws_access_key_id="admin",
    aws_secret_access_key=os.getenv("MINIO_PASSWORD"),
    config=Config(signature_version="s3v4"),
    region_name="us-east-1",
)

# Objetos que ya están en raw (para no sobrescribirlos)
existentes = set()
for pagina in s3.get_paginator("list_objects_v2").paginate(Bucket=BUCKET, Prefix=PREFIJO + "/"):
    for objeto in pagina.get("Contents", []):
        existentes.add(objeto["Key"])

for tabla in TABLAS:
    fichero = sorted(Path("data/raw").glob(f"{tabla}_*.json"))[-1]  # el más reciente
    with fichero.open(encoding="utf-8") as f:
        registros = json.load(f)

    for anyo in sorted({str(r[CAMPO_ANYO]) for r in registros}):
        curso = f"{anyo}-{int(anyo) + 1}"  # 2025 -> 2025-2026
        clave = f"{PREFIJO}/{tabla}/anyo={curso}/{fichero.name}"
        if clave in existentes:
            print("Ya existe, no se toca:", clave)
            continue
        del_anyo = [r for r in registros if str(r[CAMPO_ANYO]) == anyo]
        contenido = json.dumps(del_anyo, ensure_ascii=False, indent=2).encode("utf-8")
        s3.put_object(Bucket=BUCKET, Key=clave, Body=contenido)
        print(f"Subido {clave} ({len(del_anyo)} registros)")
