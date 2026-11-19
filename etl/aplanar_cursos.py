"""Actividad guiada: aplana la jerarquía curso -> ciclo -> grado -> familia.

Crea la colección 'cursos_planos' (una fila por curso "Primero"/"Segundo").
Uso: python etl/aplanar_cursos.py   (tras etl/cargar_mongodb.py)
"""
import os

from pymongo import MongoClient

db = MongoClient(os.getenv("MONGO_URI", "mongodb://localhost:27017/"))["itaca"]


def subir_nivel(origen: str, destino: str) -> list[dict]:
    """$lookup + $unwind al padre en el MISMO año (el código se repite entre años)."""
    return [
        {"$lookup": {
            "from": "cursos",
            "let": {"p": f"${origen}", "a": "$anyo"},
            "pipeline": [{"$match": {"$expr": {"$and": [
                {"$eq": ["$codigo", "$$p"]}, {"$eq": ["$anyo", "$$a"]}]}}}],
            "as": destino}},
        {"$unwind": f"${destino}"},
    ]


def aplanar_cursos() -> None:
    pipeline = [
        {"$match": {"nombre_cas": {"$regex": "^(Primero|Segundo)"}}},
        *subir_nivel("padre", "ciclo"),
        *subir_nivel("ciclo.padre", "grado"),
        *subir_nivel("grado.padre", "familia"),
        {"$project": {
            "_id": 0,
            "anyo": 1,                       # cambio clave: el año viaja con el curso
            "familia": "$familia.nombre_cas",
            "grado": "$grado.nombre_cas",
            "ciclo": "$ciclo.nombre_cas",
            "ciclo_abreviatura": "$ciclo.abreviatura",
            "primseg": {"$arrayElemAt": [{"$split": ["$nombre_cas", " "]}, 0]},
            "curso_codigo": "$codigo",
            "curso_abreviatura": "$abreviatura",
        }},
        {"$out": "cursos_planos"},
    ]
    db["cursos"].aggregate(pipeline)
    db["cursos_planos"].create_index([("curso_codigo", 1), ("anyo", 1)])
    print("cursos_planos:", db["cursos_planos"].count_documents({}), "documentos")


if __name__ == "__main__":
    aplanar_cursos()
