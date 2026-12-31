# Documentación técnica de los scripts

Proyecto Chile-Brasil: Logística y Comercio. Estado al 2026-12-30.

Documenta el flujo ETL completo: qué hace cada script, en qué etapa vive, cómo
se encadenan, qué archivos producen y qué decisiones de diseño los explican.

---

## 1. Organización por etapas

Los scripts están agrupados por ciclo de vida. El prefijo numérico de 10 en 10
indica el orden de procesamiento; los scripts sin prefijo son módulos de apoyo.

| Carpeta | Etapa | Prefijos | Propósito |
|---|---|---|---|
| `Load/` | Ingesta | 10–40 | Consultar catálogo, descargar, extraer `.txt` y extraer catálogos del Anexo 51 |
| `Clean/` | Limpieza | 50–90 | Normalizar cada tipo de archivo a un esquema común, con un motor compartido (`comun.py`) |
| `Transform/` | Transformación | 100 | Decodificar códigos a glosas con los catálogos del Anexo 51 |
| `Gestion/` | Gestión | 200–210 | Generar (una sola vez) y actualizar la memoria de progreso |
| `Auditoria/` | Auditoría | 300 | Evaluación espejo de solo lectura entre crudos, procesados y registros |
| `utilidades/` | Apoyo | — | Utilidades de referencia que no forman parte del ETL (`comunas.py`) |
| `_legado/` | Legado | — | Pipelines, descargadores y esqueletos anteriores; se conservan solo como referencia |

---

## 2. Flujo de trabajo

```
datos.gob.cl (API CKAN)
      │
      │  1. CONSULTA DEL CATÁLOGO
      │     Load/10_consulta_aduanas.py
      ▼
  02_Datos/raw/SerNacAduanas/_aduanas_rar_reducido.json
      │
      │  2. DESCARGA
      │     Load/20_descargar_aduanas_conciliado.py
      ▼
  02_Datos/raw/SerNacAduanas/
      Exportaciones2003-2026/SerNacAdu_Exportaciones<AAAA>/*.rar
      Importaciones2003-2026/SerNacAdu_Importaciones<AAAA>/*.rar
      Otros/
      _manifiesto_aduanas.json  ·  _descarga_aduanas.log
      │
      │  3. EXTRACCIÓN
      │     Load/30_extraer_comprimidos.py
      ▼
  <carpeta del comprimido>/*.txt     (texto plano ISO-8859-1, sin encabezado)
      │
      │  4. LIMPIEZA Y NORMALIZACIÓN
      │     Clean/50_normalizar_dus.py        → Export
      │     Clean/60_normalizar_bultos.py     → Bultos
      │     Clean/70_normalizar_doctransp.py  → Docs
      │     Clean/80_normalizar_din.py        → Import (2006+)
      │     Clean/90_normalizar_din_antiguo.py → Import (2003-2005)
      ▼
  02_Datos/processed/ServNacAduan/<Tipo>/<AAAA>/<proceso>_<AAAA>_<NN>_<mes>[_subtipo].csv
  02_Datos/processed/ServNacAduan/<Tipo>/_registro_<tipo>.csv
      │
      │  5. TRANSFORMACIÓN / ENRIQUECIMIENTO
      │     Transform/100_normalizar_anexos.py    (códigos → glosas)
      │     Carga a PostgreSQL (SQL fuera de estos scripts)
      ▼
  Base analítica

  Auditoría en paralelo (solo lectura):
      Auditoria/300_evaluar_espejo.py
      → 02_Datos/processed/ServNacAduan/_evaluacion_espejo.csv y .md
```

En paralelo a la ingesta, `Load/40_extraer_catalogos_anexo51.py` convierte el
PDF del Anexo 51 en catálogos de referencia:

```
01_Fuentes/Compendio de Normas. Anexo 51.pdf
      │
      ▼
02_Datos/external/aduanas/catalogos/cat_<nombre>.csv y .xlsx
```

### 2.1 Reglas transversales

- **Idempotencia.** Cada etapa salta lo que ya está hecho. Se puede reanudar sin
  repetir el trabajo anterior y agregar meses nuevos sin rehacer el histórico.
- **Escritura atómica.** Los CSV se escriben primero como `.parcial` y se
  renombran al terminar. Una interrupción no deja un archivo truncado que la
  corrida siguiente daría por bueno.
- **Trazabilidad.** Cada fila normalizada conserva `archivo_origen`,
  `layout_columnas`, `proceso`, `anio`, `mes` y `periodo`.
- **El ancho manda sobre el nombre.** El tipo de layout se decide contando
  columnas, no confiando en el nombre del archivo: Aduanas rotula mal algunos
  archivos.
- **Un archivo por mes.** Si un mes viene con problemas, se regenera y recarga
  solo ese, sin tocar el resto.
- **Rutas relativas a la raíz del proyecto.** Todos los scripts calculan la raíz
  con `Path(__file__).resolve().parents[2]` (o `parents[1]` dentro de `Load/` si
  el script solo vive ahí). No quedan rutas absolutas dependientes del usuario.

---

## 3. Etapa Load — ingesta (10–40)

### 3.1 `10_consulta_aduanas.py`

**Vigente.** Se ejecuta antes de descargar para auditar qué publica el portal.

Consulta la API CKAN de datos.gob.cl, filtra por la organización de Aduanas y
genera `02_Datos/raw/SerNacAduanas/_aduanas_rar_reducido.json` con el inventario
de datasets y recursos `.rar`: nombre, formato, tamaño y URL. Sirve para
comparar lo publicado contra lo ya descargado y detectar faltantes.

**Librerías:** `requests`, `json`, `collections`, `urllib.parse`, `pathlib`.

| Función | Qué hace |
|---|---|
| `es_rar(recurso)` | Determina si un recurso es `.rar` por formato, URL o nombre. |
| `obtener_tamano(recurso, sesion)` | Usa el tamaño que declara CKAN; si falta, hace un `HEAD`. |
| `descargar_conjuntos(sesion)` | Pagina `package_search` hasta agotar los resultados. |
| `pertenece_a_organizacion(conjunto)` | Filtra por la organización de Aduanas. |
| `consultar_aduanas()` | Recorre recursos, resume formatos y escribe el JSON. |

### 3.2 `20_descargar_aduanas_conciliado.py`

**Vigente. Es el descargador de referencia.**

Descarga `.rar`, `.zip` y `.7z` del Servicio Nacional de Aduanas y los organiza
por tipo y año. Conserva el nombre original del archivo publicado; si dos
recursos distintos colisionan en la misma ruta, desambigua con un hash corto de
la URL.

**Destino:**

```
02_Datos/raw/SerNacAduanas/
  Exportaciones2003-2026/SerNacAdu_Exportaciones<AAAA>/<archivo>
  Importaciones2003-2026/SerNacAdu_Importaciones<AAAA>/<archivo>
  Otros/<archivo>
  _manifiesto_aduanas.json  ·  _descarga_aduanas.log
```

**Reanudable.** Omite un archivo si coincide con el manifiesto, con el tamaño
declarado por el portal o, si no hay tamaño, si tiene firma de comprimido válida.

**Librerías:** solo biblioteca estándar (`urllib`, `json`, `hashlib`, `re`,
`shutil`, `pathlib`, `dataclasses`, `collections`, `time`).

| Función / clase | Qué hace |
|---|---|
| `Logger` | Mensajería a consola y a `_descarga_aduanas.log`. |
| `reintentar(operacion, etiqueta, log)` | Reintenta con espera creciente si el error es reintentable. |
| `api_get(url, log)` | GET a CKAN, valida `success` y `result`, distingue errores de red y HTTP. |
| `catalogo(log)` | Pagina los datasets de Aduanas hasta agotarlos. |
| `tipo_y_anio(titulo)` / `carpeta(titulo)` | Derivan la carpeta de destino desde el título. |
| `nombre_archivo(recurso, ext)` | Sanea el nombre, decodifica la URL y evita rutas maliciosas. |
| `construir_tareas(datasets, formatos, log)` | Arma las tareas y desambigua colisiones de nombre. |
| `Manifiesto` | Registra tamaño real y URL de cada descarga para reanudar. |
| `esta_completo(t, manifiesto)` | Decide si un archivo ya se puede omitir. |
| `descargar(t, log)` | Descarga a `.parcial`, valida tamaño y firma, y renombra de forma atómica. |
| `main()` | Catálogo, filtros, plan, ejecución y resumen. |

**CLI:** `--dry-run`, `--forzar`, `--solo-anio AAAA`, `--tipo {exportaciones,importaciones,otros}`,
`--formatos rar,zip,7z`, `--file PATRON`, `-v`.

### 3.3 `30_extraer_comprimidos.py`

**Vigente.** Descomprime los `.rar` y `.zip` dejando el contenido en una carpeta
con el mismo nombre del comprimido.

Su parte no trivial es el manejo de **volúmenes multiparte**: Aduanas publica
muchos meses partidos en `nombre.part01.rar` … `partNN.rar`. El script invoca al
descompresor solo sobre la primera parte para que él encadene el resto.

**Requisito externo:** `sudo apt install 7zip unrar`. En Ubuntu 24.04 los
paquetes `p7zip-full` y `p7zip-rar` son transicionales vacíos y no sirven.

**Librerías:** solo estándar (`os`, `re`, `shutil`, `subprocess`, `sys`, `pathlib`).

| Función | Qué hace |
|---|---|
| `detectar_herramientas()` | Busca `7zz`, `7z`, `unrar`, `unar` y `unzip` en el `PATH`. |
| `comando_extraccion(archivo, destino, herramientas)` | Arma el comando según formato y herramienta disponible; prioriza `unrar` para RAR. |
| `listar_comprimidos(carpeta_origen)` | Recorre el árbol y descarta las partes 02 en adelante de cada volumen. |
| `ya_extraido(destino)` | Salta la carpeta si ya contiene algún `.txt`. |
| `main()` | Verifica herramientas, extrae y resume extraídos, omitidos y fallidos. |

### 3.4 `40_extraer_catalogos_anexo51.py`

**Vigente.** Convierte el PDF del Anexo 51 del Compendio de Normas en catálogos
CSV y XLSX, listos para cargar a PostgreSQL y decodificar los campos numéricos
del microdato.

**Requisitos externos:** `pdftotext` (paquete `poppler-utils`) y `openpyxl`.

**Entrada:** `01_Fuentes/Compendio de Normas. Anexo 51.pdf`.

**Salida:** `02_Datos/external/aduanas/catalogos/cat_<nombre>.csv` y `.xlsx`.

Catálogos que extrae hoy: `tipo_operacion`, `via_transporte`,
`clausula_venta`, `forma_pago`, `modalidad_venta`, `tipo_bulto`.

| Función | Qué hace |
|---|---|
| `texto_pdf()` | Extrae el texto del PDF con `pdftotext -layout`. |
| `seccion(lineas, anexo)` | Aísla el contenido de un subanexo, tomando la última aparición del título. |
| `pares_glosa_codigo(lineas, largo_cod)` | Parsea tablas con el código al final de la línea. |
| `codigo_primero(lineas)` | Parsea tablas con el código al inicio (tipo de bulto). |
| `escribir(nombre, cabecera, filas)` | Deduplica, ordena y escribe CSV y XLSX. |

Quedan pendientes por formato irregular en el PDF: 51-1 aduanas, 51-9 países,
51-11 puertos, 51-24 unidades y 51-34 acuerdos. Por eso los catálogos
`cat_region_origen.csv`, `cat_aduana.csv`, `cat_comuna_operador.csv` y
`cat_tipo_carga.csv` se generaron a partir de los diccionarios históricos;
`100_normalizar_anexos.py` los necesita para decodificar. Los catálogos
`cat_clausula_venta.csv`, `cat_forma_pago.csv` y `cat_modalidad_venta.csv`
existen pero solo tienen cabecera porque el PDF no se pudo parsear todavía.

---

## 4. Etapa Clean — limpieza y normalización (50–90)

### 4.1 `comun.py` — motor compartido

**Vigente. Es el núcleo de la etapa.**

No se ejecuta solo. Cada `normalizar_*.py` lo importa y le entrega su
configuración de layout. Centraliza la mecánica que comparten todos los tipos:
identificar el periodo, leer con los parámetros correctos, normalizar tipos,
escribir de forma atómica y registrar el resultado.

**Librerías:** `pandas` y biblioteca estándar (`argparse`, `csv`, `os`, `re`,
`pathlib`).

**Rutas** (resueltas desde la raíz del proyecto con `parents[2]`):

```python
ORIGEN  = 02_Datos/raw/SerNacAduanas
DESTINO = 02_Datos/processed/ServNacAduan
```

**Parámetros de lectura**, cada uno corrige un defecto verificado del formato:

| Parámetro | Valor | Por qué |
|---|---|---|
| `sep` | `';'` | El delimitador real es punto y coma. |
| `encoding` | `'latin-1'` | Los archivos vienen en ISO-8859-1. |
| `header` | `None` | No traen fila de encabezado. |
| `dtype` | `str` | Preserva ceros a la izquierda en los códigos. |
| `quoting` | `csv.QUOTE_NONE` | Las glosas traen comillas sueltas que fusionan filas. |

| Función | Qué hace |
|---|---|
| `identificar(ruta)` | Deduce proceso, año y mes desde el nombre del archivo y las carpetas contenedoras; `None` si no lo logra. |
| `contar_columnas(ruta)` | Cuenta las columnas de la primera línea sin cargar el archivo. |
| `extraer(ruta, campos, ancho)` | Lee solo las columnas del modelo analítico con `usecols`; omite las posiciones que caen fuera del ancho real. |
| `fecha(serie)` | `DDMMYYYY` → `YYYY-MM-DD`; trata `00000000` como nulo. |
| `numero(serie)` | Decimal con coma → decimal con punto. |
| `derivar_hs(df, columna)` | Agrega `hs2`, `hs4` y `hs6` desde el código arancelario de 8 dígitos. |
| `consolidar_descripcion(df, base, atributos)` | Separa el código interno y reconstruye la descripción completa repartida entre `NOMBRE` y atributos. |
| `aplicar_tipos(df, fechas, numeros)` | Convierte fechas y numéricos y limpia espacios de los textos. |
| `escribir(df, salida)` | Escritura atómica: `.csv.parcial` y renombrado al terminar. |
| `ruta_salida(carpeta, info, sufijo)` | Arma `<Destino>/<carpeta>/<año>/<proceso>_<año>_<NN>_<mes><sufijo>.csv`. |
| `ejecutar(cfg)` | Orquestador genérico: recorre los `.txt`, filtra por tipo y periodo, aplica el `post`, inserta trazabilidad, reindexa al esquema y registra. |
| `guardar_registro(cfg, resultados)` | Escribe `_registro_<tipo>.csv` acumulando la corrida más reciente de cada archivo. |

**Configuración que recibe `ejecutar(cfg)`:**

| Clave | Contenido |
|---|---|
| `tipo` | Nombre corto del tipo, para mensajes y registro. |
| `carpeta` | Subcarpeta de salida (`Export`, `Bultos`, `Docs`, `Import`). |
| `sufijo` | Sufijo del nombre de archivo (`""` para los principales). |
| `proceso` | `exportacion`, `importacion` o `None` para ambos. |
| `acepta` | Función `ancho -> bool` que decide si el archivo es de ese tipo. |
| `campos` | Diccionario `{campo_canonico: indice_0based}`. |
| `esquema` | Lista de columnas de salida, en orden. |
| `fechas` / `numeros` | Columnas a convertir a fecha o a número. |
| `post` | Función `(df, info, ancho) -> df` para derivaciones propias del tipo. |
| `sobrescribe` | `True` para rehacer siempre. |

### 4.2 `50_normalizar_dus.py` — exportaciones, archivo principal

**Vigente.** Procesa el DUS de 84 columnas, layout estable 2003-2026.

- **Grano:** un registro por ítem de mercancía, con los campos de cabecera
  repetidos en cada ítem.
- **Selección:** lee 42 de las 84 columnas; conserva los campos de relevancia
  alta y los medios estructuralmente necesarios. El resto queda intacto en
  `02_Datos/raw`.
- **Salida:** `02_Datos/processed/ServNacAduan/Export/<año>/exportacion_<año>_<NN>_<mes>.csv`.
- **Derivaciones:** acuerdo comercial desde el código 68 en las tres
  observaciones, descripción consolidada, `base_valoracion = "FOB"` y
  `hs2`/`hs4`/`hs6`.
- **Uso:** `python3 03_Scripts/Clean/50_normalizar_dus.py [--anio 2026] [--rehacer]`.

### 4.3 `60_normalizar_bultos.py` — exportaciones, bultos

**Vigente.** Procesa el archivo hijo de 6 columnas. Grano: un registro por bulto
declarado. Se enlaza con el DUS por `id_declaracion` + `fecha_aceptacion`.

- **Salida:** `02_Datos/processed/ServNacAduan/Bultos/<año>/exportacion_<año>_<NN>_<mes>_bultos.csv`.
- **Limitación:** `identificacion_bulto` es texto libre de marcas, no un
  registro de contenedores. No sirve para estimar TEU.
- **Uso:** `python3 03_Scripts/Clean/60_normalizar_bultos.py [--anio 2026] [--rehacer]`.

### 4.4 `70_normalizar_doctransp.py` — exportaciones, documentos de transporte

**Vigente.** Procesa el archivo hijo de 7 columnas. Es la pieza central de la
capa logística: el archivo principal de exportaciones no trae nave ni número de
viaje. Se enlaza por `id_declaracion` + `fecha_aceptacion`.

- **Salida:** `02_Datos/processed/ServNacAduan/Docs/<año>/exportacion_<año>_<NN>_<mes>_doctransp.csv`.
- **Derivaciones:** `scac` (primeras cuatro letras del documento de transporte) y
  `formato_documento` (`conocimiento_embarque_scac`, `guia_aerea_iata`, `otro`,
  `sin_numero`).
- **Cuidado:** `nave` solo es una nave real en vía marítima. En vía aérea trae
  aerolínea o número de vuelo; en terrestre se reutiliza con patentes, empresas
  o fechas. Filtrar por vía antes de analizar naves.
- **Uso:** `python3 03_Scripts/Clean/70_normalizar_doctransp.py [--anio 2026] [--rehacer]`.

### 4.5 `80_normalizar_din.py` — importaciones, layout moderno

**Vigente.** Procesa el DIN de 178 columnas, estable desde 2006.

- **Grano:** un registro por ítem de mercancía.
- **Selección:** lee 36 de las 178 columnas. Las 142 restantes son en su mayoría
  trámite tributario sin relación con comercio ni logística.
- **Salida:** `02_Datos/processed/ServNacAduan/Import/<año>/importacion_<año>_<NN>_<mes>.csv`.
- **Derivaciones:** `acuerdo_comercial` desde el campo propio, descripción
  consolidada, `base_valoracion = "CIF"` y `hs2`/`hs4`/`hs6`.
- **Uso:** `python3 03_Scripts/Clean/80_normalizar_din.py [--anio 2026] [--rehacer]`.

### 4.6 `90_normalizar_din_antiguo.py` — importaciones, layout antiguo

**Vigente.** Procesa los periodos 2003-2005, con archivos de 150 a 177 columnas
que varían incluso dentro del mismo año.

- **Hallazgo:** el layout antiguo es un prefijo del moderno; las posiciones
  coinciden hasta donde alcanza el archivo. Lo que falta son las posiciones 158
  en adelante.
- **Consecuencia:** `arancel` y `valor_item` caen fuera del archivo y quedan
  nulos; el resto se recupera. `layout_columnas` registra el ancho real para
  poder filtrar estos periodos en SQL.
- **Reutiliza** `CAMPOS`, `ESQUEMA` y `post` de `80_normalizar_din.py`, que carga
  dinámicamente con `importlib.import_module` por el prefijo numérico.
- **Sobrescribe siempre**, porque es una pasada correctiva sobre periodos que
  otros procesos pudieron dejar incompletos.
- **Salida:** la misma carpeta que el layout moderno, para unificar la serie.
- **Uso:** `python3 03_Scripts/Clean/90_normalizar_din_antiguo.py [--anio 2003]`.

---

## 5. Etapa Transform — transformación (100)

### 5.1 `100_normalizar_anexos.py`

**Prototipo de transformación.** Ya no está en `Clean/`: usa los catálogos de
referencia, no el motor de normalización. Lee un CSV ya normalizado y reemplaza
los códigos numéricos y de carácter por las glosas del Anexo 51, usando
`diccionario_anexos_dus.py`. Informa cobertura, vacíos, valores no parseables y
huérfanos por columna.

- **Columnas numéricas:** `aduana`, `region_origen`, `tipo_operacion`,
  `comuna_operador`, `via_transporte`.
- **Columnas de carácter:** `tipo_carga`.
- **CLI:**
  `python3 03_Scripts/Transform/100_normalizar_anexos.py --entrada <csv> [--salida <csv>]`
- **Salida por defecto:** `<entrada>_anexos.csv` junto al archivo de entrada.
  Nunca sobrescribe el procesado original.

### 5.2 `diccionario_anexos_dus.py`

**Cargador de catálogos, no una copia de datos.** Define
`REGION_ORIGEN`, `ADUANA`, `TIPO_OPERACION`, `COMUNA_OPERADOR`,
`VIA_TRANSPORTE` y `TIPO_CARGA` leyendo
`02_Datos/external/aduanas/catalogos/cat_<nombre>.csv`.

La fuente única de verdad son esos CSV. Si falta un catálogo o está vacío, el
módulo falla con un mensaje que indica qué revisar; para `tipo_operacion` la
glosa compuesta del PDF se recorta a la descripción larga (se descarta la
abreviatura separada por espacios múltiples).

---

## 6. Scripts de gestión (200–210)

### 6.1 `200_generar_memoria_progreso.py` — **NO ELIMINAR**

Creó el `.docx` desde cero una sola vez (2026-08-16). **No debe volver a
ejecutarse**: sobrescribiría el documento entero y se perdería todo lo
acumulado.

Aunque como programa ya cumplió su función, no se puede borrar:
`210_actualizar_memoria.py` importa de él `fmt_celda` y `no_partir`.

### 6.2 `210_actualizar_memoria.py`

**Vigente.** Se ejecuta al cierre de cada sesión de trabajo.

Actualiza `00_Gestion/Memoria_Progreso_Chile-Brasil.docx` sin regenerarlo:
agrega filas a las tablas existentes, sube la versión y la fecha, actualiza el
estado de las fuentes y reemplaza la lista de próximos pasos. Es idempotente:
cada entrada lleva un ID y, si ya está en el documento, se omite.

Para cargar una sesión nueva se agregan las entradas a las listas del encabezado
(`BITACORA`, `DECISIONES`, `RIESGOS`, `VERSIONES`, `PROXIMOS_PASOS`) y se
ejecuta:

```bash
python3 03_Scripts/Gestion/210_actualizar_memoria.py
```

**Librerías:** `python-docx`, `pathlib`, `importlib`. Importa `fmt_celda` y
`no_partir` desde `200_generar_memoria_progreso.py`.

---

## 7. Etapa Auditoría — evaluación espejo (300)

### 7.1 `300_evaluar_espejo.py`

**Vigente. Solo lectura sobre los datos.** Cruza, para cada uno de los cuatro
tipos de salida (`Export`, `Bultos`, `Docs`, `Import`):

1. los `.txt` crudos en `02_Datos/raw/SerNacAduanas` (existencia, ancho real y
   duplicados del mismo mes);
2. los CSV procesados en `02_Datos/processed/ServNacAduan` (existencia,
   cabecera contra el `ESQUEMA` del normalizador y cantidad de filas);
3. los `_registro_*.csv` (existencia, estado y filas declaradas).

La identificación del periodo y del ancho reutiliza `Clean/comun.py` para no
duplicar reglas. El cruce de registro es estricto por tipo + año + mes (no por
nombre de archivo, porque hay `.txt` homónimos en carpetas de años distintos).

**Salidas** (`02_Datos/processed/ServNacAduan/`, fuera de Git):

- `_evaluacion_espejo.csv`: una fila por `.txt` crudo con estado de fuente,
  salida procesada, esquema, filas, registro y observaciones.
- `_evaluacion_espejo.md`: resumen por tipo, meses sin CSV, meses sin fuente
  cruda dentro del rango, duplicados de fuente, inconsistencias de registro,
  archivos procesados huérfanos, crudos no clasificados y estados de registro.

**Uso:**

```bash
python3 03_Scripts/Auditoria/300_evaluar_espejo.py
```

No regenera ni modifica ningún archivo de datos. Los archivos `*_ensayo.csv`
(salidas del prototipo de anexos) no se auditan como tablas mensuales. El
resultado de la corrida anterior se conserva en `_evaluacion_espejo.md`; el
resumen observado al 2026-12-30 está en §10.1.

---

## 8. Utilidades y legado

### 8.1 `utilidades/comunas.py`

**Utilidad de referencia, no forma parte del ETL.** Genera
`utilidades/comunas.json` a partir del paquete `chile-hub` (`pip install
chile-hub`). Sirve para mantener la tabla de comunas del proyecto.

### 8.2 `_legado/`

Se conserva solo como referencia histórica; no forma parte del flujo actual ni
recibe mantenimiento.

| Archivo | Estado |
|---|---|
| `_legado/descargar_aduanas.py` | Variante anterior del descargador, solo `.rar`, con otra estructura de destino |
| `_legado/descargar_observatorioLogistico.py` | Esqueleto sin implementación para el Observatorio Logístico |
| `_legado/DescargaAduanansOriginal.py` | Primera versión del descargador, solo referencia |
| `_legado/estructurar_dus.py` | Pipeline anterior que separaba cabecera e ítem del DUS y conciliaba los tres archivos mensuales; generó `layout_dus.json` |
| `_legado/view.py` | Esqueleto que leía un CSV procesado y mostraba las primeras filas |

Los scripts `Clean/_superado/Carga_LimpiezaDatos.py` y
`Clean/_superado/carga_limpieza_BORRADOR.py` se eliminaron del árbol; quedan en
el historial de Git.

---

## 9. Modelo de datos de salida

### 9.1 Tablas

| Carpeta | Archivo | Grano | Clave de unión | Base de valor |
|---|---|---|---|---|
| `Export/` | `exportacion_<año>_<NN>_<mes>.csv` | Ítem de mercancía DUS | `id_declaracion` + `fecha_aceptacion` | FOB |
| `Bultos/` | `exportacion_<año>_<NN>_<mes>_bultos.csv` | Bulto declarado | `id_declaracion` + `fecha_aceptacion` | — |
| `Docs/` | `exportacion_<año>_<NN>_<mes>_doctransp.csv` | Documento de transporte | `id_declaracion` + `fecha_aceptacion` | — |
| `Import/` | `importacion_<año>_<NN>_<mes>.csv` | Ítem de mercancía DIN | `id_declaracion` + `fecha_aceptacion` | CIF |

### 9.2 Layouts de origen

| Proceso y subtipo | Columnas | Script |
|---|---|---|
| Exportación principal | 84 | `Clean/50_normalizar_dus.py` |
| Exportación bultos | 6 | `Clean/60_normalizar_bultos.py` |
| Exportación doc. transporte | 7 | `Clean/70_normalizar_doctransp.py` |
| Importación moderna (2006+) | 178 | `Clean/80_normalizar_din.py` |
| Importación antigua (2003-2005) | 150-177 | `Clean/90_normalizar_din_antiguo.py` |

### 9.3 Campos derivados y pivote

- `hs2`, `hs4`, `hs6`: se derivan del código arancelario de 8 dígitos. **HS6 es
  el nivel pivote**, porque es lo único comparable con la NCM brasileña.
- `descripcion`: une `NOMBRE` y sus seis atributos, que Aduanas reparte en
  varios campos.
- `acuerdo_comercial`: en exportaciones sale de la observación con código 68; en
  importaciones, de un campo propio.
- `base_valoracion`: explicita FOB (exportaciones) o CIF (importaciones) para no
  sumar bases incompatibles.

### 9.4 Registro de procesamiento

Cada carpeta de tipo tiene un `_registro_<tipo>.csv` con una fila por archivo
procesado: `tipo`, `anio`, `mes`, `archivo_origen`, `columnas_origen`, `filas` y
`estado` (`ok`, `ya existe` o `ERROR: ...`). Es la base para auditar el avance y
detectar meses faltantes.

---

## 10. Estado observado y problemas conocidos

### 10.1 Estado de los datos (2026-12-30)

Instantánea de los datos locales; no se versiona en Git:

| Tipo | `.txt` crudos | CSV procesados | Años con salida | Meses sin CSV |
|---|---:|---:|---|---|
| Export | 284 | 282 | 2003-2026 | 2026-07 y 2026-08 |
| Bultos | 284 | 282 | 2003-2026 | 2026-07 y 2026-08 |
| Docs | 283 | 281 | 2003-2026 | 2026-07 y 2026-08 |
| Import | 284 | 37 | 2003-2006 | 247 meses: 2006-02..2026-08 |

Import solo tiene procesados 2003-2005 (layout antiguo) y 2006-01 (layout
moderno); el resto de la serie moderna está pendiente. Los `.txt` crudos llegan
a 2026-08 para todos los tipos. La única fuente cruda ausente en el rango es
Docs 2006-01: el comprimido oficial de ese mes contiene una copia idéntica del
archivo de Bultos, no de Documentos de Transporte; se omite de forma consciente
y queda documentado en `00_Gestion/Notas_Datos_estructurado.md`.

### 10.2 Correcciones aplicadas a la conciliación (2026-12-30)

- **Registros completados:** se agregaron las 44 filas faltantes de 2014–2015
  (Export 15, Bultos 14, Docs 15). Ahora todos los CSV procesados tienen su
  fila de registro y los conteos de filas coinciden.
- **Duplicados resueltos:** se eliminaron los 16 duplicados detectados. En
  Bultos 2006-01 y 2019-10 se conservó la copia canónica en su carpeta de
  Bultos y se borró la copia idéntica mal etiquetada o duplicada. Para Import
  2007 se conservó la versión por partes (`*-2007-importaciones`, conjunto
  `15fa27c6`, publicada en 2017, con más filas y `NUM_UNICO_IMPORTADOR`
  estable entre meses) y se borraron los `.txt` de la versión de archivo
  único (`importaciones-*-2007`, conjunto `1f9a9532`, 2026), manteniendo los
  `.rar` como respaldo.
- **Archivos mal etiquetados recuperados:** `Docs 2023-06` correspondía al
  `.txt` `Exportaciones junio mayo 2023…` (su contenido es de junio); se
  renombró a `Exportaciones junio 2023…` y se regeneraron los CSV de Docs
  2023-05 (canónico de mayo, 47.151 filas) y 2023-06 (42.541 filas). `Import
  2009-02` estaba dentro de la carpeta de 2009 con el nombre `Feb 2017…`; se
  renombró a `Feb 2009- Importaciones.txt`. Con esto quedan 0 duplicados.
- **Ensayo identificado:** `Export/2026/dataset_transformado.csv` se renombró a
  `dataset_transformado_ensayo.csv`; la auditoría ya no lo trata como huérfano.

La evaluación espejo final no reporta duplicados, inconsistencias de registro,
diferencias de esquema/filas ni archivos huérfanos o crudos sin clasificar.

### 10.3 El layout de importaciones no es estable

| Años | Columnas |
|---|---|
| 2003-2005 | 150-161 (varía incluso dentro del mismo año) |
| 2006 | 157 en un archivo, 178 en el resto |
| 2007-2026 | 178, estable |

El layout oficial de 178 campos solo aplica de 2006 en adelante. Los archivos
antiguos se procesan con `90_normalizar_din_antiguo.py`, que recupera todo
salvo `arancel` y `valor_item`.

En exportaciones no ocurre: 84 / 6 / 7 columnas se mantienen de 2003 a 2026.

### 10.4 Bultos sin información de contenedores

`identificacion_bulto` es texto libre. Al buscar el patrón ISO 6346 aparecen
muy pocos aciertos. No sirve para estimar TEU. Medir contenerización requeriría
la tabla de tipo de bulto del Anexo 51-23, que Aduanas no publica.

### 10.5 Semántica de `nave` según vía

Solo es una nave real en vía marítima (`via_transporte = 1`). En vía aérea trae
aerolínea o número de vuelo; en terrestre se reutiliza con otros datos. Hay que
filtrar por vía antes de analizarla.

### 10.6 Catálogos del Anexo 51 incompletos

El extractor de catálogos no parsea aún 51-1 aduanas, 51-9 países, 51-11
puertos, 51-24 unidades y 51-34 acuerdos. Además, `clausula_venta`, `forma_pago`
y `modalidad_venta` quedaron con solo cabecera. `cat_tipo_operacion.csv` trae la
glosa con la abreviatura al final y `cat_via_transporte.csv` usa códigos con
cero a la izquierda (`01`..`11`); `100_normalizar_anexos.py` normaliza ambos al
comparar. Los catálogos de región, aduana, comuna y tipo de carga se generaron
desde los diccionarios históricos y no se regeneran con `40_`.

---

## 11. Entorno

**Intérprete:** usar el entorno virtual de `03_Scripts`. Verificado con Python
3.12.3, pandas 3.0.5, numpy 2.5.2, requests 2.34.2, openpyxl 3.1.5 y
chile-hub 1.55.2.

```bash
cd 03_Scripts
source .venv/bin/activate
python --version
```

También se puede invocar directamente:

```bash
03_Scripts/.venv/bin/python3 03_Scripts/Clean/50_normalizar_dus.py
```

Los scripts de `Clean/` se pueden ejecutar desde la raíz del proyecto porque
Python agrega la carpeta del script a `sys.path`; así funcionan `import comun`
y las cargas dinámicas de módulos con prefijo numérico (`80_normalizar_din.py`).
`requirements.txt` declara `pandas`, `numpy`, `requests`, `openpyxl`,
`python-docx` y `chile-hub`. `pyspark`/`py4j` se retiraron: ningún script los usa.

**Dependencias externas del sistema:**

- `7zip` y `unrar` para la extracción de comprimidos.
- `poppler-utils` (`pdftotext`) para los catálogos del Anexo 51.

---

## 12. Orden de ejecución

```bash
cd "/home/benja/Archivo.Personal/03_Proyectos/Proyecto_Datos/Chile-Brasil_LogisticaYComercio"

# --- Etapa Load ---
# 1. Auditar el catálogo publicado
03_Scripts/.venv/bin/python3 03_Scripts/Load/10_consulta_aduanas.py

# 2. Descargar comprimidos nuevos (probar antes con --dry-run)
03_Scripts/.venv/bin/python3 03_Scripts/Load/20_descargar_aduanas_conciliado.py --dry-run
03_Scripts/.venv/bin/python3 03_Scripts/Load/20_descargar_aduanas_conciliado.py

# 3. Extraer .txt
03_Scripts/.venv/bin/python3 03_Scripts/Load/30_extraer_comprimidos.py

# 4. Catálogos de referencia del Anexo 51
03_Scripts/.venv/bin/python3 03_Scripts/Load/40_extraer_catalogos_anexo51.py

# --- Etapa Clean ---
# 5. Normalizar cada tipo (independientes entre sí)
03_Scripts/.venv/bin/python3 03_Scripts/Clean/50_normalizar_dus.py
03_Scripts/.venv/bin/python3 03_Scripts/Clean/60_normalizar_bultos.py
03_Scripts/.venv/bin/python3 03_Scripts/Clean/70_normalizar_doctransp.py
03_Scripts/.venv/bin/python3 03_Scripts/Clean/80_normalizar_din.py
03_Scripts/.venv/bin/python3 03_Scripts/Clean/90_normalizar_din_antiguo.py

# --- Transformación ---
# 6. Decodificar códigos de un CSV procesado (prototipo)
03_Scripts/.venv/bin/python3 03_Scripts/Transform/100_normalizar_anexos.py \
    --entrada 02_Datos/processed/ServNacAduan/Export/2026/exportacion_2026_01_enero.csv

# --- Auditoría (solo lectura) ---
# 7. Evaluación espejo
03_Scripts/.venv/bin/python3 03_Scripts/Auditoria/300_evaluar_espejo.py

# --- Carga ---
# 8. Carga a PostgreSQL (SQL, fuera de estos scripts)
```

Los pasos 1 a 5 son reanudables. Para reprocesar un mes o un año concreto se
usan los flags `--anio` y `--rehacer` de cada normalizador.

---

## 13. Historial

- **2026-12-30:** reorganización por ciclo de vida con prefijos numéricos;
  restauración de `Load/` desde Git; `diccionario_anexos_dus.py` pasó a cargar
  los catálogos CSV; se crearon `Gestion/`, `Auditoria/`, `utilidades/` y
  `_legado/`; se incorporó la evaluación espejo; se actualizaron dependencias y
  este documento.
- **2026-11-05:** commit inicial `601a54a` con ETL, Load, Extract y Clean.
