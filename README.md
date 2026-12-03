# Proyecto 1 - ITACA (XML)

## Fuentes de datos

**Mecanismo de acceso.** Exportación XML de ITACA. No requiere credenciales: los ficheros se colocan en `data/exportaciones/<curso>/<tabla>.xml` (cursos 2021-22 a 2025-26, centro CIPFP Mislata). Cada XML tiene una cabecera `<centro ... curso="2025" ...>`; ese atributo `curso` es el campo `Anyo` de las tablas.

| Tabla | Fichero | Campos ingestados (además de `Anyo`) |
|---|---|---|
| cursos | `cursos.xml` | codigo, nombre_cas, nombre_val, abreviatura, ensenanza, padre |
| alumnos | `alumnos.xml` | NIA, sexo, nacionalidad, provincia, municipio, ensenanza, curso, grupo, turno, linea, modalidad, repite, estado_matricula, tipo_matricula, fecha_matricula, fecha_ingreso_centro |
| contenidos (módulos) | `contenidos.xml` | codigo, nombre_cas, nombre_val, ensenanza, curso |
| calificaciones | `calificaciones.xml` | evaluacion, alumno, ensenanza, curso, contenido, bloque_contenido, nota_numerica, tipo_nota |

`grupos.xml` se lee solo para validar que cada `alumnos.grupo` existe; no se guarda en `data/raw/`.

**Frecuencia de actualización.** Una exportación por curso académico (anual); la de calificaciones se puede refrescar tras cada evaluación.

## Bitácora de prácticas → Bloque 1

### Proceso

```bash
python -m venv .venv
.venv\Scripts\activate
python ingesta/ingesta_itaca_xml.py
```

El script (solo biblioteca estándar) recorre `data/exportaciones/*/`, parsea las cuatro tablas con `xml.etree.ElementTree`, junta los cinco cursos en una sola tabla (columna `Anyo`) y guarda un JSON por tabla en `data/raw/<tabla>_<fecha>.json`. Los valores vacíos de ITACA (`" "`) se guardan como `null`.

Resultado de la última ejecución: 413 cursos, 7.193 alumnos, 1.688 contenidos y 106.814 calificaciones.

### Anonimización

El NIA se sustituye por `sha256(NIA)[:10]` tanto en `alumnos.NIA` como en `calificaciones.alumno`, con la misma función, así que ambas tablas se pueden seguir cruzando. No se ingestan nombre, apellidos, documento, fecha de nacimiento, teléfonos ni emails. Se verificó que ningún NIA ni documento original aparece en `data/raw/`.

Decisión: sexo, nacionalidad, provincia, municipio y fechas de matrícula se conservan porque el enunciado los pide; son datos de bajo riesgo pero, combinados, podrían reidentificar. Es seudonimización, no anonimización irreversible.

### Verificación de claves

El script valida al final de la ejecución (las claves incluyen `Anyo`):

- calificaciones → contenidos (contenido + curso): OK
- alumnos → grupos: OK
- alumnos → cursos y contenidos → cursos: OK
- calificaciones → alumnos: **188 calificaciones de 9 alumnos del curso 2023 no tienen registro en alumnos.** Probablemente son alumnos con calificación pero sin matrícula en la exportación de ese año. Se deja como advertencia; no se eliminan ni modifican datos en raw.

### Evidencias

Ejecución de `ingesta_itaca_xml.py`:

![Ejecución de la ingesta](docs/img/ejecucion_ingesta.png)

JSON generados en `data/raw/` (excluidos de Git, solo evidencia local):

![JSON en data/raw](docs/img/json_raw.png)


## Bitácora de prácticas → Bloque 2

### Proceso

```bash
docker compose up -d mongo mongo-express     # Mongo Express en http://localhost:8081
pip install pymongo
python etl/cargar_mongodb.py      # carga las colecciones y crea los índices
python etl/aplanar_cursos.py      # actividad guiada -> colección cursos_planos
python etl/modulos_con_curso.py   # mini-ejercicio 1 -> colección modulos_completos
python etl/agregaciones.py        # nota media por grupo (2ª evaluación)
```

`etl/cargar_mongodb.py` lee el JSON más reciente de `data/raw/`, borra cada colección y la vuelve a insertar (se puede ejecutar varias veces sin duplicar datos) y al final crea los índices. La base de datos se llama `itaca`.

`aplanar_cursos.py` junta en una sola fila la jerarquía curso → ciclo → grado → familia (`cursos_planos`, 203 documentos). `modulos_con_curso.py` añade esa información a cada módulo (`modulos_completos`, 1.688 de 1.688 módulos).

### Modelo documental

```mermaid
erDiagram
    cursos     ||--o{ modulos        : "curso_codigo = codigo"
    cursos     ||--o{ alumnos        : "curso_codigo = codigo"
    alumnos    ||--o{ calificaciones : "nia"
    modulos    ||--o{ calificaciones : "modulo + curso_codigo"

    cursos {
        string anyo
        string codigo
        string nombre_cas
        string abreviatura
        string padre
    }
    modulos {
        string anyo
        string curso
        string curso_codigo
        string modulo
        string nombre_modulo
    }
    alumnos {
        string nia
        string anyo
        string curso
        string curso_codigo
        string grupo
        string turno
        string estado_matricula
    }
    calificaciones {
        string nia
        string anyo
        string curso
        string curso_codigo
        string modulo
        double nota
        string evaluacion
    }
```

Colecciones cargadas (coinciden con los registros ingestados en el Bloque 1):

| Colección | Documentos |
|---|---|
| cursos | 413 |
| modulos | 1.688 |
| alumnos | 7.193 |
| calificaciones | 106.814 |

### Embebido vs referencia

Se usa **referencia** en todo (cada colección es independiente y se enlaza por `nia`, `curso_codigo`, `modulo`):

- **calificaciones no se embebe en alumnos**: son 106.814 notas (≈15 por alumno y año) y siguen creciendo cada evaluación. Embeberlas haría documentos grandes y obligaría a reescribirlos en cada actualización. Además las consultas habituales (nota media por grupo, por módulo…) recorren todas las notas, no las de un solo alumno.
- **alumnos y módulos no se embeben en cursos**: un curso tiene cientos de alumnos y módulos, y se consultan por separado.
- **Lo único "embebido"** es información pequeña que no cambia y se repite en el propio documento (p. ej. `grupo` y `turno` dentro de `alumnos`, y el nombre del curso `"2ºDAM"`), para no tener que hacer un `$lookup` en cada consulta.
- Los datos de ITACA son relacionales de origen, por lo que las referencias se mantienen y las uniones se hacen con `$lookup` solo cuando hace falta (ver `etl/aplanar_cursos.py`, `etl/modulos_con_curso.py` y `etl/agregaciones.py`).

Adaptación a los datos reales:

- La nota (`nota_numerica`, texto) se convierte a número (`nota`). El NIA ya viene anonimizado del Bloque 1.
- En ITACA el curso es un código numérico (p. ej. `2712314964`). Para poder consultar por nombre, cada documento de `alumnos`, `modulos` y `calificaciones` guarda dos campos:
  - `curso`: nombre legible, p. ej. `"2ºDAM"`. Se construye al cargar: `"Primero"`/`"Segundo"` → `1º`/`2º`, más la sigla del ciclo padre (diccionario `SIGLAS` del script).
  - `curso_codigo`: el código original de ITACA. Se usa para las uniones (`$lookup`), porque `"2ºDAM"` agrupa el DAM normal y el DAM (LFP), que son cursos distintos.

### Índices

| Colección | Índice | Para qué sirve |
|---|---|---|
| calificaciones | `(curso, anyo, evaluacion)` | Filtrar las notas de un curso (`"2ºDAM"`) en un año y una evaluación (la consulta más frecuente). |
| calificaciones | `(nia, anyo)` | Ver todas las notas de un alumno. También acelera el `$lookup` con alumnos. |
| alumnos | `(nia, anyo, curso_codigo)` único* | Identifica la matrícula de un alumno y evita duplicados. |
| modulos | `(modulo, anyo, curso_codigo)` único | Un módulo no se repite dentro del mismo curso y año. |
| cursos | `(codigo, anyo)` | Subir por la jerarquía curso → ciclo → grado → familia. |

\* Único solo entre matrículas vigentes (`estado_matricula = "M"`): un alumno puede tener una matrícula de baja (`B`) y otra vigente el mismo año.

Los índices únicos usan `curso_codigo` y no `curso`: con el nombre legible, un mismo módulo del DAM normal y del DAM (LFP) daría un falso duplicado.

### Verificación

```js
// mongosh  (docker exec -it bigdata-mongo mongosh itaca)
db.cursos.countDocuments()          // 413
db.modulos.countDocuments()         // 1688
db.alumnos.countDocuments()         // 7193
db.calificaciones.countDocuments()  // 106814
db.calificaciones.find({curso: "2ºDAM"}).limit(5)
```

La consulta de ejemplo devuelve notas de 2º de DAM (2.080 en total, de todos los años). Ejemplo de documento:

```js
{ nia: 'd60467b504', anyo: '2021', curso: '2ºDAM', curso_codigo: '2712314964',
  modulo: '0490', nota: 0, evaluacion: '01' }
```

Para un solo año se añade el filtro: `db.calificaciones.find({curso: "2ºDAM", anyo: "2025"})`.

Agregación de la actividad guiada (nota media por grupo, 2ª evaluación), ejecutada desde `etl/agregaciones.py` sin errores:

```text
{'anyo': '2021', 'grupo': '1CESCIB', 'nota_media': 6.26, 'n_notas': 115}
{'anyo': '2021', 'grupo': '1CESIAB', 'nota_media': 4.33, 'n_notas': 80}
{'anyo': '2021', 'grupo': '1CFMA',   'nota_media': 5.41, 'n_notas': 167}
```

### Evidencias

Capturas de Mongo Express (http://localhost:8081, base `itaca`) con las colecciones cargadas:

![Colecciones en Mongo Express](docs/img/mongo_express_colecciones.png)

![Calificaciones filtradas por curso "2ºDAM"](docs/img/mongo_express_calificaciones.png)


## Bitácora de prácticas → Bloque 3

### Despliegue de MinIO (apartado 6)

El Data Lake ya está desplegado. MinIO se ha añadido a `docker-compose.yml` (servicio `minio`, contenedor `bigdata-minio`, volumen persistente `minio-data`). La contraseña se lee de la variable `MINIO_PASSWORD` del fichero `.env`, que no se versiona; en Git solo está la plantilla `.env.example`. Este mismo MinIO lo usan también los Proyectos 2 y 4.

```bash
docker compose up -d minio          # API en :9000, consola web en http://localhost:9001
docker compose ps
pip install -r requirements.txt     # boto3, python-dotenv, pandas, pyiceberg...
```

**Incidencia:** la imagen `minio/minio:latest` del enunciado ya no se puede descargar de Docker Hub (`pull access denied`). Se usa `docker.io/pgsty/silo:latest`, la imagen del apartado 2, que es compatible con MinIO y trae el cliente `mc`. Así no hay que instalar `mc` en Windows: se ejecuta dentro del contenedor.

```bash
docker exec bigdata-minio mc alias set local http://localhost:9000 admin <MINIO_PASSWORD>
docker exec bigdata-minio mc admin info local
docker exec bigdata-minio mc mb local/datalake
python datalake/verificar_conexion.py
docker exec bigdata-minio mc rm local/datalake/raw/test/hola.txt
```

`verificar_conexion.py` lista el bucket `datalake`, escribe `raw/test/hola.txt` y lo vuelve a leer.

Consola web de MinIO con el bucket `datalake` creado:

![Bucket datalake en la consola de MinIO](docs/img/p6_consola_bucket.png)

### Data Lake del Proyecto 1 (apartado 7)

```bash
python datalake/subir_raw.py        # JSON de data/raw -> raw/itaca/<tabla>/anyo=.../
python datalake/generar_trusted.py  # raw (JSON) -> trusted/itaca/<tabla>/anyo=.../<tabla>.parquet
docker exec bigdata-minio mc tree local/datalake
```

- `subir_raw.py` coge el JSON más reciente de cada tabla y lo separa por curso académico, sin cambiar ningún registro. Si un objeto ya existe en raw, no lo vuelve a subir, porque **la zona raw no se sobrescribe**.
- `generar_trusted.py` convierte cada partición a Parquet (snappy). Como pide la práctica, no limpia datos. Solo hace tres cosas para que el Bloque 4 y la práctica de Iceberg puedan leer la tabla:
  - Unifica los nombres de columna: `Anyo` → `anyo`, `NIA`/`alumno` → `nia`, `contenido`/`codigo` → `modulo`, `nota_numerica` → `nota`.
  - Pasa la nota a número.
  - Llama `modulos` a la tabla `contenidos`, igual que en MongoDB.
- La columna `anyo` toma el mismo valor que la partición (`2025-2026`). En MongoDB sigue siendo `2025`.

Árbol de zonas y particiones generado (`mc tree`):

![mc tree raw/itaca y trusted/itaca](docs/img/p7_mc_tree.png)

**Clave de particionado: `anyo`.** ITACA exporta por curso académico, y las consultas casi nunca mezclan cursos (notas de 2025-2026, alumnos de 2025-2026…). Particionar por `anyo` permite a Spark leer solo la carpeta del curso pedido. Una partición por fecha no tendría sentido: los datos no cambian cada día y saldrían muchas carpetas pequeñas. Se usa el formato `clave=valor` para que Spark detecte la columna solo.

**Tamaño raw (JSON) frente a trusted (Parquet):**

| Tabla | raw (JSON) | trusted (Parquet) |
|---|---|---|
| cursos | 85 KB | 36 KB |
| alumnos | 3.028 KB | 169 KB |
| modulos (contenidos) | 346 KB | 62 KB |
| calificaciones | 25.093 KB | 390 KB |
| **Total** | **28.551 KB (≈28 MB)** | **657 KB** |

Parquet ocupa unas **43 veces menos**. Guarda los datos por columnas y comprime muy bien los valores que se repiten (año, curso, evaluación, tipo de nota). El JSON repite los nombres de los campos en cada registro.

### Lakehouse con Iceberg (apartado 8)

```bash
pip install "pyiceberg[sql-sqlite,pyarrow,s3fs]==0.10.0"
python lakehouse/crear_tabla.py          # tabla itaca.calificaciones (2025-2026)
python lakehouse/consultar_tabla.py
python lakehouse/corregir_nota.py        # upsert
python lakehouse/historial.py            # time travel
python lakehouse/evolucionar_esquema.py  # nueva columna revisada
```

- El catálogo es SQLite (`lakehouse/catalogo.db`, no se versiona) y los datos y metadatos están en `s3://datalake/lakehouse/`. La configuración está una sola vez en `lakehouse/catalogo.py` y el resto de scripts la importan.
- **Versión de pyiceberg:** con Python 3.15 la última versión no se instala porque su dependencia `zstandard` todavía no tiene versión para 3.15. Se fija `pyiceberg==0.10.0`, que no la necesita y ya incluye `upsert`.
- **Caso de uso con datos reales:** el alumno de ejemplo del enunciado (`a1b2c3d4e5`, nota 8.5) no existe en nuestros datos y en ITACA las notas son enteras. Se ha usado una calificación real: 2º DAM (LFP, curso `3306169635`), módulo `0488`, 1ª evaluación, nota **8 → 9**. El NIA anonimizado de ese alumno está en `.env` (`NIA_PRUEBA`) para no publicarlo en Git.
- `corregir_nota.py` lee primero la fila actual y solo cambia la nota. Si se hiciera el upsert con las seis columnas del enunciado, el resto de columnas de la fila (`tipo_nota`, `ensenanza`…) quedarían a null.
- `crear_tabla.py` no vuelve a insertar si la tabla ya tiene datos, porque `append` duplicaría las filas.

**Historial de snapshots y time travel** (`historial.py`):

![historial.py](docs/img/p8_time_travel.png)

1. `append`: carga inicial con las 25.944 calificaciones de 2025-2026.
2. `overwrite`: el upsert quita la fila antigua (quedan 25.943).
3. `append`: el upsert añade la fila corregida (vuelven a ser 25.944).

El time travel al primer snapshot devuelve la nota original (8.0) y el snapshot actual, la corregida (9.0).

**Evolución de esquema** (`evolucionar_esquema.py`): añadir `revisada` tarda 0,12 s porque solo escribe un nuevo fichero de metadatos: los Parquet de datos son los mismos y todas las filas tienen `revisada` a null.

**Reflexión: el mismo caso solo con Parquet sueltos.** Un fichero Parquet no se puede modificar. Para corregir una sola nota habría que leer el Parquet entero de 2025-2026, cambiar la fila y volver a escribirlo todo. Para no perder la nota anterior habría que guardar a mano una copia con fecha antes de cambiarla. Y si alguien leyera el fichero mientras se reescribe, podría ver datos a medias. Para añadir la columna `revisada` habría que reescribir todos los ficheros. Iceberg hace todo esto con metadatos: cada cambio es un snapshot nuevo, la versión anterior se puede consultar cuando se quiera y queda registrado qué cambió y cuándo.
