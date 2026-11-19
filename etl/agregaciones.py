"""Nota media por grupo en la 2ª evaluación (agregación de la actividad guiada).

Uso: python etl/agregaciones.py   (tras etl/cargar_mongodb.py)
"""
import os

from pymongo import MongoClient

db = MongoClient(os.getenv("MONGO_URI", "mongodb://localhost:27017/"))["itaca"]


def media_grupo_2eval() -> list[dict]:
    pipeline = [
        {"$match": {"evaluacion": "02", "nota": {"$ne": None}}},
        {"$lookup": {
            "from": "alumnos",
            "let": {"n": "$nia", "a": "$anyo", "c": "$curso_codigo"},
            "pipeline": [{"$match": {"$expr": {"$and": [
                {"$eq": ["$nia", "$$n"]}, {"$eq": ["$anyo", "$$a"]},
                {"$eq": ["$curso_codigo", "$$c"]},
                {"$eq": ["$estado_matricula", "M"]}]}}}],  # solo matrícula vigente
            "as": "alumno"}},
        {"$unwind": "$alumno"},
        {"$group": {
            "_id": {"anyo": "$anyo", "grupo": "$alumno.grupo"},
            "nota_media": {"$avg": "$nota"},
            "n_notas": {"$sum": 1}}},
        {"$project": {"_id": 0, "anyo": "$_id.anyo", "grupo": "$_id.grupo",
                      "nota_media": {"$round": ["$nota_media", 2]}, "n_notas": 1}},
        {"$sort": {"anyo": 1, "grupo": 1}},
    ]
    return list(db["calificaciones"].aggregate(pipeline))


if __name__ == "__main__":
    for fila in media_grupo_2eval()[:15]:
        print(fila)
