#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Actualiza la Memoria de Progreso SIN regenerarla: añade filas a las tablas
existentes y refresca los campos que cambian. Nunca sobrescribe el documento
desde cero, de modo que las ediciones manuales se conservan.

Es idempotente: cada entrada lleva un ID y, si ya está en el documento, se omite.
Para cargar una sesión nueva basta con agregarla a las listas de abajo y correrlo.

Uso:
    python3 03_Scripts/Gestion/210_actualizar_memoria.py
"""

from __future__ import annotations

from importlib import import_module
from pathlib import Path

from docx import Document

_generar = import_module("200_generar_memoria_progreso")
fmt_celda = _generar.fmt_celda
no_partir = _generar.no_partir

RAIZ = Path(__file__).resolve().parents[2]
DOC = RAIZ / "00_Gestion" / "Memoria_Progreso_Chile-Brasil.docx"

VERSION_NUEVA = "v0.5"

# Fecha de ESTA actualización: es la que se estampa en la portada del documento.
# Subirla en cada sesión nueva.
FECHA_ACTUALIZACION = "2026-08-27"

# Fecha heredada de las entradas antiguas (S-02, S-03, D-06 a D-10, v0.2).
# No tocar: cambiarla reescribiría la fecha de esas entradas si alguna vez se
# regenerara el documento desde cero.
FECHA = "2026-08-20"

# Índices de tabla en el documento (ver estructura en generar_memoria_progreso.py)
T_META, T_FUENTES, T_BITACORA = 0, 2, 3
T_DECISIONES, T_RIESGOS, T_VERSIONES = 4, 5, 9

# --------------------------------------------------------------------------
BITACORA = [
    ("2026-08-27", "S-05",
     "Extracción completa de los 1.960 volúmenes .rar, incluidos los multiparte. "
     "Rediseño del proceso de limpieza: se pasó de un script único a cinco, uno "
     "por layout (DUS, DIN, DIN antiguo, bultos, documentos de transporte), "
     "sobre un módulo común compartido. Se aplicó la selección de campos "
     "relevantes en vez de conservar el layout completo. Catálogo de los 34 "
     "problemas detectados en la fuente y clasificación estadística de las 45 "
     "variables de la capa procesada. Estructuración de las notas de trabajo.",
     "1.141 archivos .txt identificados sin fallos (36 por año en exportaciones, "
     "12 en importaciones). Salida en 02_Datos/processed/ServNacAduan separada "
     "por tipo y año, con registro de proceso por tipo. Selección: 42 de 84 "
     "campos en DUS y 36 de 178 en DIN. Ficha CL-01 ampliada con el catálogo de "
     "problemas (§8) y la tipificación de variables (§12). Nueva nota "
     "00_Gestion/Notas_Datos_estructurado.md.",
     "Procesar 2004-2025 (unos 1.080 archivos). Resolver los seis problemas "
     "abiertos del catálogo, en particular P-31 (el total del microdato excede "
     "la cifra oficial) que bloquea cualquier cifra publicable. Redactar el "
     "documento de requerimientos y el contrato de datos."),

    ("2026-08-20", "S-04",
     "Descarga masiva del archivo completo de Aduanas vía API CKAN de "
     "datos.gob.cl (2003-2026, exportaciones e importaciones). Se verificó que "
     "la API solo expone metadatos del catálogo y no los registros de comercio: "
     "los 18 recursos mensuales tienen datastore_active=false, por lo que "
     "consultar los datos por API no es posible y la descarga de archivos es el "
     "único camino. Instalación de descompresores y extracción de los "
     "volúmenes .rar, incluidos los multiparte. Construcción del proceso "
     "automatizado de conversión txt a csv con encabezados estandarizados. "
     "Catálogo de los 262 campos de DUS y DIN clasificados por relevancia.",
     "3,70 GB descargados (1.997 archivos, 0 fallidos). 1.141 .txt extraídos. "
     "Scripts nuevos: descargar_aduanas.py, extraer_comprimidos.py y "
     "Carga_LimpiezaDatos.py reescrito para recorrer todo el árbol. "
     "01_Fuentes/catalogo_campos_DUS_DIN.md y 03_Scripts/README.md con la "
     "documentación técnica del flujo. Layout DIN (178 campos) incorporado a "
     "layout_dus.json.",
     "Corregir la detección de subtipo para los nombres abreviados (Dtran, "
     "EXPO BUL): 244 archivos quedan sin convertir. Resolver el layout de "
     "importaciones 2003-2005. Regenerar dus_chile_brasil_items.csv, truncado "
     "por una interrupción. Definir si se archiva estructurar_dus.py."),

    (FECHA, "S-02",
     "Descarga del registro DUS de exportaciones de Aduanas y verificación de su "
     "estructura. Se detectó que la metadata publicada en el dataset de exportaciones "
     "de datos.gob.cl corresponde al layout de importaciones (DIN): es byte a byte el "
     "mismo archivo, verificado por MD5, y el error se repite en 2024 y 2025. Se obtuvo "
     "el layout correcto del Diccionario de Datos para Datos Abiertos v2.0 y se validó "
     "campo a campo contra los datos. Construcción del pipeline de estructuración.",
     "Ficha de fuente 01_Fuentes/CL-01. Script 03_Scripts/estructurar_dus.py, que lee el "
     "layout del diccionario oficial en vez de codificarlo. Salidas en 02_Datos/interim "
     "y processed/dus_chile_brasil_items.csv. Confirmado: código de Brasil = 220, "
     "Argentina = 224. Enero-febrero 2026: US$ 849 M FOB a Brasil.",
     "Descargar los archivos de bultos y documentos de transporte, que se publican "
     "aparte. Reconciliar el total FOB con la cifra oficial. Obtener las tablas de "
     "códigos del Compendio de Normas."),

    (FECHA, "S-03",
     "Descarga de enero a junio 2026 con los tres archivos mensuales. Conciliación de "
     "bultos y documentos de transporte con el archivo principal por NUMEROIDENT + "
     "FECHAACEPT. Obtención de las tablas oficiales de vía de transporte (Anexo 51-13) "
     "y tipo de carga (Anexo 51-12). Perfil preliminar del flujo hacia Brasil.",
     "305.297 DUS procesados y 17.364 con destino Brasil (US$ 2.686 M FOB, 1,47 M t). "
     "Cobertura del cruce: documento de transporte 99,9 %, bultos 96,0 %. Nuevas salidas "
     "dus_chile_brasil_resumen.csv y 04_Analisis/perfil_preliminar_brasil.md. Hallazgo: "
     "el flete declarado es utilizable y la ruta terrestre cuesta 232 US$/t frente a "
     "21,9 US$/t de la marítima.",
     "Conseguir el Anexo 51-23 (tipo de bulto) para poder medir contenerización. "
     "Confirmar a qué hito del trámite corresponde FECHAACEPT. Reconciliación con la "
     "cifra oficial. Registro DIN de importaciones y fuente BR-01 (Comex Stat)."),
]

DECISIONES = [
    ("D-14", "2026-08-27",
     "Un script de normalización por cada layout, sobre un módulo común "
     "(comun.py) que concentra la mecánica compartida.",
     "Exportación e importación tienen layouts muy distintos; unificarlos "
     "arriesga la consistencia e integridad. El módulo común evita mantener "
     "cinco copias de la misma lógica y hace que una corrección alcance a "
     "todos los tipos.", "Vigente"),
    ("D-15", "2026-08-27",
     "El tipo de layout se determina contando las columnas del archivo, no por "
     "su nombre. El nombre solo se usa para deducir proceso, año y mes.",
     "Aduanas nombra el mismo contenido de cinco formas distintas entre años "
     "(Dtran, doctran, EXPO BUL) y hay al menos un archivo mal etiquetado en "
     "origen: un 'Documentos de Transporte' de 2006 que contiene bultos.",
     "Vigente"),
    ("D-16", "2026-08-27",
     "Se extraen solo los campos relevantes para las preguntas de negocio: 42 "
     "de 84 en exportaciones y 36 de 178 en importaciones. El dato completo "
     "permanece intacto en 02_Datos/raw.",
     "Los campos descartados son mayoritariamente trámite tributario (cuotas de "
     "pago diferido, cuentas de impuestos, RUTs, metadatos de formulario) sin "
     "relación con comercio ni logística.", "Vigente"),
    ("D-17", "2026-08-27",
     "La descripción de la mercancía se consolida en un solo campo, uniendo "
     "NOMBRE con los seis atributos, y se separa el código interno del operador.",
     "Aduanas parte la descripción en siete campos: sin unirlos, 'MALLAS DE "
     "ACERO 2.45X2.40 PARA USO INDUSTRIAL' se guardaba solo como 'MALLAS', "
     "inutilizando el análisis por producto.", "Vigente"),
    ("D-11", "2026-08-20",
     "El microdato se convierte a un CSV por mes, sin concatenar, agrupado en "
     "una carpeta por proceso y año.",
     "Si un mes viene con problemas se regenera y recarga solo ese archivo, sin "
     "afectar al resto de la serie ni obligar a rehacer una tabla completa.",
     "Vigente"),
    ("D-12", "2026-08-20",
     "Toda lectura de los .txt de Aduanas usa sep=';', encoding='latin-1', "
     "header=None, dtype=str y quoting=csv.QUOTE_NONE.",
     "Cada parámetro corrige un defecto verificado del formato. Omitir "
     "QUOTE_NONE costó 1.173 registros fusionados en silencio; omitir dtype=str "
     "borra los ceros a la izquierda de los códigos arancelarios.",
     "Vigente"),
    ("D-13", "2026-08-20",
     "La transformación de los datos (separación cabecera/ítem, cruces, "
     "agregaciones) se hará en SQL dentro de PostgreSQL, no en Python.",
     "Evita mantener dos veces la misma lógica y aprovecha que el volumen "
     "(1.141 archivos) hace inviable el procesamiento en memoria.",
     "Propuesta"),
    ("D-06", FECHA,
     "El layout de los archivos de Aduanas se lee del diccionario oficial en tiempo de "
     "ejecución; no se codifica en el script.",
     "Si Aduanas cambia la estructura, el proceso aborta con un mensaje explícito en vez "
     "de desalinear columnas en silencio.", "Vigente"),
    ("D-07", FECHA,
     "Los registros de Aduanas se procesan como texto plano, nunca a través de Excel.",
     "Pese a la extensión .xls son texto ISO-8859-1 delimitado por punto y coma; el "
     "volumen anual supera el límite de filas de Excel y la conversión corrompe los "
     "códigos con ceros a la izquierda.", "Vigente"),
    ("D-08", FECHA,
     "Las filas malformadas se derivan a cuarentena con su número de línea; nunca se "
     "descartan en silencio.",
     "Son pocas (0,002 % del archivo principal) pero su exclusión debe quedar registrada "
     "y ser auditable.", "Vigente"),
    ("D-09", FECHA,
     "El valor exportado se suma con FOBUS a nivel de ítem; TOTALVALORFOB solo se usa "
     "deduplicado por NUMEROIDENT + FECHAACEPT.",
     "Los campos de cabecera se repiten en cada ítem: sumarlos sobre el archivo plano "
     "infla el total aproximadamente al doble.", "Vigente"),
    ("D-10", FECHA,
     "Las naves solo se analizan sobre operaciones con VIATRANSPORTE = 1 (marítima).",
     "NOMBRENAVE se reutiliza según la vía: en aérea trae la aerolínea o el vuelo y en "
     "terrestre patentes, empresas o fechas.", "Vigente"),
]

RIESGOS = [
    ("R-11",
     "El campo 'cantidad' mezcla variables discretas y continuas según la "
     "unidad de medida declarada: con unidad 6 el 35 % de los valores trae "
     "decimales, con unidad 10 solo el 0,7 %.", "Medio",
     "No tratar la columna de forma uniforme. Segmentar por unidad_medida antes "
     "de calcular cualquier estadístico, y conseguir la tabla de códigos de "
     "unidades para interpretarla (problema P-29 de la ficha CL-01)."),
    ("R-12",
     "El acuerdo comercial no es comparable entre flujos: en exportaciones es "
     "una glosa dentro de las tripletas de observación y en importaciones un "
     "código numérico propio.", "Medio",
     "Construir una tabla de equivalencia antes de responder la pregunta de "
     "negocio sobre el efecto de los acuerdos vigentes (problema P-27)."),
    ("R-09",
     "El layout de importaciones no es estable: entre 2003 y 2005 los archivos "
     "traen entre 155 y 161 columnas, variando incluso dentro del mismo año. El "
     "layout oficial de 178 campos solo aplica desde 2006.", "Medio",
     "Los archivos que no calzan se saltan sin escribir, así que no se corrompen "
     "datos. Para incorporar 2003-2005 hay que conseguir la documentación de "
     "esos formatos antiguos, o bien acotar la ventana de análisis a 2006 en "
     "adelante."),
    ("R-10",
     "Aduanas usa nombres abreviados inconsistentes entre años (Dtran por "
     "documentos de transporte, EXPO BUL por bultos), que la detección "
     "automática de subtipo no reconoce: 244 archivos quedan sin convertir.",
     "Bajo",
     "El script los detecta por descuadre de columnas y los salta con aviso. "
     "Corregir agregando los patrones abreviados a identificar_archivo()."),
    ("R-06",
     "El total FOB del microdato (US$ 13.182 M en enero, todos los destinos) excede el "
     "orden de magnitud de la cifra oficial mensual de exportaciones de Chile.", "Alto",
     "Reconciliar contra Banco Central y Aduanas antes de publicar cualquier cifra; "
     "resolver el tratamiento de los TIPOOPERACION distintos de 200, las parcialidades y "
     "los DUS aceptados frente a los legalizados."),
    ("R-07",
     "No es posible medir contenerización ni TEU: IDENTIFICACIONBULTO es texto libre de "
     "marcas y solo aparecen 6 números de contenedor en 16.842 filas de bulto.", "Medio",
     "Obtener la tabla de tipo de bulto del Anexo 51-23; en su defecto, recurrir a la "
     "estadística portuaria chilena (CL-07) y a ANTAQ (BR-03)."),
    ("R-08",
     "FECHAACEPT no marca el embarque: el documento de transporte la precede en 14 días "
     "de mediana, por lo que fechar el movimiento físico con ella lo desplaza.", "Medio",
     "Usar FECHADOCTRANSP como aproximación al movimiento físico y confirmar con Aduanas "
     "a qué hito del trámite corresponde FECHAACEPT."),
]

VERSIONES = [
    ("v0.5", "2026-08-27",
     "Extracción completa del archivo, rediseño modular de la limpieza con un "
     "script por layout, selección de campos relevantes, catálogo de problemas "
     "de la fuente y clasificación estadística de las variables."),
    ("v0.4", "2026-08-20",
     "Descarga y extracción del archivo completo 2003-2026, proceso "
     "automatizado de conversión a CSV estandarizado, catálogo de campos y "
     "documentación técnica de los scripts."),
    ("v0.2", FECHA,
     "Validación de la fuente CL-01: se descartó la metadata errónea del portal, se "
     "obtuvo y validó el layout oficial del DUS, y se construyó el pipeline de "
     "estructuración con su ficha de fuente."),
    ("v0.3", FECHA,
     "Conciliación de los archivos de bultos y documentos de transporte, incorporación "
     "de las tablas de códigos oficiales y perfil preliminar del flujo Chile-Brasil."),
]

PROXIMOS_PASOS = [
    "Procesar los años 2004-2025 con los cinco scripts de limpieza (unos 1.080 "
    "archivos pendientes).",
    "Reconciliar el total del microdato con la estadística oficial del Banco "
    "Central: es el problema P-31 y bloquea cualquier cifra publicable.",
    "Construir la tabla de equivalencia del acuerdo comercial entre flujos "
    "(P-27) y segmentar 'cantidad' por unidad de medida (P-29).",
    "Redactar el documento de requerimientos y el contrato de datos, tomando "
    "como insumo las secciones 8 y 12 de la ficha CL-01.",
    "Confirmar a qué hito del trámite corresponde FECHAACEPT (P-23) y decidir "
    "si la ventana de análisis se acota a 2006 en adelante (P-20, R-09).",
    "Levantar la fuente BR-01 (Comex Stat) y construir el espejo brasileño "
    "sobre HS6, según la decisión D-03.",
    "Revisar las notas de Notion e incorporar hipótesis y requerimientos al "
    "documento (sección 9).",
    "Confirmar con el cliente el alcance, las preguntas de negocio y la ventana "
    "temporal (decisión D-05).",
]


# --------------------------------------------------------------------------
def ids_existentes(tabla, columna: int) -> set[str]:
    return {f.cells[columna].text.strip() for f in tabla.rows[1:]}


def agregar_filas(tabla, filas, col_id: int, tam=8.5) -> int:
    """Añade filas nuevas al final de la tabla, omitiendo las que ya están."""
    presentes = ids_existentes(tabla, col_id)
    n = 0
    for fila in filas:
        if fila[col_id].strip() in presentes:
            continue
        nueva = tabla.add_row()
        no_partir(nueva)
        for celda, texto in zip(nueva.cells, fila):
            fmt_celda(celda, texto, tam=tam)
        n += 1
    return n


def actualizar_meta(tabla, clave: str, valor: str) -> bool:
    for f in tabla.rows:
        if f.cells[0].text.strip().lower() == clave.lower():
            if f.cells[1].text.strip() == valor:
                return False
            fmt_celda(f.cells[1], valor, tam=10)
            return True
    return False


def actualizar_estado_fuente(tabla, id_fuente: str, estado: str) -> bool:
    for f in tabla.rows[1:]:
        if f.cells[0].text.strip() == id_fuente:
            if f.cells[4].text.strip() == estado:
                return False
            fmt_celda(f.cells[4], estado, tam=8.5)
            return True
    return False


def reemplazar_proximos_pasos(doc, textos) -> int:
    """Sustituye la lista de la sección 12 por la versión vigente."""
    parrafos = doc.paragraphs
    inicio = None
    for i, p in enumerate(parrafos):
        if p.style.name.startswith("Heading") and p.text.strip().startswith("12."):
            inicio = i
            break
    if inicio is None:
        return 0

    vinnetas = []
    for p in parrafos[inicio + 1:]:
        if p.style.name.startswith("Heading"):
            break
        if p.style.name == "List Bullet":
            vinnetas.append(p)
    if not vinnetas:
        return 0

    for p, texto in zip(vinnetas, textos):
        for run in list(p.runs):
            run._r.getparent().remove(run._r)
        p.add_run(texto)

    # sobran viñetas antiguas -> se eliminan
    for p in vinnetas[len(textos):]:
        p._p.getparent().remove(p._p)
    # faltan viñetas -> se insertan después de la última
    if len(textos) > len(vinnetas):
        ancla = vinnetas[-1]
        for texto in textos[len(vinnetas):]:
            nuevo = doc.add_paragraph(texto, style="List Bullet")
            ancla._p.addnext(nuevo._p)
            ancla = nuevo
    return len(textos)


def main():
    if not DOC.exists():
        sys.exit(f"No existe {DOC}")

    doc = Document(DOC)

    n_bit = agregar_filas(doc.tables[T_BITACORA], BITACORA, col_id=1)
    n_dec = agregar_filas(doc.tables[T_DECISIONES], DECISIONES, col_id=0)
    n_rie = agregar_filas(doc.tables[T_RIESGOS], RIESGOS, col_id=0)
    n_ver = agregar_filas(doc.tables[T_VERSIONES], VERSIONES, col_id=0, tam=9)

    meta = doc.tables[T_META]
    actualizar_meta(meta, "Última actualización", FECHA_ACTUALIZACION)
    actualizar_meta(meta, "Versión del documento", VERSION_NUEVA)

    n_fte = actualizar_estado_fuente(
        doc.tables[T_FUENTES], "CL-01",
        "Validada (DUS) — ver ficha 01_Fuentes/CL-01")

    n_pp = reemplazar_proximos_pasos(doc, PROXIMOS_PASOS)

    doc.core_properties.comments = (
        f"Documento vivo. Última actualización {FECHA} ({VERSION_NUEVA}).")
    doc.save(DOC)

    print(f"Memoria actualizada: {DOC.relative_to(RAIZ)}")
    print(f"  bitácora    +{n_bit} sesiones")
    print(f"  decisiones  +{n_dec}")
    print(f"  riesgos     +{n_rie}")
    print(f"  versiones   +{n_ver}  (documento en {VERSION_NUEVA})")
    print(f"  fuente CL-01 actualizada: {'sí' if n_fte else 'sin cambios'}")
    print(f"  próximos pasos: {n_pp} viñetas")


if __name__ == "__main__":
    main()
