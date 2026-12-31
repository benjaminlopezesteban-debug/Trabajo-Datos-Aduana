# Chile–Brasil: Logística y Comercio

Servicio de **consultoría** sobre el comercio bilateral y la logística entre Chile y Brasil.
No es un proyecto personal.

El documento de referencia del encargo es
[`00_Gestion/Memoria_Progreso_Chile-Brasil.docx`](00_Gestion/Memoria_Progreso_Chile-Brasil.docx):
memoria viva con fases, inventario de fuentes, bitácora de sesiones, decisiones
metodológicas y riesgos. Se actualiza al cierre de cada sesión de trabajo.

La documentación técnica de los scripts, con el detalle de cada etapa y de cada
función, está en [`03_Scripts/README.md`](03_Scripts/README.md).

## Fases

| Fase | Contenido | Estado |
|------|-----------|--------|
| F1 | Identificación de datos e información (catastro y validación de fuentes) | En curso |
| F2 | Ingeniería de datos (ingesta, limpieza, homologación SACH–NCM–HS6, modelo común) | En curso: ingesta y limpieza operativas; homologación y carga pendientes |
| F3 | Capa de análisis (indicadores, visualización, hallazgos, informe) | Pendiente |

## Flujo de trabajo

El proyecto va del portal de datos abiertos a una base consultable, en etapas
encadenadas. Cada etapa deja su salida en disco y es reanudable. Los scripts
llevan un prefijo numérico de 10 en 10 que indica el orden del ciclo de vida.

```
datos.gob.cl (API CKAN)
    │
    │  1. CONSULTA DEL CATÁLOGO        Load/10_consulta_aduanas.py
    ▼
  inventario auditable de recursos (.json)
    │
    │  2. DESCARGA                     Load/20_descargar_aduanas_conciliado.py
    ▼
  02_Datos/raw/SerNacAduanas/<Tipo>2003-2026/SerNacAdu_<Tipo><AAAA>/*.rar
    │
    │  3. EXTRACCIÓN                   Load/30_extraer_comprimidos.py
    ▼
  ... /<carpeta del comprimido>/*.txt   (texto plano ISO-8859-1, sin encabezado)
    │
    │  4. LIMPIEZA Y NORMALIZACIÓN     Clean/50_*.py … 90_*.py
    ▼
  02_Datos/processed/ServNacAduan/{Export,Import,Bultos,Docs}/<AAAA>/*.csv
    │
    │  5. TRANSFORMACIÓN / CARGA       Transform/100_normalizar_anexos.py · SQL
    ▼
  PostgreSQL / base analítica
```

En paralelo:

- `Load/40_extraer_catalogos_anexo51.py` convierte el PDF del Anexo 51 en
  catálogos de referencia en `02_Datos/external/aduanas/catalogos/`.
- `Auditoria/300_evaluar_espejo.py` compara, sin modificar datos, los `.txt`
  crudos contra los CSV procesados y los `_registro_*.csv`, y deja el detalle
  en `02_Datos/processed/ServNacAduan/_evaluacion_espejo.{csv,md}`.

**Estado observado del procesamiento (2026-12-30, datos locales):** exportaciones,
bultos y documentos de transporte tienen CSV procesados de 2003 a 2026-06
(282, 282 y 281 archivos); los `.txt` crudos llegan a 2026-08. Importaciones
solo tiene 2003–2005 (layout antiguo) y 2006-01 (layout moderno), 37 CSV; faltan
247 meses. La evaluación espejo no encuentra diferencias de esquema ni de filas
entre los CSV existentes y sus registros, y ya no reporta duplicados ni
inconsistencias de registro: se completaron las 44 filas de 2014–2015 que
faltaban, se resolvieron los 16 periodos con fuente duplicada y se recuperaron
fuentes mal etiquetadas (Docs 2023-06 e Import 2009-02). La única fuente cruda
ausente es Docs 2006-01 (el comprimido oficial trae una copia de Bultos); se
omite de forma consciente y queda documentada. El ensayo del diccionario quedó
como `Export/2026/dataset_transformado_ensayo.csv`. El detalle está en
`02_Datos/processed/ServNacAduan/_evaluacion_espejo.md` y en
`00_Gestion/Notas_Datos_estructurado.md`.

## Estructura

```
00_Gestion/      Memoria de progreso, notas de datos estructurados y de logística
01_Fuentes/      Fichas de fuentes, manuales, diccionarios de datos, notas de Notion
02_Datos/
  raw/           Datos crudos tal como se descargaron. Nunca se editan.
  interim/       Salidas intermedias de limpieza y homologación
  processed/     Datasets finales, documentados y listos para análisis
  external/      Nomenclaturas, deflactores, geografías y otros datos de referencia
  analitics/     Espacio de análisis exploratorio sobre datos procesados
03_Scripts/
  Load/          consulta de catálogo, descarga, extracción y catálogos (10–40)
  Clean/         normalización por tipo y motor compartido comun.py (50–90)
  Transform/     diccionarios de catálogos y decodificación de códigos (100)
  Gestion/       generación y actualización de la memoria (200–210)
  Auditoria/     evaluación espejo de solo lectura (300)
  utilidades/    scripts de referencia auxiliares (comunas)
  _legado/       pipelines y descargadores anteriores, solo consulta
04_Analisis/     Notebooks, exploración, figuras y resultados
05_Entregables/  Informes, presentaciones y tableros para el cliente
```

## Convenciones

- **Trazabilidad**: toda cifra del informe final debe poder reconstruirse desde el
  archivo original en `02_Datos/raw/`. El dato crudo se conserva intacto; las
  transformaciones generan archivos nuevos.
- **Nomenclatura pivote**: HS6, único nivel comparable entre SACH (Chile) y NCM (Brasil).
- **Nombres de archivo crudo de Aduanas**: se conserva el nombre original
  publicado en el portal. Si dos recursos colisionan, se desambigua con un hash
  corto de la URL. Los datos externos de referencia siguen la convención
  `<fuente>_<contenido>_<AAAAMMDD-extraccion>.<ext>`.
- **Nombres de archivo procesado**: `<proceso>_<AAAA>_<NN>_<mes>[_subtipo].csv`,
  p. ej. `exportacion_2003_01_enero_bultos.csv`.
- **Un archivo por mes**: si un mes viene con problemas, se regenera y recarga
  solo ese, sin tocar el resto.
- **Datos fuera de git**: `02_Datos/` está ignorado salvo los `.gitkeep`; se versiona el
  código y la documentación, no los datasets.
- **Catálogos como fuente única**: `Transform/diccionario_anexos_dus.py` carga
  los diccionarios desde `02_Datos/external/aduanas/catalogos/cat_*.csv`, no
  mantiene copias propias.

## Entorno

Los scripts se ejecutan con el entorno virtual de `03_Scripts`:

```bash
cd 03_Scripts
source .venv/bin/activate
```

Requiere además `7zip` y `unrar` para extraer comprimidos, y `poppler-utils`
para los catálogos del Anexo 51. El orden de ejecución completo está en
[`03_Scripts/README.md` §12](03_Scripts/README.md#12-orden-de-ejecución).

## Regenerar la memoria

`03_Scripts/Gestion/200_generar_memoria_progreso.py` crea el `.docx` desde cero.
Se usó una única vez, en la apertura del proyecto: **no debe volver a ejecutarse**
porque sobrescribiría el documento existente. Las actualizaciones se hacen con
`03_Scripts/Gestion/210_actualizar_memoria.py`, que conserva las ediciones
manuales.
