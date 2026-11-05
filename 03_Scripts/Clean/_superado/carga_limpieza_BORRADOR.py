#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
===============================================================================
BORRADOR - Base de conocimiento de comercio exterior Chile / Aduanas
===============================================================================

QUÉ HACE
    Toma los .txt crudos del Servicio Nacional de Aduanas, extrae únicamente
    los campos necesarios para responder las preguntas de negocio del proyecto,
    los normaliza a un modelo común y los deja en CSV listos para cargar a
    PostgreSQL.

QUÉ PARTE DEL PROCESO CUBRE
    descarga -> extracción -> [ESTE SCRIPT: selección + limpieza] -> carga SQL

    Los pasos previos son descargar_aduanas.py y extraer_comprimidos.py.
    El paso posterior (carga) se hace con \\copy desde psql.

POR QUÉ SE DESCARTAN CAMPOS
    Los archivos traen entre 6 y 178 columnas. La mayoría son trámite
    tributario (cuotas de pago diferido, cuentas de impuestos, RUTs, metadatos
    de formulario) sin relación con comercio ni logística. Conservarlos
    multiplicaría el volumen sin aportar a ninguna pregunta del estudio.
    El dato completo permanece intacto en 02_Datos/raw: aquí no se pierde
    nada, solo se decide qué entra a la capa analítica.

DISEÑO CLAVE: EL CONTEO DE COLUMNAS MANDA SOBRE EL NOMBRE DEL ARCHIVO
    Aduanas nombra los archivos de forma inconsistente entre años
    ("Documentos de Transporte", "Dtran", "doctran", "EXPO BUL") y hay al
    menos un archivo mal etiquetado en origen: un "Documentos de Transporte"
    de 2006 que en realidad contiene bultos. Por eso el layout se determina
    contando las columnas de la primera línea, y el nombre solo se usa para
    deducir proceso, año y mes.

MANEJO DE VERSIONES DE ESTRUCTURA
    Exportaciones es estable 2003-2026 (84 / 6 / 7 columnas).
    Importaciones no: 2003-2005 traen entre 155 y 161 columnas y solo desde
    2006 se estabiliza en 178. Se verificó que los archivos antiguos son un
    PREFIJO del layout moderno (las posiciones coinciden campo a campo), así
    que se procesan igual: los campos que caen más allá del ancho real del
    archivo quedan nulos y se registra el ancho detectado en la columna
    'layout_columnas' para que sea auditable en SQL.

ESCALABILIDAD
    Pensado para ejecución mensual. Es idempotente: salta lo ya convertido,
    de modo que al llegar un mes nuevo solo procesa ese. La escritura es
    atómica (archivo .parcial que se renombra al terminar), así una
    interrupción nunca deja un CSV truncado que la corrida siguiente daría
    por bueno.

USO
    python3 03_Scripts/carga_limpieza_BORRADOR.py
    python3 03_Scripts/carga_limpieza_BORRADOR.py --anio 2026
    python3 03_Scripts/carga_limpieza_BORRADOR.py --rehacer
===============================================================================
"""

from __future__ import annotations

import argparse
import csv
import os
import re
import sys
from pathlib import Path

import pandas as pd

# =============================================================================
# CONFIGURACIÓN
# =============================================================================

RAIZ = Path(__file__).resolve().parents[1]
ORIGEN = RAIZ / "02_Datos" / "raw" / "SerNacAduanas"
DESTINO = RAIZ / "02_Datos" / "interim" / "base_conocimiento"
REGISTRO = DESTINO / "_registro_proceso.csv"

# Parámetros de lectura. Cada uno corrige un defecto verificado del formato
# de Aduanas; ver decisión D-12 de la memoria del proyecto.
LECTURA = dict(
    sep=";",                    # el delimitador real es punto y coma
    encoding="latin-1",         # los archivos vienen en ISO-8859-1
    header=None,                # no traen fila de encabezado
    dtype=str,                  # preserva ceros a la izquierda de los códigos
    quoting=csv.QUOTE_NONE,     # las glosas traen comillas sueltas que fusionan filas
    on_bad_lines="warn",
)

MESES = {
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6,
    "julio": 7, "agosto": 8, "septiembre": 9, "setiembre": 9, "octubre": 10,
    "noviembre": 11, "diciembre": 12,
}
MESES_ABREV = {
    "ene": 1, "feb": 2, "mar": 3, "abr": 4, "may": 5, "jun": 6, "jul": 7,
    "ago": 8, "sep": 9, "sept": 9, "oct": 10, "nov": 11, "dic": 12,
}
MES_NOMBRE = {v: k for k, v in MESES.items() if k != "setiembre"}


# =============================================================================
# MODELO ANALÍTICO
# =============================================================================
# Cada campo conservado se justifica por al menos una pregunta de negocio de
# la sección 4 de la memoria del proyecto:
#
#   P1 magnitud, composición y evolución del comercio bilateral
#   P2 modos y rutas por los que se mueve la carga
#   P3 tiempos, costos y puntos de fricción
#   P4 efecto de los acuerdos comerciales vigentes
#   P5 rol del Corredor Bioceánico frente a la ruta marítima
#   P6 sectores y productos con mayor potencial o cuello de botella
#   P8 estacionalidad y shocks
#
# Los índices son 0-based y provienen de layout_dus.json, validado contra los
# datos reales. La estructura es: campo_canonico -> (indice_DUS, indice_DIN).
# None significa que ese flujo no tiene el campo.

CAMPOS = {
    # -- identificación y tiempo ------------------------------- P1, P8
    "id_declaracion":     (1,   0),
    "numero_item":        (61,  132),
    "fecha_aceptacion":   (0,   39),
    # -- trámite ------------------------------------------------ P3
    "aduana":             (2,   2),
    "tipo_operacion":     (3,   1),
    # -- operador ----------------------------------------------- P1, P6
    "operador_id":        (5,   6),
    "comuna_operador":    (7,   5),
    # -- geografía ---------------------------------------------- P1, P5
    "region_origen":      (14,  None),
    "pais_contraparte":   (19,  21),
    "pais_glosa":         (20,  None),
    "pais_adquisicion":   (None, 22),
    # -- logística ---------------------------------------------- P2, P3, P5
    "via_transporte":     (16,  23),
    "tipo_carga":         (15,  27),
    "transbordo":         (None, 24),
    "puerto_embarque":    (12,  25),
    "puerto_emb_glosa":   (13,  None),
    "puerto_desembarque": (17,  26),
    "puerto_des_glosa":   (18,  None),
    "cia_transporte":     (21,  40),
    "doc_transporte":     (None, 48),
    "fecha_doc_transp":   (None, 49),
    # -- totales de la declaración ------------------------------ P1, P3
    "total_items":        (43,  63),
    "total_bultos":       (44,  68),
    "peso_bruto_total":   (45,  71),
    "valor_fob_total":    (46,  64),
    "valor_flete":        (47,  67),
    "valor_seguro":       (49,  70),
    "valor_cif_total":    (51,  72),
    # -- mercancía ---------------------------------------------- P1, P6
    "descripcion":        (62,  133),
    "arancel":            (69,  157),
    "unidad_medida":      (70,  144),
    "cantidad":           (71,  142),
    "valor_item":         (73,  158),
    "peso_item":          (83,  None),
    # -- acuerdo comercial -------------------------------------- P4
    # En importaciones es un campo propio. En exportaciones hay que buscarlo
    # en las tripletas de observación, por eso se traen los códigos y glosas.
    "acuerdo_codigo":     (None, 148),
    "obs1_codigo":        (74,  None),
    "obs1_glosa":         (76,  None),
    "obs2_codigo":        (77,  None),
    "obs2_glosa":         (79,  None),
    "obs3_codigo":        (80,  None),
    "obs3_glosa":         (82,  None),
}

# Layouts auxiliares de exportación. Se conservan completos porque son
# pequeños y aportan la capa logística (nave y viaje) que el archivo
# principal no trae.
CAMPOS_DOCTRANSP = ["id_declaracion", "fecha_aceptacion", "secuencia",
                    "doc_transporte", "fecha_doc_transp", "nave", "viaje"]
CAMPOS_BULTOS = ["id_declaracion", "fecha_aceptacion", "numero_bulto",
                 "tipo_bulto", "cantidad_bulto", "identificacion_bulto"]

# Esquema fijo de salida para el archivo principal (DUS y DIN). Todas las
# columnas se emiten siempre, aunque el archivo de origen no las tenga: así
# todos los CSV son cargables a una misma tabla de PostgreSQL sin ajustes.
# Los campos que un flujo no posee, o que caen fuera del ancho de un layout
# antiguo, quedan vacíos.
ESQUEMA_SALIDA = [
    "proceso", "anio", "mes", "periodo",
    "fecha_aceptacion", "id_declaracion", "numero_item",
    "aduana", "tipo_operacion", "operador_id", "comuna_operador",
    "region_origen", "pais_contraparte", "pais_glosa", "pais_adquisicion",
    "via_transporte", "tipo_carga", "transbordo",
    "puerto_embarque", "puerto_emb_glosa",
    "puerto_desembarque", "puerto_des_glosa",
    "cia_transporte", "doc_transporte", "fecha_doc_transp",
    "total_items", "total_bultos", "peso_bruto_total",
    "valor_fob_total", "valor_flete", "valor_seguro", "valor_cif_total",
    "descripcion", "arancel", "hs2", "hs4", "hs6",
    "unidad_medida", "cantidad", "valor_item", "peso_item",
    "acuerdo_comercial", "base_valoracion",
    "layout_columnas", "archivo_origen",
]

# Ancho de columnas -> familia de layout. El conteo manda sobre el nombre.
def familia_layout(n_columnas: int, proceso: str) -> str | None:
    """Determina qué layout aplica según el ancho real del archivo."""
    if n_columnas == 6:
        return "bultos"
    if n_columnas == 7:
        return "doctransp"
    if n_columnas == 84:
        return "dus"
    # Importaciones: 178 es el layout oficial; 155-161 son versiones antiguas
    # que son prefijo del mismo, así que se aceptan igual.
    if proceso == "importacion" and 150 <= n_columnas <= 200:
        return "din"
    return None


# =============================================================================
# MÓDULO 1 - DESCUBRIMIENTO
# Identifica qué es cada archivo a partir de su ruta y nombre.
# =============================================================================

# Rangos como "Exportaciones2003-2026" en el nombre de una carpeta contenedora
# harían que cualquier archivo bajo ella se fechara como 2003. Se eliminan
# antes de buscar el año.
RE_RANGO = re.compile(r"(19|20)\d{2}\s*-\s*(19|20)\d{2}")
RE_COMPACTO = re.compile(r"(20\d{2})(0[1-9]|1[0-2])(?!\d)")


def _buscar_anio(textos: list[str]) -> int | None:
    """Busca el año en los textos dados, en orden de prioridad."""
    for t in textos:
        m = re.search(r"(19|20)\d{2}", RE_RANGO.sub(" ", t))
        if m:
            return int(m.group(0))
    return None


def _buscar_mes(textos: list[str]) -> int | None:
    """Busca el mes: formato compacto AAAAMM, nombre completo o abreviatura."""
    for t in textos:
        compacto = RE_COMPACTO.search(t)
        if compacto:
            return int(compacto.group(2))
        for nombre, num in MESES.items():
            if nombre in t:
                return num
        # El guion bajo es carácter de palabra en regex, así que "ene_2013" no
        # daría frontera tras "ene". Se normaliza a espacio antes de buscar.
        plano = t.replace("_", " ")
        for abrev, num in MESES_ABREV.items():
            if re.search(rf"\b{abrev}\b", plano):
                return num
    return None


def identificar(ruta: Path) -> dict | None:
    """Deduce proceso, año y mes de un archivo. Devuelve None si no lo logra.

    Busca en el nombre del archivo primero y luego en las carpetas
    contenedoras, de la más cercana a la más lejana, porque Aduanas reparte
    el dato entre el nombre y la ruta ("DIC - Exportaciones - Bultos.txt"
    dentro de "SerNacAdu_Exportaciones2015" solo tiene el mes en el nombre).

    El subtipo NO se deduce aquí: se determina más adelante contando las
    columnas, porque los nombres de Aduanas no son fiables.
    """
    nombre = ruta.name.lower()
    completa = str(ruta).lower()

    if "exporta" in nombre or "expo" in nombre or "/exportaciones" in completa:
        proceso = "exportacion"
    elif "importa" in nombre or "impo" in nombre or "/importaciones" in completa:
        proceso = "importacion"
    else:
        return None

    # Prioridad: nombre del archivo, luego carpetas de la más cercana a la más lejana
    textos = [nombre] + [p.name.lower() for p in ruta.parents]

    anio = _buscar_anio(textos)
    mes = _buscar_mes(textos)
    if anio is None or mes is None:
        return None

    return {"proceso": proceso, "anio": anio, "mes": mes, "ruta": ruta}


def descubrir(origen: Path, filtro_anio: int | None = None) -> list[dict]:
    """Recorre el árbol y devuelve la lista de archivos identificados."""
    encontrados, sin_identificar = [], []
    for ruta in sorted(origen.rglob("*.txt")):
        if not ruta.is_file():
            continue
        info = identificar(ruta)
        if info is None:
            sin_identificar.append(ruta.name)
        elif filtro_anio is None or info["anio"] == filtro_anio:
            encontrados.append(info)

    if sin_identificar:
        print(f"  [aviso] {len(sin_identificar)} archivos sin identificar: "
              f"{', '.join(sin_identificar[:3])}...")
    return encontrados


# =============================================================================
# MÓDULO 2 - DETECCIÓN DE ESTRUCTURA
# =============================================================================

def contar_columnas(ruta: Path) -> int:
    """Cuenta las columnas de la primera línea sin cargar el archivo entero."""
    with open(ruta, encoding="latin-1") as f:
        primera = f.readline()
    return len(primera.rstrip("\r\n").split(";"))


# =============================================================================
# MÓDULO 3 - EXTRACCIÓN
# Lee del .txt solo las columnas del modelo analítico.
# =============================================================================

def _plan_columnas(familia: str, ancho: int) -> dict[str, int]:
    """Devuelve {campo_canonico: indice} para las columnas que existen en este
    archivo. Las posiciones que caen más allá del ancho real se omiten: es lo
    que permite procesar las importaciones antiguas de 155-161 columnas."""
    if familia == "dus":
        pares = {c: idx[0] for c, idx in CAMPOS.items() if idx[0] is not None}
    elif familia == "din":
        pares = {c: idx[1] for c, idx in CAMPOS.items() if idx[1] is not None}
    elif familia == "doctransp":
        pares = {c: i for i, c in enumerate(CAMPOS_DOCTRANSP)}
    elif familia == "bultos":
        pares = {c: i for i, c in enumerate(CAMPOS_BULTOS)}
    else:
        return {}
    return {c: i for c, i in pares.items() if i < ancho}


def extraer(ruta: Path, familia: str, ancho: int) -> pd.DataFrame:
    """Lee el archivo quedándose solo con las columnas necesarias.

    usecols reduce drásticamente la memoria: de 178 columnas a ~35 en
    importaciones. Se lee todo como texto y la conversión de tipos se hace
    después, en el módulo de normalización.
    """
    plan = _plan_columnas(familia, ancho)
    if not plan:
        raise ValueError(f"sin plan de columnas para familia '{familia}'")

    indices = sorted(plan.values())
    df = pd.read_csv(ruta, usecols=indices, **LECTURA)

    # pandas devuelve las columnas ordenadas por índice; se renombran al
    # nombre canónico usando el mapa inverso.
    inverso = {i: c for c, i in plan.items()}
    df.columns = [inverso[i] for i in indices]
    return df


# =============================================================================
# MÓDULO 4 - NORMALIZACIÓN
# Deja los datos en tipos y formatos consistentes entre ambos flujos.
# =============================================================================

COLUMNAS_FECHA = ["fecha_aceptacion", "fecha_doc_transp"]
COLUMNAS_NUMERO = ["total_items", "total_bultos", "peso_bruto_total",
                   "valor_fob_total", "valor_flete", "valor_seguro",
                   "valor_cif_total", "cantidad", "valor_item", "peso_item",
                   "cantidad_bulto"]


def _fecha(serie: pd.Series) -> pd.Series:
    """DDMMYYYY -> YYYY-MM-DD. Los nulos vienen como '00000000'."""
    s = serie.astype(str).str.strip()
    s = s.where(s.str.fullmatch(r"\d{8}") & (s != "00000000"))
    return pd.to_datetime(s, format="%d%m%Y", errors="coerce").dt.strftime("%Y-%m-%d")


def _numero(serie: pd.Series) -> pd.Series:
    """Decimal con coma -> decimal con punto."""
    return pd.to_numeric(
        serie.astype(str).str.strip().str.replace(",", ".", regex=False),
        errors="coerce")


def _acuerdo_exportacion(df: pd.DataFrame) -> pd.Series:
    """En exportaciones el acuerdo comercial va en las tripletas de
    observación, identificado por el código 68. Se busca en las tres y se
    devuelve la glosa (ej. 'ACEM' = ACE Mercosur)."""
    resultado = pd.Series([None] * len(df), index=df.index, dtype="object")
    for n in (1, 2, 3):
        cod, glosa = f"obs{n}_codigo", f"obs{n}_glosa"
        if cod not in df.columns or glosa not in df.columns:
            continue
        es68 = df[cod].astype(str).str.strip().str.lstrip("0") == "68"
        resultado = resultado.where(~es68, df[glosa].astype(str).str.strip())
    return resultado


def normalizar(df: pd.DataFrame, info: dict, familia: str,
               ancho: int) -> pd.DataFrame:
    """Aplica tipos, deriva las columnas de análisis y añade la trazabilidad."""
    # -- tipos --
    for col in COLUMNAS_FECHA:
        if col in df.columns:
            df[col] = _fecha(df[col])
    for col in COLUMNAS_NUMERO:
        if col in df.columns:
            df[col] = _numero(df[col])
    for col in df.select_dtypes(include="object").columns:
        df[col] = df[col].str.strip()

    # -- derivadas de mercancía: HS a distintos niveles de agregación --
    if "arancel" in df.columns:
        hs = df["arancel"].fillna("").str.replace(r"\D", "", regex=True).str.zfill(8)
        df["hs2"] = hs.str[:2]
        df["hs4"] = hs.str[:4]
        df["hs6"] = hs.str[:6]

    # -- acuerdo comercial unificado entre ambos flujos --
    if familia == "dus":
        df["acuerdo_comercial"] = _acuerdo_exportacion(df)
        df = df.drop(columns=[c for c in df.columns
                              if c.startswith(("obs1_", "obs2_", "obs3_"))])
    elif familia == "din" and "acuerdo_codigo" in df.columns:
        df["acuerdo_comercial"] = df["acuerdo_codigo"]

    # -- base de valoración: exportaciones son FOB, importaciones CIF --
    if familia in ("dus", "din"):
        df["base_valoracion"] = "FOB" if familia == "dus" else "CIF"

    # -- trazabilidad: de dónde salió cada fila --
    df.insert(0, "proceso", info["proceso"])
    df.insert(1, "anio", info["anio"])
    df.insert(2, "mes", info["mes"])
    df.insert(3, "periodo", f"{info['anio']}-{info['mes']:02d}")
    df["layout_columnas"] = ancho
    df["archivo_origen"] = info["ruta"].name

    # Esquema uniforme: solo para el archivo principal. Bultos y documentos de
    # transporte son tablas aparte, con su propio grano y sus propias columnas.
    if familia in ("dus", "din"):
        df = df.reindex(columns=ESQUEMA_SALIDA)
    return df


# =============================================================================
# MÓDULO 5 - ESCRITURA
# =============================================================================

def ruta_salida(destino: Path, info: dict, familia: str) -> Path:
    """Arma carpeta y nombre normalizados.

    Estructura: <destino>/<Proceso><año>/<proceso>_<año>_<NN>_<mes>[_familia].csv
    Un archivo por mes, sin concatenar: si un mes viene con problemas se
    regenera y recarga solo ese, sin afectar al resto de la serie.
    """
    carpeta = f"{'Exportaciones' if info['proceso'] == 'exportacion' else 'Importaciones'}{info['anio']}"
    sufijo = "" if familia in ("dus", "din") else f"_{familia}"
    nombre = (f"{info['proceso']}_{info['anio']}_{info['mes']:02d}_"
              f"{MES_NOMBRE[info['mes']]}{sufijo}.csv")
    return destino / carpeta / nombre


def escribir(df: pd.DataFrame, salida: Path) -> None:
    """Escritura atómica: .parcial y renombrado al terminar."""
    salida.parent.mkdir(parents=True, exist_ok=True)
    parcial = salida.with_suffix(".csv.parcial")
    df.to_csv(parcial, index=False, encoding="utf-8")
    os.replace(parcial, salida)


# =============================================================================
# ORQUESTADOR
# =============================================================================

def procesar(info: dict, destino: Path, rehacer: bool) -> dict:
    """Ejecuta el pipeline completo sobre un archivo y devuelve su resultado."""
    resultado = {"archivo": info["ruta"].name, "proceso": info["proceso"],
                 "periodo": f"{info['anio']}-{info['mes']:02d}",
                 "familia": "", "columnas": 0, "filas": 0, "estado": ""}

    ancho = contar_columnas(info["ruta"])
    familia = familia_layout(ancho, info["proceso"])
    resultado["columnas"] = ancho

    if familia is None:
        resultado["estado"] = f"layout desconocido ({ancho} columnas)"
        return resultado
    resultado["familia"] = familia

    salida = ruta_salida(destino, info, familia)
    if salida.exists() and not rehacer:
        resultado["estado"] = "ya existe"
        return resultado

    df = extraer(info["ruta"], familia, ancho)
    df = normalizar(df, info, familia, ancho)
    escribir(df, salida)

    resultado["filas"] = len(df)
    resultado["estado"] = "ok"
    return resultado


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[3])
    ap.add_argument("--anio", type=int, help="procesar solo ese año")
    ap.add_argument("--rehacer", action="store_true",
                    help="reprocesar aunque el CSV ya exista")
    args = ap.parse_args()

    if not ORIGEN.exists():
        sys.exit(f"No existe la carpeta de origen: {ORIGEN}")

    print(f"Origen : {ORIGEN}")
    print(f"Destino: {DESTINO}\n")

    archivos = descubrir(ORIGEN, args.anio)
    print(f"Archivos a procesar: {len(archivos)}\n")

    resultados = []
    for i, info in enumerate(archivos, 1):
        try:
            r = procesar(info, DESTINO, args.rehacer)
        except Exception as e:
            r = {"archivo": info["ruta"].name, "proceso": info["proceso"],
                 "periodo": f"{info['anio']}-{info['mes']:02d}", "familia": "",
                 "columnas": 0, "filas": 0, "estado": f"ERROR: {e}"}
        resultados.append(r)
        if r["estado"] not in ("ya existe",):
            print(f"[{i}/{len(archivos)}] {r['periodo']} {r['familia']:<10} "
                  f"{r['filas']:>8,} filas  {r['estado']}")

    # -- registro de proceso, para auditar qué entró y qué no --
    DESTINO.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(resultados).to_csv(REGISTRO, index=False, encoding="utf-8")

    ok = sum(1 for r in resultados if r["estado"] == "ok")
    existentes = sum(1 for r in resultados if r["estado"] == "ya existe")
    problemas = [r for r in resultados if r["estado"] not in ("ok", "ya existe")]
    filas = sum(r["filas"] for r in resultados)

    print(f"\n{'='*60}")
    print(f"Procesados: {ok} | ya existían: {existentes} | "
          f"con problema: {len(problemas)}")
    print(f"Filas escritas: {filas:,}")
    if problemas:
        print("\nArchivos no procesados:")
        for r in problemas[:10]:
            print(f"  {r['archivo']}: {r['estado']}")
    print(f"\nRegistro: {REGISTRO.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
