from catalogo import CURSO, EVALUACION, MODULO, NIA, catalogo

tabla = catalogo.load_table("itaca.calificaciones")
df = tabla.scan().to_pandas()
print("Registros en la tabla:", len(df))

fila = df[(df["nia"] == NIA) & (df["curso"] == CURSO)
          & (df["modulo"] == MODULO) & (df["evaluacion"] == EVALUACION)]
print(fila.drop(columns="nia").to_string(index=False))
