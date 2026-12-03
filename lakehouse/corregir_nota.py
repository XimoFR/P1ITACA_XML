import pyarrow as pa
from pyiceberg.expressions import And, EqualTo

from catalogo import CURSO, EVALUACION, MODULO, NIA, catalogo

NOTA_CORREGIDA = 9.0  # antes 8.0

tabla = catalogo.load_table("itaca.calificaciones")

# Se parte de la fila actual para no perder el resto de columnas (tipo_nota, ensenanza...)
correccion = tabla.scan(row_filter=And(
    EqualTo("nia", NIA), EqualTo("curso", CURSO),
    EqualTo("modulo", MODULO), EqualTo("evaluacion", EVALUACION),
)).to_arrow()
posicion = correccion.schema.get_field_index("nota")
correccion = correccion.set_column(
    posicion, "nota", pa.array([NOTA_CORREGIDA] * len(correccion), pa.float64()))

# upsert: actualiza si existe una fila con la misma combinación de claves, inserta si no
resultado = tabla.upsert(correccion, join_cols=["nia", "anyo", "curso", "modulo", "evaluacion"])

print(f"Filas actualizadas: {resultado.rows_updated}, insertadas: {resultado.rows_inserted}")
print("Corrección aplicada. Nuevo snapshot:", tabla.current_snapshot().snapshot_id)
