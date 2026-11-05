# Documentación técnica de los scripts

Proyecto Chile-Brasil: Logística y Comercio. Estado al 2026-08-20.

Documenta qué hace cada script, si sigue vigente, cómo encajan entre sí, qué
librerías usan y qué hace cada función.

---

## 1. Flujo de trabajo

El proyecto va del portal de datos abiertos hasta una base de datos consultable,
en cuatro pasos encadenados. Cada paso deja su salida en disco, de modo que se
puede reanudar sin repetir el anterior.

```
  datos.gob.cl (API CKAN)
        │
        │  1. DESCARGA        descargar_aduanas.py
        ▼
  02_Datos/raw/SerNacAduanas/<Tipo>2003-2026/SerNacAdu_<Tipo><año>/*.rar
        │
        │  2. EXTRACCIÓN      extraer_comprimidos.py
        ▼
  ...  /<carpeta del comprimido>/*.txt      (texto plano ISO-8859-1, sin encabezado)
        │
        │  3. LIMPIEZA        Carga_LimpiezaDatos.py
        ▼
  02_Datos/interim/csv_estandarizado/<Tipo><año>/<proceso>_<año>_<NN>_<mes>[_subtipo].csv
        │
        │  4. CARGA           (SQL, fuera de estos scripts)
        ▼
  PostgreSQL
```

Cada paso es **idempotente**: se puede volver a ejecutar y solo procesa lo que
falta. Eso permite agregar meses nuevos sin rehacer el histórico.

---

## 2. Scripts vigentes

### 2.1 `descargar_aduanas.py` — paso 1, descarga

**Vigente.** Se usa cada vez que Aduanas publique meses nuevos.

Consulta la API CKAN de datos.gob.cl, recorre los 51 datasets del Servicio
Nacional de Aduanas y descarga sus 1.997 recursos, organizándolos por proceso y
año. Resultado ya obtenido: 3,7 GB, series 2003-2026 de ambos flujos.

**Librerías** — solo biblioteca estándar, sin dependencias externas:
`urllib.request` (descarga HTTP y consulta a la API), `json` (respuesta de la
API), `re` (extraer el año del título del dataset), `pathlib` (rutas),
`time` (espera entre reintentos).

| Función | Qué hace |
|---|---|
| `api(url)` | Ejecuta una petición GET y devuelve el JSON ya parseado. Fija un `User-Agent` propio y un timeout de 120 s. |
| `catalogo()` | Devuelve los 51 datasets de Aduanas. Pagina de 100 en 100 hasta agotar el `count` que informa CKAN, porque la API no entrega todo en una sola respuesta. |
| `carpeta(titulo)` | Deriva la carpeta de destino desde el título del dataset: busca `exporta`/`importa` y un año de 4 dígitos, y devuelve `Exportaciones2003-2026/SerNacAdu_Exportaciones2003`. Si no reconoce el patrón, devuelve `Otros`. |
| `nombre_archivo(recurso)` | Obtiene el nombre del archivo desde la URL del recurso, decodificando el *percent-encoding*. Si la URL no trae nombre, lo genera desde el nombre del recurso. |
| `descargar(url, destino)` | Descarga en bloques de 1 MB a un archivo `.parcial` y solo al terminar lo renombra al nombre definitivo. Así una interrupción nunca deja un archivo truncado que parezca completo. |
| `main()` | Arma la lista de tareas, informa el total, y descarga saltando lo que ya está en disco con el tamaño que declara el portal. Reintenta 3 veces con espera creciente y registra todo en `_descarga_aduanas.log`. |

---

### 2.2 `extraer_comprimidos.py` — paso 2, extracción

**Vigente.** Se ejecuta después de cada descarga.

Descomprime los `.rar` y `.zip` dejando el contenido en una carpeta con el mismo
nombre del comprimido. Su parte no trivial es el manejo de **volúmenes
multiparte**: Aduanas publica muchos meses partidos en `nombre.part01.rar` …
`partNN.rar`, y hay que invocar al descompresor solo sobre la primera parte para
que él encadene el resto. Por eso 1.964 archivos se reducen a 1.140 trabajos.

**Requisito externo:** `sudo apt install 7zip unrar`. En Ubuntu 24.04 los
paquetes `p7zip-full` y `p7zip-rar` son transicionales vacíos y no sirven.

**Librerías** — solo biblioteca estándar: `os` (recorrer el árbol),
`re` (detectar el patrón multiparte), `shutil.which` (ubicar el descompresor
disponible), `subprocess` (invocarlo), `sys` (salir con error si falta).

| Función | Qué hace |
|---|---|
| `detectar_herramientas()` | Busca en el `PATH` cuáles de `7zz`, `7z`, `unrar`, `unar` y `unzip` están instalados y devuelve las rutas encontradas. |
| `comando_extraccion(archivo, destino, herramientas)` | Arma la línea de comando según el formato y lo disponible. Para RAR prioriza `unrar` por ser el más fiable con RAR5 y multiparte, y cae a `7z`/`unar` si no está. Devuelve `None` si no hay herramienta capaz. |
| `listar_comprimidos(carpeta_origen)` | Recorre el árbol y devuelve los pares (comprimido, carpeta destino). Descarta las partes 02 en adelante mediante el patrón `^(.*)\.part(\d+)\.rar$`, dejando solo la `part01` de cada volumen. |
| `ya_extraido(destino)` | Devuelve `True` si la carpeta destino ya contiene algún `.txt`, para saltar lo hecho y permitir reanudar. |
| `main()` | Verifica que exista un descompresor de RAR y aborta con el comando de instalación si no. Luego extrae uno a uno informando avance, y resume extraídos, omitidos y fallidos. |

---

### 2.3 `Carga_LimpiezaDatos.py` — paso 3, limpieza y estandarización

**Vigente. Es el script central del flujo actual.**

Convierte cada `.txt` a `.csv` con los encabezados oficiales de Aduanas y lo
deposita en una carpeta por proceso y año. Un archivo por mes, sin concatenar:
así, si un mes viene con problemas, se regenera y recarga solo ese, sin tocar
el resto.

**Librerías:** `pandas` (lectura y escritura de los datos tabulares, es la única
dependencia externa del flujo), y de la estándar `os` (recorrido y rutas),
`re` (detectar año y mes), `json` (leer los encabezados), `csv` (constante
`QUOTE_NONE`).

**Los cuatro parámetros de lectura que importan**, todos verificados leyendo el
`.txt` en crudo:

| Parámetro | Por qué |
|---|---|
| `sep=';'` | El delimitador real es punto y coma. Con la coma por defecto pandas rompe el archivo en columnas erráticas y termina en `ParserError`. |
| `encoding='latin-1'` | El archivo viene en ISO-8859-1. Con `utf-8` falla al toparse con una tilde o "ñ". |
| `header=None` | El archivo no trae fila de encabezado; los nombres se asignan aparte. |
| `dtype=str` | Evita que pandas convierta a número los códigos con ceros a la izquierda: sin esto `03021410` se vuelve `3021410`. |
| `quoting=csv.QUOTE_NONE` | Las glosas traen comillas dobles sueltas. Por defecto pandas las lee como delimitador de texto: si quedan impares sigue hacia la línea siguiente y **fusiona registros en silencio**. Costó 1.173 filas perdidas antes de detectarse. |

| Función | Qué hace |
|---|---|
| `cargar_encabezados(ruta_layouts)` | Lee `02_Datos/external/aduanas/layout_dus.json` y devuelve los cuatro layouts oficiales. Se leen de archivo en vez de estar escritos en el script porque son 84 + 6 + 7 + 178 nombres ya validados contra datos reales. |
| `identificar_archivo(ruta_txt)` | El corazón de la automatización. Deduce **proceso** (busca `exporta`/`importa`), **año** (4 dígitos), **mes** (nombre completo, y si no, abreviatura como palabra suelta) y **subtipo** (`bulto` → bultos, `transporte` → documentos de transporte, si no → principal). Busca primero en el nombre del archivo y luego en la ruta completa. Devuelve `None` si no logra identificarlo, para que el archivo se reporte y se salte en vez de procesarse mal. |
| `convertir_txt_a_csv(ruta_txt, ruta_csv, encabezados)` | Lee el `.txt` con los parámetros de la tabla anterior, **valida que la cantidad de columnas coincida con el layout esperado** y solo entonces escribe. Si no coincide, avisa y no escribe nada. Usa escritura atómica: genera un `.parcial` y lo renombra al terminar, para que una interrupción no deje un CSV truncado que la corrida siguiente daría por bueno. |
| `procesar_todo(origen, destino, layouts)` | Recorre el árbol con `os.walk`, identifica cada `.txt`, elige el layout según la combinación proceso/subtipo, arma la carpeta y el nombre de salida, y salta lo ya convertido. Al final resume convertidos, ya existentes, sin identificar y con error. |

**Los cuatro layouts.** No hay uno solo, y aplicar el equivocado corrompería los
datos en silencio:

| Proceso y subtipo | Columnas | Layout |
|---|---|---|
| Exportación principal | 84 | `DUS` |
| Exportación bultos | 6 | `DUS BULTOS` |
| Exportación doc. transporte | 7 | `DUS DOC TRANSP` |
| Importación | 178 | `DIN` |

**Nombre de salida:** `proceso_año_NN_mes[_subtipo].csv`, por ejemplo
`exportacion_2003_01_enero_bultos.csv`. El número de mes va antes del nombre
para que el listado quede en orden cronológico y no alfabético.

---

### 2.4 `actualizar_memoria.py` — documento de gestión

**Vigente.** Se ejecuta al cierre de cada sesión de trabajo.

Actualiza `00_Gestion/Memoria_Progreso_Chile-Brasil.docx` **sin regenerarlo**:
agrega filas a las tablas existentes, sube la versión y la fecha, actualiza el
estado de las fuentes y reemplaza la lista de próximos pasos. Es **idempotente**:
cada entrada lleva un ID y, si ya está en el documento, se omite, así que
correrlo dos veces no duplica nada.

Para cargar una sesión nueva se agregan las entradas a las listas del encabezado
del script (`BITACORA`, `DECISIONES`, `RIESGOS`, `VERSIONES`, `PROXIMOS_PASOS`)
y se ejecuta.

**Librerías:** `python-docx` (manipular el documento Word), `pathlib`, `sys`.
Importa `fmt_celda` y `no_partir` desde `generar_memoria_progreso.py` para que
las filas nuevas tengan el mismo formato que las existentes.

| Función | Qué hace |
|---|---|
| `ids_existentes(tabla, columna)` | Devuelve el conjunto de IDs ya presentes en una columna de la tabla. Es la base de la idempotencia. |
| `agregar_filas(tabla, filas, col_id)` | Agrega al final solo las filas cuyo ID no esté ya, aplicando el formato de celda del documento. |
| `actualizar_meta(tabla, clave, valor)` | Busca una fila por su etiqueta en la tabla de metadatos de portada y actualiza su valor. Devuelve `False` si ya tenía ese valor. |
| `actualizar_estado_fuente(tabla, id_fuente, estado)` | Localiza una fuente por su ID en el inventario y cambia su columna de estado. |
| `reemplazar_proximos_pasos(doc, textos)` | Sustituye la lista de viñetas de la sección 12. Reemplaza el texto de las viñetas existentes, elimina las sobrantes e inserta las que falten. |
| `main()` | Orquesta las actualizaciones, ajusta las propiedades del archivo y guarda. |

---

## 3. Scripts de utilidad limitada

### 3.1 `generar_memoria_progreso.py` — **NO ELIMINAR**

Creó el `.docx` desde cero una sola vez (2026-08-16). **No debe volver a
ejecutarse**: sobrescribiría el documento entero y se perdería todo lo
acumulado.

Aunque como programa ya cumplió su función, **no se puede borrar**:
`actualizar_memoria.py` importa de él `fmt_celda` y `no_partir`. Eliminarlo
rompería el actualizador de la memoria.

**Librerías:** `python-docx` a bajo nivel, incluida manipulación directa del XML
(`docx.oxml.OxmlElement`, `qn`) para cosas que la API no cubre: sombreado de
celdas, anchos de columna fijos vía `tblGrid`, repetición de encabezado de tabla
entre páginas, y el campo `PAGE` del pie.

Sus funciones son ayudantes de formato: `sombrear`, `_dxa`, `anchos`,
`no_partir`, `fmt_celda`, `tabla_datos`, `h`, `parrafo`, `vinneta`, `campo`, y
`construir()` que arma el documento completo.

### 3.2 `estructurar_dus.py` — superado por el flujo actual

Pipeline anterior, más elaborado: leía los `.txt` de exportaciones, separaba los
dos niveles que el archivo mezcla (cabecera del DUS e ítem de mercancía),
conciliaba los tres archivos mensuales, pivoteaba las observaciones y producía
tablas analíticas del flujo a Brasil.

**Por qué quedó superado:** el flujo actual convierte a CSV plano y hace toda esa
transformación en SQL, dentro de la base de datos. Además solo cubre
exportaciones, no importaciones.

**Por qué conviene no borrarlo todavía:** es el que generó
`02_Datos/external/aduanas/layout_dus.json`, del que depende
`Carga_LimpiezaDatos.py`, y es donde está codificado el conocimiento validado
sobre el formato (regla de doble conteo, semántica de `NOMBRENAVE` por vía,
detección de contenedores, catálogos de vía de transporte y tipo de carga).

**Decisión pendiente del usuario:** si se confirma que toda la transformación se
hará en SQL, puede archivarse. El `layout_dus.json` ya existe como archivo
independiente y no se regenera.

### 3.3 `04_Analisis/perfil_preliminar_brasil.py` — depende del anterior

Genera `perfil_preliminar_brasil.md` a partir de las salidas de
`estructurar_dus.py`. Su utilidad está atada a la de aquél: si se archiva
`estructurar_dus.py`, este queda sin insumo.

**Librerías:** solo estándar — `csv`, `statistics`, `collections`, `pathlib`.

---

## 4. Problemas conocidos

### 4.1 El layout de importaciones NO es estable

Contrario a lo asumido inicialmente, el DIN cambia de estructura en los primeros
años:

| Años | Columnas |
|---|---|
| 2003-2005 | 155, 156, 157, 158, 159, 161 (varía incluso dentro del mismo año) |
| 2006 | 157 en un archivo, 178 en el resto |
| 2007-2026 | 178, estable |

El layout oficial de 178 campos **solo aplica de 2006 en adelante**. Los ~45
archivos de 2003-2005 no se pueden convertir sin conseguir la documentación de
esos formatos antiguos. El script los detecta y los salta sin escribir nada, que
es el comportamiento correcto, pero quedan fuera del alcance.

En exportaciones no ocurre: 84 / 6 / 7 columnas se mantienen de 2003 a 2026.

### 4.2 Nombres abreviados que la detección de subtipo no reconoce

`identificar_archivo()` busca `bulto` y `transporte` en el nombre, pero Aduanas
usa abreviaturas en varios años:

| Patrón real | Archivos | Se clasifica como | Debería ser |
|---|---|---|---|
| `... - Dtran.txt` | 240 | principal | doctransporte |
| `... EXPO BUL.txt` | 4 | principal | bultos |

Esos archivos reciben el layout de 84 columnas, no calzan con sus 7 o 6 reales,
y el script los salta con aviso. No se corrompen datos, pero no se convierten.
**Pendiente de corregir** agregando los patrones `dtran` y `bul` a la detección.

### 4.3 Carpetas vacías

`procesar_todo()` crea la carpeta de destino antes de intentar la conversión, así
que cuando ésta falla queda un directorio vacío (ej. `Importaciones2003`,
`Importaciones2005`). Es cosmético, no afecta los datos.

---

## 5. Entorno

**Intérprete:** el sistema no tiene el comando `python`, solo `python3`. Hay tres
entornos y **solo uno tiene pandas**:

| Entorno | pandas |
|---|---|
| `/usr/bin/python3` | no |
| `/home/benja/.venv` | no |
| `03_Scripts/.venv` | **sí**, 3.0.5 |

Ejecutar siempre con `03_Scripts/.venv/bin/python3`, o activando el entorno:

```bash
cd 03_Scripts
source .venv/bin/activate
python Carga_LimpiezaDatos.py
```

**`requirements.txt`** declara `pyspark` y `py4j`, que ningún script usa. Se
pueden quitar si no se piensa incorporar Spark.

---

## 6. Orden de ejecución

```bash
cd "/home/benja/Archivo.Personal/03_Proyectos/Actividades_Proyectos/Chile-Brasil_LogisticaYComercio"

# 1. descarga (solo si hay meses nuevos publicados)
03_Scripts/.venv/bin/python3 03_Scripts/descargar_aduanas.py

# 2. extracción de los comprimidos nuevos
03_Scripts/.venv/bin/python3 03_Scripts/extraer_comprimidos.py

# 3. conversión y estandarización
03_Scripts/.venv/bin/python3 03_Scripts/Carga_LimpiezaDatos.py

# 4. carga a PostgreSQL (SQL, fuera de estos scripts)
```
