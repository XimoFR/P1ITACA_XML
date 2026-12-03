import os

from dotenv import load_dotenv
from pyiceberg.catalog.sql import SqlCatalog

load_dotenv()

catalogo = SqlCatalog(
    "itaca_catalog",
    **{
        "uri": "sqlite:///lakehouse/catalogo.db",
        "warehouse": "s3://datalake/lakehouse/",
        "s3.endpoint": "http://localhost:9000",
        "s3.access-key-id": "admin",
        "s3.secret-access-key": os.getenv("MINIO_PASSWORD"),
        "s3.region": "us-east-1",
    },
)

catalogo.create_namespace_if_not_exists("itaca")

# Calificación que se corrige en la práctica: 2º DAM (LFP), módulo 0488, 1ª evaluación.
# El NIA (anonimizado) está en .env para no publicarlo en Git.
NIA = os.getenv("NIA_PRUEBA")
CURSO = "3306169635"
MODULO = "0488"
EVALUACION = "01"
