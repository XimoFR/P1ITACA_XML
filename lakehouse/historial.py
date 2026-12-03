from catalogo import CURSO, EVALUACION, MODULO, NIA, catalogo

tabla = catalogo.load_table("itaca.calificaciones")


def ver_nota(df):
    fila = df[(df["nia"] == NIA) & (df["curso"] == CURSO)
              & (df["modulo"] == MODULO) & (df["evaluacion"] == EVALUACION)]
    print(fila[["modulo", "evaluacion", "nota"]].to_string(index=False))


# Listar todos los snapshots de la tabla
print("Snapshots:")
for snap in tabla.snapshots():
    print(" ", snap.snapshot_id, snap.summary.operation.value,
          "- registros:", snap.summary["total-records"])

# Consultar el estado de la tabla ANTES de la corrección
snapshot_inicial = tabla.history()[0].snapshot_id
print("Nota antes de la corrección:")
ver_nota(tabla.scan(snapshot_id=snapshot_inicial).to_pandas())

# Consultar el estado ACTUAL (tras la corrección)
print("Nota actual:")
ver_nota(tabla.scan().to_pandas())
