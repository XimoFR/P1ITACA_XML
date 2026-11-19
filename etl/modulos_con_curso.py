"""Mini-ejercicio 1: añade a cada módulo la información de su curso.

$lookup con 2 campos (curso_codigo + anyo) contra 'cursos_planos' -> 'modulos_completos'.
Uso: python etl/modulos_con_curso.py   (tras etl/aplanar_cursos.py)
"""
import os

from pymongo import MongoClient

db = MongoClient(os.getenv("MONGO_URI", "mongodb://localhost:27017/"))["itaca"]


def modulos_con_curso() -> None:
    pipeline = [
        {"$lookup": {
            "from": "cursos_planos",
            "let": {"c": "$curso_codigo", "a": "$anyo"},
            "pipeline": [{"$match": {"$expr": {"$and": [
                {"$eq": ["$curso_codigo", "$$c"]}, {"$eq": ["$anyo", "$$a"]}]}}}],
            "as": "info"}},
        {"$unwind": "$info"},
        {"$project": {
            "_id": 0, "anyo": 1, "curso": 1, "curso_codigo": 1, "modulo": 1,
            "nombre_modulo": 1,
            "ciclo": "$info.ciclo", "familia": "$info.familia",
            "grado": "$info.grado", "primseg": "$info.primseg",
        }},
        {"$out": "modulos_completos"},
    ]
    db["modulos"].aggregate(pipeline)
    print("modulos_completos:", db["modulos_completos"].count_documents({}),
          "de", db["modulos"].count_documents({}), "módulos")


if __name__ == "__main__":
    modulos_con_curso()
