"""Carga los JSON de data/raw en MongoDB (base 'itaca').

Colecciones: cursos (origen, para aplanar), modulos, alumnos, calificaciones.
Es idempotente: vacía cada colección antes de insertarla.

En alumnos, modulos y calificaciones:
  curso         -> nombre legible del curso, p. ej. "2ºDAM" (para consultar)
  curso_codigo  -> código numérico de ITACA (para unir colecciones sin ambigüedad)
"""
import json
import os
import re
from pathlib import Path

from pymongo import MongoClient

RAW = Path("data/raw")
URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/")  # docker-compose sin auth

cliente = MongoClient(URI)
db = cliente["itaca"]

# Siglas de los ciclos del centro (el nombre se busca sin el sufijo "(LFP)"/"(LOE)").
SIGLAS = {
    "ACTIVIDADES COMERCIALES": "AC",
    "ADMINISTRACIÓN DE SISTEMAS INFORMÁTICOS EN RED": "ASIR",
    "ADMINISTRACIÓN Y FINANZAS": "AF",
    "AGENCIAS DE VIAJES Y GESTIÓN DE EVENTOS": "AVGE",
    "CIBERSEGURIDAD EN ENTORNOS DE LAS TECNOLOGÍAS DE LA INFORMACIÓN": "CETI",
    "COMERCIO INTERNACIONAL": "CI",
    "CUIDADOS AUXILIARES DE ENFERMERÍA": "CAE",
    "DESARROLLO DE APLICACIONES MULTIPLATAFORMA": "DAM",
    "DESARROLLO DE APLICACIONES WEB": "DAW",
    "GESTIÓN ADMINISTRATIVA": "GA",
    "GESTIÓN DE ALOJAMIENTOS TURÍSTICOS": "GAT",
    "GESTIÓN DE VENTAS Y ESPACIOS COMERCIALES": "GVEC",
    "GUÍA, INFORMACIÓN Y ASISTENCIA TURÍSTICA": "GIAT",
    "GUÍA, INFORMACIÓN Y ASISTENCIA TURÍSTICAS": "GIAT",
    "INTELIGENCIA ARTIFICIAL Y BIG DATA": "IABD",
    "LABORATORIO CLÍNICO Y BIOMÉDICO": "LCB",
    "MARKETING Y PUBLICIDAD": "MP",
    "REDACCIÓN DE CONTENIDOS DIGITALES PARA MARKETING Y VENTAS": "RCDMV",
    "SISTEMAS MICROINFORMÁTICOS Y REDES": "SMR",
    "ÓPTICA DE ANTEOJERÍA": "OA",
}


def leer(tabla: str) -> list[dict]:
    """Lee el JSON más reciente de la tabla (nombre_AAAA-MM-DD.json)."""
    ruta = sorted(RAW.glob(f"{tabla}_*.json"))[-1]
    print("Leyendo", ruta)
    with ruta.open(encoding="utf-8") as f:
        return json.load(f)


def reemplazar(nombre: str, documentos: list[dict]) -> None:
    db[nombre].drop()
    db[nombre].insert_many(documentos)
    print(f"  {nombre}: {len(documentos)} documentos")


def nota(valor):
    try:
        return float(valor)
    except (TypeError, ValueError):
        return None


def nombres_de_cursos(cursos: list[dict]) -> dict:
    """Devuelve {(codigo, anyo): "2ºDAM"} para los cursos "Primero"/"Segundo".

    El nombre del ciclo está en el padre del curso, en el mismo año.
    """
    por_clave = {(c["codigo"], c["Anyo"]): c for c in cursos}
    nombres = {}
    for c in cursos:
        if c["nombre_cas"].startswith("Primero"):
            numero = "1º"
        elif c["nombre_cas"].startswith("Segundo"):
            numero = "2º"
        else:
            continue
        ciclo = por_clave[(c["padre"], c["Anyo"])]["nombre_cas"]
        ciclo = re.sub(r"\s*\(.*\)$", "", ciclo)          # quita "(LFP)" / "(LOE)"
        nombres[(c["codigo"], c["Anyo"])] = numero + SIGLAS.get(ciclo, ciclo)
    return nombres


cursos_json = leer("cursos")
NOMBRE_CURSO = nombres_de_cursos(cursos_json)


def curso_legible(codigo: str, anyo: str) -> str:
    return NOMBRE_CURSO.get((codigo, anyo), codigo)


def cargar_cursos() -> None:
    reemplazar("cursos", [
        {"anyo": c["Anyo"], "codigo": c["codigo"], "nombre_cas": c["nombre_cas"],
         "abreviatura": c["abreviatura"], "padre": c["padre"]}
        for c in cursos_json
    ])


def cargar_modulos() -> None:
    """Un documento por módulo y curso (contenidos de ITACA)."""
    reemplazar("modulos", [
        {"anyo": m["Anyo"], "curso": curso_legible(m["curso"], m["Anyo"]),
         "curso_codigo": m["curso"], "modulo": m["codigo"],
         "nombre_modulo": m["nombre_cas"]}
        for m in leer("contenidos")
    ])


def cargar_alumnos() -> None:
    reemplazar("alumnos", [
        {"nia": a["NIA"], "anyo": a["Anyo"], "curso": curso_legible(a["curso"], a["Anyo"]),
         "curso_codigo": a["curso"], "grupo": a["grupo"],
         "turno": a["turno"], "sexo": a["sexo"], "nacionalidad": a["nacionalidad"],
         "provincia": a["provincia"], "municipio": a["municipio"],
         "repite": a["repite"], "estado_matricula": a["estado_matricula"],
         "fecha_matricula": a["fecha_matricula"]}
        for a in leer("alumnos")
    ])


def cargar_calificaciones() -> None:
    reemplazar("calificaciones", [
        {"nia": c["alumno"], "anyo": c["Anyo"], "curso": curso_legible(c["curso"], c["Anyo"]),
         "curso_codigo": c["curso"], "modulo": c["contenido"],
         "nota": nota(c["nota_numerica"]), "evaluacion": c["evaluacion"]}
        for c in leer("calificaciones")
    ])


def crear_indices() -> None:
    # Consulta típica: notas de un curso ("2ºDAM") en un año y evaluación.
    db["calificaciones"].create_index([("curso", 1), ("anyo", 1), ("evaluacion", 1)])
    db["calificaciones"].create_index([("nia", 1), ("anyo", 1)])
    # Los índices únicos usan el código: "2ºDAM" agrupa el DAM normal y el DAM (LFP).
    # Un alumno puede tener una matrícula 'B' (baja) y otra 'M' (vigente) el mismo año:
    # la unicidad solo se exige entre las vigentes.
    db["alumnos"].create_index([("nia", 1), ("anyo", 1), ("curso_codigo", 1)], unique=True,
                               partialFilterExpression={"estado_matricula": "M"})
    db["modulos"].create_index([("modulo", 1), ("anyo", 1), ("curso_codigo", 1)],
                               unique=True)
    db["cursos"].create_index([("codigo", 1), ("anyo", 1)])


if __name__ == "__main__":
    cargar_cursos()
    cargar_modulos()
    cargar_alumnos()
    cargar_calificaciones()
    crear_indices()
    print("Carga completada.")
