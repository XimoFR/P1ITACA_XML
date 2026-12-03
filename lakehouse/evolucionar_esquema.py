import time

from pyiceberg.types import BooleanType

from catalogo import catalogo

tabla = catalogo.load_table("itaca.calificaciones")
ficheros_antes = {t.file.file_path for t in tabla.scan().plan_files()}

if "revisada" in tabla.schema().column_names:
    print("La columna revisada ya existe.")
else:
    inicio = time.perf_counter()
    with tabla.update_schema() as actualizacion:
        actualizacion.add_column("revisada", field_type=BooleanType(), required=False)
    print(f"Columna añadida en {time.perf_counter() - inicio:.2f} s")

print("Esquema actualizado:", tabla.schema())

# Los ficheros de datos son los mismos: no se ha reescrito nada
ficheros_ahora = {t.file.file_path for t in tabla.scan().plan_files()}
print("¿Mismos ficheros de datos?", ficheros_antes == ficheros_ahora)

df = tabla.scan().to_pandas()
print(f"Registros con revisada a null: {df['revisada'].isna().sum()} de {len(df)}")
