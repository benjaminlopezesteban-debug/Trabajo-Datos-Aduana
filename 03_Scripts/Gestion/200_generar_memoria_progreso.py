#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Genera la Memoria de Progreso (.docx) del proyecto de consultoría
"Logística y Comercio Chile - Brasil".

Uso:
    python3 03_Scripts/Gestion/200_generar_memoria_progreso.py

OJO: este script REGENERA el documento desde cero. Una vez que el documento
esté en uso (o editado a mano en Word), las actualizaciones incrementales
--nuevas filas en la bitácora, fuentes validadas, decisiones-- se hacen
sobre el .docx existente, no volviendo a correr este generador.
"""

from datetime import date
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

# --------------------------------------------------------------------------
# Parámetros
# --------------------------------------------------------------------------
RAIZ = Path(__file__).resolve().parents[2]
SALIDA = RAIZ / "00_Gestion" / "Memoria_Progreso_Chile-Brasil.docx"

HOY = date.today().isoformat()
VERSION = "v0.1"

AZUL = RGBColor(0x1F, 0x38, 0x64)       # títulos
AZUL_HEX = "1F3864"                     # relleno cabecera de tabla
AZUL_CLARO_HEX = "D9E2F3"               # relleno subcabecera
GRIS_HEX = "F2F2F2"

FUENTE = "Calibri"


# --------------------------------------------------------------------------
# Utilidades de formato
# --------------------------------------------------------------------------
def sombrear(celda, hex_color):
    tc_pr = celda._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    tc_pr.append(shd)


def _dxa(cm):
    return str(int(round(cm * 567)))  # 1 cm = 567 twips


def anchos(tabla, cms):
    """Fija el ancho de columnas de forma que Word y LibreOffice lo respeten:
    layout fijo + tblGrid explícito + ancho de tabla + ancho de cada celda."""
    tabla.autofit = False
    tbl = tabla._tbl
    tbl_pr = tbl.tblPr
    tbl_pr.get_or_add_tblLayout().type = "fixed"

    # Ancho total de la tabla (w:tblW debe ir tras w:tblStyle)
    for previo in tbl_pr.findall(qn("w:tblW")):
        tbl_pr.remove(previo)
    tbl_w = OxmlElement("w:tblW")
    tbl_w.set(qn("w:w"), _dxa(sum(cms)))
    tbl_w.set(qn("w:type"), "dxa")
    estilo = tbl_pr.find(qn("w:tblStyle"))
    tbl_pr.insert(list(tbl_pr).index(estilo) + 1 if estilo is not None else 0, tbl_w)

    # Rejilla de columnas: es lo que realmente usa el motor de maquetación
    rejilla_previa = tbl.find(qn("w:tblGrid"))
    if rejilla_previa is not None:
        tbl.remove(rejilla_previa)
    rejilla = OxmlElement("w:tblGrid")
    for cm in cms:
        col = OxmlElement("w:gridCol")
        col.set(qn("w:w"), _dxa(cm))
        rejilla.append(col)
    tbl.insert(list(tbl).index(tbl_pr) + 1, rejilla)

    for fila in tabla.rows:
        celdas = fila.cells
        if len(celdas) == 1 and len(cms) > 1:      # fila con celdas fusionadas
            celdas[0].width = Cm(sum(cms))
            continue
        for celda, ancho in zip(celdas, cms):
            celda.width = Cm(ancho)


def no_partir(fila):
    """Evita que una fila se corte entre dos páginas."""
    tr_pr = fila._tr.get_or_add_trPr()
    tr_pr.append(OxmlElement("w:cantSplit"))


def fmt_celda(celda, texto, *, negrita=False, blanco=False, tam=9, alineacion=None):
    celda.text = ""
    p = celda.paragraphs[0]
    p.paragraph_format.space_before = Pt(1)
    p.paragraph_format.space_after = Pt(1)
    if alineacion is not None:
        p.alignment = alineacion
    run = p.add_run(str(texto))
    run.bold = negrita
    run.font.size = Pt(tam)
    run.font.name = FUENTE
    if blanco:
        run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)


def tabla_datos(doc, cabeceras, filas, cms, tam=9):
    """Tabla con cabecera azul; una fila cuyo primer elemento sea None se
    trata como subcabecera de sección (texto en el 2º elemento)."""
    t = doc.add_table(rows=1, cols=len(cabeceras))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for celda, texto in zip(t.rows[0].cells, cabeceras):
        sombrear(celda, AZUL_HEX)
        fmt_celda(celda, texto, negrita=True, blanco=True, tam=tam)

    for fila in filas:
        nueva = t.add_row()
        no_partir(nueva)
        celdas = nueva.cells
        if fila[0] is None:                       # subcabecera de sección
            fusion = celdas[0].merge(celdas[-1])
            sombrear(fusion, AZUL_CLARO_HEX)
            fmt_celda(fusion, fila[1], negrita=True, tam=tam)
            continue
        for celda, texto in zip(celdas, fila):
            fmt_celda(celda, texto, tam=tam)

    anchos(t, cms)
    t.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))  # repetir cabecera
    return t


def h(doc, texto, nivel=1):
    p = doc.add_heading(texto, level=nivel)
    for run in p.runs:
        run.font.color.rgb = AZUL
        run.font.name = FUENTE
    return p


def parrafo(doc, texto, *, cursiva=False, tam=11, espacio_post=6):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(espacio_post)
    run = p.add_run(texto)
    run.italic = cursiva
    run.font.size = Pt(tam)
    return p


def vinneta(doc, texto, nivel=0):
    p = doc.add_paragraph(texto, style="List Bullet")
    p.paragraph_format.space_after = Pt(2)
    if nivel:
        p.paragraph_format.left_indent = Cm(1.2 + 0.6 * nivel)
    return p


def campo(parrafo_, instruccion):
    """Inserta un campo de Word (p. ej. PAGE) en un párrafo."""
    run = parrafo_.add_run()
    ini = OxmlElement("w:fldChar"); ini.set(qn("w:fldCharType"), "begin")
    ins = OxmlElement("w:instrText"); ins.set(qn("xml:space"), "preserve")
    ins.text = instruccion
    fin = OxmlElement("w:fldChar"); fin.set(qn("w:fldCharType"), "end")
    run._r.append(ini); run._r.append(ins); run._r.append(fin)


# --------------------------------------------------------------------------
# Contenido
# --------------------------------------------------------------------------
FASES = [
    ("F1", "Identificación de datos e información",
     "Mapear, evaluar y priorizar fuentes de datos y documentación sobre comercio "
     "bilateral y logística Chile-Brasil. Producto: inventario de fuentes validado "
     "y muestras descargadas.", "En curso", HOY),
    ("F2", "Ingeniería de datos",
     "Ingesta, limpieza, homologación de nomenclaturas (SACH/NCM/HS), "
     "modelo de datos común, control de calidad y capa reproducible de "
     "transformación. Producto: datasets consolidados y documentados.", "Pendiente", "-"),
    ("F3", "Capa de análisis",
     "Análisis descriptivo y diagnóstico del flujo comercial y logístico, "
     "indicadores, visualizaciones y hallazgos. Producto: informe y tablero "
     "para el cliente.", "Pendiente", "-"),
]

PREGUNTAS = [
    "¿Cuál es la magnitud, composición y evolución del comercio bilateral Chile-Brasil "
    "(valor, volumen, productos, direccionalidad)?",
    "¿Por qué modos y rutas se mueve efectivamente esa carga (marítimo directo, "
    "transbordo, terrestre vía Argentina, aéreo) y en qué proporción?",
    "¿Cuáles son los tiempos, costos y puntos de fricción de cada ruta "
    "(pasos fronterizos, puertos, despacho aduanero)?",
    "¿Qué efecto tienen los acuerdos vigentes (ACE N°35 Chile-Mercosur y el acuerdo "
    "bilateral Chile-Brasil) sobre aranceles y facilitación comercial?",
    "¿Qué rol real y proyectado juega el Corredor Bioceánico de Capricornio frente "
    "a la ruta marítima y al Paso Los Libertadores?",
    "¿Qué sectores o productos concentran el mayor potencial o el mayor cuello de botella logístico?",
    "¿Cómo se comparan Chile y Brasil en desempeño logístico y qué implica para el flujo bilateral?",
    "¿Qué estacionalidad y qué shocks (cierres de paso, congestión portuaria, tipo de cambio) "
    "explican la variabilidad observada?",
]

FUENTES_COLS = ["ID", "Fuente / Organismo", "Ámbito", "Contenido relevante", "Estado"]

FUENTES = [
    (None, "A. Chile"),
    ("CL-01", "Servicio Nacional de Aduanas de Chile (aduana.cl)", "Chile",
     "Registros de importación (DIN) y exportación (DUS) a nivel de operación: "
     "glosa, código SACH/HS8, país de origen y destino, vía de transporte, puerto, "
     "valor FOB/CIF, peso, flete y seguro.", "Por validar"),
    ("CL-02", "Banco Central de Chile - Base de Datos Estadísticos (si3.bcentral.cl)", "Chile",
     "Balanza comercial, series de exportaciones e importaciones por país y categoría, "
     "tipo de cambio, cuentas externas.", "Por validar"),
    ("CL-03", "SUBREI - Subsecretaría de Relaciones Económicas Internacionales", "Chile",
     "Textos y cobertura de acuerdos comerciales con Brasil y Mercosur; informes de "
     "comercio bilateral; utilización de preferencias.", "Por validar"),
    ("CL-04", "ProChile", "Chile",
     "Estudios de mercado sobre Brasil, fichas sectoriales, oportunidades exportadoras, "
     "barreras detectadas.", "Por validar"),
    ("CL-05", "INE - Estadísticas de Transporte y Comunicaciones", "Chile",
     "Transporte de carga por modo, parque de vehículos de carga, indicadores mensuales "
     "de actividad del transporte.", "Por validar"),
    ("CL-06", "Ministerio de Transportes y Telecomunicaciones (MTT)", "Chile",
     "Política y planes logísticos, corredores, infraestructura, estudios de demanda.", "Por validar"),
    ("CL-07", "Sistema portuario: empresas portuarias estatales, DIRECTEMAR, CAMPORT", "Chile",
     "Transferencia de carga por puerto y terminal, TEU, recaladas, tiempos de estadía "
     "(Valparaíso, San Antonio, Iquique, Antofagasta, Coronel).", "Por validar"),
    ("CL-08", "datos.gob.cl (portal de datos abiertos)", "Chile",
     "Datasets abiertos de comercio exterior, transporte, aduanas y pasos fronterizos.", "Por validar"),
    ("CL-09", "Unidad de Pasos Fronterizos (Min. del Interior) / Aduanas", "Chile",
     "Flujo de vehículos de carga y personas por paso fronterizo, cierres y "
     "estacionalidad (Los Libertadores, Jama, Cardenal Samoré, Sico).", "Por validar"),

    (None, "B. Brasil"),
    ("BR-01", "Comex Stat - MDIC/SECEX (comexstat.mdic.gov.br)", "Brasil",
     "Exportaciones e importaciones mensuales por NCM, país, UF, municipio, vía de "
     "transporte y URF de despacho. Consulta web y descarga masiva.", "Por validar"),
    ("BR-02", "Portal de Dados Abertos do Comércio Exterior (MDIC)", "Brasil",
     "Archivos completos NCM/MUN, tablas auxiliares de nomenclatura y series históricas "
     "descargables en CSV.", "Por validar"),
    ("BR-03", "ANTAQ - Estatístico Aquaviário", "Brasil",
     "Microdatos de movimiento de carga por puerto y terminal, cabotaje y larga distancia, "
     "origen/destino, tipo de carga.", "Por validar"),
    ("BR-04", "ANTT - Agência Nacional de Transportes Terrestres", "Brasil",
     "Transporte terrestre de cargas, RNTRC, transporte internacional por carretera, "
     "pisos mínimos de flete.", "Por validar"),
    ("BR-05", "IBGE", "Brasil",
     "PIB por UF, producción industrial y agropecuaria, base de demanda y origen "
     "productivo de la carga.", "Por validar"),
    ("BR-06", "Banco Central do Brasil", "Brasil",
     "Balanza de pagos, tipo de cambio, series económicas para deflactar y contextualizar.", "Por validar"),
    ("BR-07", "Receita Federal / Portal Único Siscomex", "Brasil",
     "Procedimientos aduaneros, canales de despacho, tiempos de liberación de carga.", "Por validar"),
    ("BR-08", "Ministério dos Transportes / Infra S.A. - Plano Nacional de Logística", "Brasil",
     "Corredores logísticos, proyecciones de demanda, cartera de infraestructura.", "Por validar"),

    (None, "C. Fuentes multilaterales y de contraste"),
    ("ML-01", "UN Comtrade", "Global",
     "Comercio bilateral espejo Chile-Brasil por HS; validación cruzada de cifras "
     "nacionales.", "Por validar"),
    ("ML-02", "ALADI", "Regional",
     "ACE N°35 Chile-Mercosur, estadísticas de comercio intrarregional, nomenclatura "
     "NALADISA, régimen de origen.", "Por validar"),
    ("ML-03", "CEPAL - CEPALSTAT y Boletín FAL", "Regional",
     "Series de comercio, transporte e infraestructura de América Latina; análisis "
     "de facilitación y logística.", "Por validar"),
    ("ML-04", "BID / INTAL - INTrade", "Regional",
     "Integración regional, costos de transporte, corredores bioceánicos.", "Por validar"),
    ("ML-05", "Banco Mundial - Logistics Performance Index (LPI)", "Global",
     "Desempeño logístico comparado de Chile y Brasil por dimensión.", "Por validar"),
    ("ML-06", "OMC - WTO Stats / Trade Profiles", "Global",
     "Aranceles aplicados y consolidados, perfiles comerciales.", "Por validar"),
    ("ML-07", "OCDE - Trade Facilitation Indicators / TiVA", "Global",
     "Indicadores de facilitación comercial y encadenamientos productivos.", "Por validar"),
    ("ML-08", "COSIPLAN / IIRSA - cartera de proyectos", "Regional",
     "Proyectos de infraestructura de integración, incluidos ejes que conectan "
     "Brasil con puertos del Pacífico.", "Por validar"),

    (None, "D. Logística operativa, rutas y fletes"),
    ("LG-01", "UNCTAD - Liner Shipping Connectivity Index y Review of Maritime Transport", "Global",
     "Conectividad marítima de Chile y Brasil, tendencias de transporte marítimo.", "Por validar"),
    ("LG-02", "Índices de flete marítimo (Freightos FBX, Drewry WCI)", "Global",
     "Tarifas referenciales por ruta; cobertura limitada para el par Chile-Brasil, "
     "sirve como proxy de ciclo.", "Por validar"),
    ("LG-03", "Datos AIS / tráfico marítimo (MarineTraffic u equivalente)", "Global",
     "Recaladas, rotaciones de servicio, tiempos de tránsito reales entre costa este "
     "y costa oeste de Sudamérica.", "Por validar (licencia)"),
    ("LG-04", "Navieras y operadores logísticos (itinerarios públicos)", "Privado",
     "Servicios que conectan puertos brasileños con puertos chilenos, frecuencia, "
     "transbordos, tiempo de tránsito puerta a puerta.", "Por validar"),
    ("LG-05", "Corredor Bioceánico de Capricornio (actas del comité, gobiernos regionales)", "Bilateral+",
     "Avance de obras, tiempos proyectados, volúmenes esperados, acuerdos "
     "Brasil-Paraguay-Argentina-Chile.", "Por validar"),
    ("LG-06", "Paso Los Libertadores y pasos alternativos", "Bilateral",
     "Congestión, cierres por clima, estacionalidad del transporte terrestre "
     "Chile-Brasil vía Argentina.", "Por validar"),
]

BITACORA_COLS = ["Fecha", "Sesión", "Actividades", "Resultados / artefactos", "Pendientes"]

BITACORA = [
    (HOY, "S-01",
     "Apertura del proyecto. Definición del directorio de trabajo y de la estructura "
     "de carpetas. Delimitación de las tres fases. Levantamiento inicial de fuentes "
     "candidatas para Chile, Brasil, organismos multilaterales y logística operativa.",
     "Estructura de carpetas creada; Memoria de Progreso "
     f"({VERSION}); inventario preliminar de 31 fuentes candidatas.",
     "Validar URLs, cobertura temporal, granularidad y condiciones de uso de cada "
     "fuente. Revisar notas de Notion. Confirmar alcance y preguntas de negocio "
     "con el cliente."),
]

DECISIONES_COLS = ["ID", "Fecha", "Decisión / supuesto", "Justificación", "Estado"]

DECISIONES = [
    ("D-01", HOY,
     "El trabajo se organiza en tres fases secuenciales pero con solapamiento: "
     "identificación, ingeniería de datos y análisis.",
     "Permite empezar a modelar con las fuentes ya validadas sin esperar al cierre "
     "del catastro completo.", "Vigente"),
    ("D-02", HOY,
     "Todo dato crudo se conserva sin modificar en 02_Datos/raw; las transformaciones "
     "generan salidas nuevas en interim/processed.",
     "Trazabilidad y reproducibilidad: cualquier cifra del informe final debe poder "
     "reconstruirse desde el archivo original.", "Vigente"),
    ("D-03", HOY,
     "La nomenclatura pivote para cruzar comercio chileno y brasileño será el "
     "Sistema Armonizado a 6 dígitos (HS6).",
     "SACH (Chile) y NCM (Brasil) comparten los 6 primeros dígitos del HS; más allá "
     "de ese nivel las aperturas nacionales no son comparables.", "Propuesta"),
    ("D-04", HOY,
     "Se privilegian fuentes oficiales y abiertas; las fuentes privadas o con licencia "
     "se usan solo como contraste y se documentan aparte.",
     "Sostenibilidad del entregable y ausencia de restricciones de redistribución "
     "para el cliente.", "Propuesta"),
    ("D-05", "(pendiente)",
     "Ventana temporal de análisis (propuesta: 2015-2025, mensual).",
     "Cubre el ciclo pre y post pandemia y la entrada en vigor del acuerdo bilateral.",
     "Por confirmar con el cliente"),
]

RIESGOS_COLS = ["ID", "Riesgo / brecha", "Impacto", "Mitigación"]

RIESGOS = [
    ("R-01", "Discrepancia entre las cifras espejo de Chile y Brasil (valoración FOB/CIF, "
     "país de origen vs. procedencia, transbordos).", "Alto",
     "Reconciliación explícita con UN Comtrade y documentación de la brecha como "
     "hallazgo, no como error a ocultar."),
    ("R-02", "La carga que viaja por tierra entre Chile y Brasil cruza Argentina; el país "
     "de tránsito puede distorsionar la atribución modal.", "Alto",
     "Cruzar declaraciones aduaneras (vía de transporte) con datos de pasos fronterizos "
     "y con estadística portuaria."),
    ("R-03", "Acceso restringido, cambio de portal o límites de descarga en fuentes oficiales.", "Medio",
     "Descargar y versionar copias locales en 02_Datos/raw con fecha de extracción."),
    ("R-04", "Falta de datos públicos de costo y tiempo puerta a puerta.", "Medio",
     "Complementar con itinerarios publicados, literatura y, si el encargo lo permite, "
     "entrevistas a operadores."),
    ("R-05", "Cambios normativos o arancelarios durante el período de análisis no reflejados "
     "en las series.", "Medio",
     "Construir una línea de tiempo normativa (acuerdos, cronogramas de desgravación, "
     "medidas no arancelarias) como capa de contexto."),
]

NOTION_COLS = ["Página / base Notion", "Enlace o ID", "Contenido", "Última consulta"]

NOTION = [
    ("(por registrar)", "-", "Notas de ideas y contenidos del proyecto", "-"),
]

GLOSARIO_COLS = ["Término", "Significado"]

GLOSARIO = [
    ("ACE N°35", "Acuerdo de Complementación Económica Chile-Mercosur, marco histórico "
     "de la relación comercial con Brasil."),
    ("ALADI", "Asociación Latinoamericana de Integración; administra los acuerdos "
     "de complementación económica y la nomenclatura NALADISA."),
    ("ANTAQ", "Agência Nacional de Transportes Aquaviários (Brasil)."),
    ("ANTT", "Agência Nacional de Transportes Terrestres (Brasil)."),
    ("Cabotaje", "Transporte marítimo de carga entre puertos de un mismo país."),
    ("CIF / FOB", "Bases de valoración: CIF incluye costo, seguro y flete hasta destino; "
     "FOB es el valor en el puerto de embarque."),
    ("DIN / DUS", "Declaración de Ingreso y Documento Único de Salida: formularios "
     "aduaneros chilenos de importación y exportación."),
    ("DU-E", "Declaração Única de Exportação, documento aduanero brasileño de exportación."),
    ("HS / SA", "Sistema Armonizado de designación y codificación de mercancías (OMA); "
     "los 6 primeros dígitos son comunes entre países."),
    ("MDIC / SECEX", "Ministério do Desenvolvimento, Indústria, Comércio e Serviços y su "
     "Secretaria de Comércio Exterior; responsables de Comex Stat."),
    ("NCM", "Nomenclatura Común del Mercosur, de 8 dígitos, basada en el HS."),
    ("SACH", "Sistema Armonizado de Chile, apertura nacional del HS usada por Aduanas."),
    ("SUBREI", "Subsecretaría de Relaciones Económicas Internacionales (Chile)."),
    ("TEU", "Twenty-foot Equivalent Unit; unidad de medida de contenedores."),
    ("Transbordo", "Traslado de carga de una nave a otra en un puerto intermedio "
     "durante un mismo trayecto."),
    ("UF", "Unidade Federativa: estado brasileño; unidad territorial de la estadística "
     "de comercio de Brasil."),
]

ESTRUCTURA_COLS = ["Carpeta", "Contenido"]

ESTRUCTURA = [
    ("00_Gestion/", "Memoria de progreso, propuesta, actas y documentos de gestión del encargo."),
    ("01_Fuentes/", "Documentación de las fuentes: fichas, manuales, diccionarios de datos, "
     "exportaciones de notas de Notion."),
    ("02_Datos/raw/", "Datos crudos tal como se descargaron, sin modificar. Nunca se editan."),
    ("02_Datos/interim/", "Salidas intermedias del proceso de limpieza y homologación."),
    ("02_Datos/processed/", "Datasets finales, documentados y listos para análisis."),
    ("02_Datos/external/", "Datos de terceros o de referencia (tablas de nomenclatura, "
     "deflactores, geografías)."),
    ("03_Scripts/", "Código de ingesta, transformación y control de calidad."),
    ("04_Analisis/", "Notebooks, análisis exploratorio, figuras y resultados."),
    ("05_Entregables/", "Informes, presentaciones y tableros para el cliente."),
]

PROXIMOS = [
    "Validar una a una las fuentes del inventario: URL vigente, cobertura temporal, "
    "granularidad, formato, licencia y método de descarga.",
    "Descargar muestras representativas a 02_Datos/raw y levantar una ficha por fuente "
    "en 01_Fuentes/.",
    "Revisar las notas de Notion e incorporar ideas, hipótesis y requerimientos al "
    "documento (sección 9).",
    "Confirmar con el cliente el alcance, las preguntas de negocio y la ventana temporal "
    "(decisión D-05).",
    "Definir el modelo de datos objetivo y la estrategia de homologación SACH-NCM-HS6 "
    "antes de iniciar la Fase 2.",
]


# --------------------------------------------------------------------------
# Construcción del documento
# --------------------------------------------------------------------------
def construir():
    doc = Document()

    # Estilo base
    normal = doc.styles["Normal"]
    normal.font.name = FUENTE
    normal.font.size = Pt(11)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), FUENTE)
    lang = OxmlElement("w:lang")
    lang.set(qn("w:val"), "es-CL")
    normal.element.rPr.append(lang)

    sec = doc.sections[0]
    sec.top_margin = Cm(2.2)
    sec.bottom_margin = Cm(2.2)
    sec.left_margin = Cm(2.2)
    sec.right_margin = Cm(2.2)

    # Pie de página
    pie = sec.footer.paragraphs[0]
    pie.text = "Memoria de Progreso | Chile-Brasil: Logística y Comercio\t\tPág. "
    campo(pie, "PAGE")
    for run in pie.runs:
        run.font.size = Pt(8)
        run.font.color.rgb = RGBColor(0x60, 0x60, 0x60)

    # ---------------- Portada ligera ----------------
    titulo = doc.add_paragraph()
    titulo.alignment = WD_ALIGN_PARAGRAPH.LEFT
    r = titulo.add_run("Memoria de Progreso")
    r.bold = True
    r.font.size = Pt(26)
    r.font.color.rgb = AZUL
    r.font.name = FUENTE

    sub = doc.add_paragraph()
    r = sub.add_run("Consultoría | Logística y comercio entre Chile y Brasil")
    r.font.size = Pt(13)
    r.font.color.rgb = RGBColor(0x40, 0x40, 0x40)
    sub.paragraph_format.space_after = Pt(14)

    meta = [
        ("Proyecto", "Chile-Brasil: Logística y Comercio"),
        ("Naturaleza", "Servicio de consultoría (no es un proyecto personal)"),
        ("Cliente", "(por definir)"),
        ("Responsable", "Benjamín López Esteban"),
        ("Directorio de trabajo", "03_Proyectos/Actividades_Proyectos/Chile-Brasil_LogisticaYComercio"),
        ("Fecha de apertura", HOY),
        ("Última actualización", HOY),
        ("Versión del documento", VERSION),
        ("Fase actual", "F1 - Identificación de datos e información"),
    ]
    t = doc.add_table(rows=0, cols=2)
    t.style = "Table Grid"
    for k, v in meta:
        celdas = t.add_row().cells
        sombrear(celdas[0], GRIS_HEX)
        fmt_celda(celdas[0], k, negrita=True, tam=10)
        fmt_celda(celdas[1], v, tam=10)
    anchos(t, [4.6, 12.0])
    doc.add_paragraph()

    # ---------------- 1. Propósito ----------------
    h(doc, "1. Propósito de este documento", 1)
    parrafo(doc,
            "Este documento es la memoria viva del encargo: registra qué se hizo, con qué datos, "
            "bajo qué supuestos y con qué resultado. Se actualiza al cierre de cada sesión de "
            "trabajo y cumple tres funciones: dar continuidad entre sesiones, dejar trazabilidad "
            "de las decisiones metodológicas y servir de insumo directo para el informe final "
            "al cliente.")
    parrafo(doc,
            "Secciones que se actualizan con mayor frecuencia: el inventario de fuentes (5), "
            "la bitácora de sesiones (6) y el registro de decisiones y supuestos (7).",
            cursiva=True, tam=10)

    # ---------------- 2. Contexto y objetivo ----------------
    h(doc, "2. Contexto y objetivo del encargo", 1)
    parrafo(doc,
            "El encargo consiste en construir una base empírica sólida sobre el comercio y la "
            "logística entre Chile y Brasil, y sobre ella producir un análisis que permita al "
            "cliente tomar decisiones informadas. El trabajo abarca desde la identificación y "
            "captura de las fuentes de datos hasta la entrega de una capa analítica.")
    parrafo(doc,
            "La relación Chile-Brasil tiene una particularidad que condiciona todo el análisis: "
            "no comparten frontera. El intercambio se resuelve por vía marítima --con un trayecto "
            "que bordea el continente-- o por vía terrestre atravesando Argentina, con el Paso Los "
            "Libertadores como principal cuello de botella y el Corredor Bioceánico de Capricornio "
            "como alternativa en desarrollo. Cualquier lectura de los datos comerciales que ignore "
            "esta geometría logística será incompleta.")
    parrafo(doc,
            "Nota: el alcance detallado, el cliente y los plazos aún deben formalizarse; los "
            "supuestos provisorios están registrados en la sección 7.",
            cursiva=True, tam=10)

    # ---------------- 3. Alcance y fases ----------------
    h(doc, "3. Alcance y fases", 1)
    tabla_datos(doc,
                ["Fase", "Nombre", "Descripción y producto esperado", "Estado", "Inicio"],
                FASES, [1.3, 3.6, 8.0, 2.0, 2.0])
    doc.add_paragraph()

    # ---------------- 4. Preguntas de negocio ----------------
    h(doc, "4. Preguntas de negocio a responder (borrador)", 1)
    parrafo(doc,
            "Estas preguntas ordenan la búsqueda de datos: una fuente entra al inventario en la "
            "medida en que ayuda a responder alguna de ellas. Requieren validación con el cliente.")
    for q in PREGUNTAS:
        vinneta(doc, q)
    doc.add_paragraph()

    # ---------------- 5. Inventario de fuentes ----------------
    h(doc, "5. Inventario de fuentes de datos", 1)
    parrafo(doc,
            "Catastro preliminar de fuentes candidatas levantado en la sesión de apertura. "
            "El estado \"Por validar\" significa que la fuente es conocida y pertinente, pero "
            "todavía no se ha verificado su URL vigente, cobertura temporal, granularidad, "
            "formato de descarga ni condiciones de uso. Esa verificación es la tarea central "
            "de la Fase 1 y el estado de cada fila debe migrar a \"Validada\", \"Descartada\" "
            "o \"Acceso restringido\".")
    tabla_datos(doc, FUENTES_COLS, FUENTES, [1.5, 4.5, 1.8, 7.0, 2.1], tam=8.5)
    doc.add_paragraph()

    # ---------------- 6. Bitácora ----------------
    h(doc, "6. Bitácora de sesiones", 1)
    tabla_datos(doc, BITACORA_COLS, BITACORA, [1.9, 1.3, 5.0, 4.6, 4.1], tam=8.5)
    doc.add_paragraph()

    # ---------------- 7. Decisiones y supuestos ----------------
    h(doc, "7. Decisiones y supuestos metodológicos", 1)
    tabla_datos(doc, DECISIONES_COLS, DECISIONES, [1.2, 2.0, 5.4, 5.4, 2.9], tam=8.5)
    doc.add_paragraph()

    # ---------------- 8. Riesgos ----------------
    h(doc, "8. Riesgos y brechas de información", 1)
    tabla_datos(doc, RIESGOS_COLS, RIESGOS, [1.2, 6.4, 1.7, 7.6], tam=8.5)
    doc.add_paragraph()

    # ---------------- 9. Notion ----------------
    h(doc, "9. Notas e ideas en Notion", 1)
    parrafo(doc,
            "Registro de las páginas de Notion consultadas, con la fecha de consulta y una "
            "síntesis de lo aportado. Sirve para no volver a leer lo mismo y para dejar "
            "constancia de dónde nació cada idea.")
    tabla_datos(doc, NOTION_COLS, NOTION, [4.5, 3.5, 6.9, 2.0], tam=9)
    doc.add_paragraph()

    # ---------------- 10. Glosario ----------------
    h(doc, "10. Glosario y nomenclaturas", 1)
    tabla_datos(doc, GLOSARIO_COLS, GLOSARIO, [3.6, 13.3], tam=9)
    doc.add_paragraph()

    # ---------------- 11. Organización del directorio ----------------
    h(doc, "11. Organización del directorio de trabajo", 1)
    tabla_datos(doc, ESTRUCTURA_COLS, ESTRUCTURA, [4.2, 12.7], tam=9)
    doc.add_paragraph()

    # ---------------- 12. Próximos pasos ----------------
    h(doc, "12. Próximos pasos", 1)
    for p in PROXIMOS:
        vinneta(doc, p)
    doc.add_paragraph()

    # ---------------- 13. Control de versiones ----------------
    h(doc, "13. Control de versiones del documento", 1)
    tabla_datos(doc,
                ["Versión", "Fecha", "Cambios"],
                [(VERSION, HOY, "Creación del documento: estructura, fases, preguntas de negocio, "
                  "inventario preliminar de fuentes, decisiones iniciales y riesgos.")],
                [2.2, 2.6, 12.1], tam=9)

    # Propiedades del archivo
    props = doc.core_properties
    props.title = "Memoria de Progreso - Chile-Brasil: Logística y Comercio"
    props.subject = "Consultoría en comercio y logística bilateral Chile-Brasil"
    props.author = "Benjamín López Esteban"
    props.category = "Consultoría"
    props.comments = "Documento vivo. Se actualiza al cierre de cada sesión de trabajo."

    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    doc.save(SALIDA)
    print(f"Documento generado: {SALIDA}")


if __name__ == "__main__":
    construir()
