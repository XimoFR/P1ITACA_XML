import io
import os

import boto3
import pyarrow.parquet as pq
from botocore.client import Config

from catalogo import catalogo

# Leemos el Parquet ya generado en la zona trusted (apartado 7) para inferir el esquema
s3 = boto3.client(
    "s3", endpoint_url="http://localhost:9000",
    aws_access_key_id="admin", aws_secret_access_key=os.getenv("MINIO_PASSWORD"),
    config=Config(signature_version="s3v4"), region_name="us-east-1",
)
objeto = s3.get_object(
    Bucket="datalake",
    Key="trusted/itaca/calificaciones/anyo=2025-2026/calificaciones.parquet",
)
tabla_arrow = pq.read_table(io.BytesIO(objeto["Body"].read()))

tabla = catalogo.create_table_if_not_exists(
    "itaca.calificaciones",
    schema=tabla_arrow.schema,
)

# Si ya tiene datos no se vuelve a insertar (append duplicaría las filas)
if tabla.current_snapshot() is None:
    tabla.append(tabla_arrow)
    print(f"Tabla creada con {len(tabla_arrow)} registros. "
          f"Snapshot inicial: {tabla.current_snapshot().snapshot_id}")
else:
    print("La tabla ya existía con datos. No se inserta nada.")
