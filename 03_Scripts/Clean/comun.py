#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
===============================================================================
Módulo común de la etapa de LIMPIEZA
===============================================================================

QUÉ ES
    Motor compartido por los scripts de normalización. No se ejecuta solo:
    cada script de tipo (normalizar_dus, normalizar_din, normalizar_bultos,
    normalizar_doctransp, normalizar_din_antiguo) lo importa y le entrega su
    propia configuración de layout.

QUÉ PARTE DEL PROCESO CUBRE
    descarga -> extracción -> [LIMPIEZA: este módulo] -> carga SQL

POR QUÉ EXISTE
    Los cinco scripts comparten el 90% de la mecánica (identificar el periodo,
    leer con los parámetros correctos, normalizar tipos, escribir de forma
    atómica, registrar). Centralizarla evita mantener cinco copias de la misma
    lógica y garantiza que una corrección se aplique a todos los tipos.
===============================================================================
"""

from __future__ import annotations

import argparse
import csv
import os
import re
from pathlib import Path

import pandas as pd

# =============================================================================
# CONFIGURACIÓN GLOBAL
# =============================================================================

RAIZ = Path(__file__).resolve().parents[2]
ORIGEN = RAIZ / "02_Datos" / "raw" / "SerNacAduanas"
DESTINO = RAIZ / "02_Datos" / "processed" / "ServNacAduan"

# Parámetros de lectura. Cada uno corrige un defecto verificado del formato de
# Aduanas; ver decisión D-12 de la memoria del proyecto.
LECTURA = dict(
    sep=";",                    # el delimitador real es punto y coma
    encoding="latin-1",         # los archivos vienen en ISO-8859-1
    header=None,                # no traen fila de encabezado
    dtype=str,                  # preserva ceros a la izquierda de los códigos
    quoting=csv.QUOTE_NONE,     # las glosas traen comillas sueltas que fusionan filas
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

# Un rango como "Exportaciones2003-2026" en una carpeta contenedora haría que
# todo archivo bajo ella se fechara como 2003. Se elimina antes de buscar el año.
RE_RANGO = re.compile(r"(19|20)\d{2}\s*-\s*(19|20)\d{2}")
RE_COMPACTO = re.compile(r"(20\d{2})(0[1-9]|1[0-2])(?!\d)")


# =============================================================================
# 1 - IDENTIFICACIÓN DEL ARCHIVO
# =============================================================================

def _buscar_anio(textos: list[str]) -> int | None:
    for t in textos:
        m = re.search(r"(19|20)\d{2}", RE_RANGO.sub(" ", t))
        if m:
            return int(m.group(0))
    return None


def _buscar_mes(textos: list[str]) -> int | None:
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
    """Deduce proceso, año y mes de un archivo; None si no lo logra.

    Busca en el nombre del archivo primero y luego en las carpetas
    contenedoras, de la más cercana a la más lejana, porque Aduanas reparte el
    dato entre ambos ("DIC - Exportaciones - Bultos.txt" dentro de
    "SerNacAdu_Exportaciones2015" solo trae el mes en el nombre).

    El tipo de layout NO se deduce aquí: se determina contando columnas,
    porque los nombres de Aduanas no son fiables (hay al menos un archivo
    rotulado "Documentos de Transporte" que en realidad contiene bultos).
    """
    nombre = ruta.name.lower()
    completa = str(ruta).lower()

    if "exporta" in nombre or "expo" in nombre or "/exportaciones" in completa:
        proceso = "exportacion"
    elif "importa" in nombre or "impo" in nombre or "/importaciones" in completa:
        proceso = "importacion"
    else:
        return None

    textos = [nombre] + [p.name.lower() for p in ruta.parents]
    anio, mes = _buscar_anio(textos), _buscar_mes(textos)
    if anio is None or mes is None:
        return None

    return {"proceso": proceso, "anio": anio, "mes": mes, "ruta": ruta}


def contar_columnas(ruta: Path) -> int:
    """Cuenta las columnas de la primera línea sin cargar el archivo entero."""
    with open(ruta, encoding="latin-1") as f:
        return len(f.readline().rstrip("\r\n").split(";"))


# =============================================================================
# 2 - EXTRACCIÓN
# =============================================================================

def extraer(ruta: Path, campos: dict[str, int], ancho: int) -> pd.DataFrame:
    """Lee del .txt solo las columnas del modelo analítico.

    usecols reduce drásticamente la memoria: de 178 columnas a ~35. Las
    posiciones que caen más allá del ancho real del archivo se omiten, que es
    lo que permite procesar los layouts antiguos más cortos.
    """
    plan = {c: i for c, i in campos.items() if i < ancho}
    if not plan:
        raise ValueError("ninguna columna del modelo cabe en este archivo")

    indices = sorted(plan.values())
    df = pd.read_csv(ruta, usecols=indices, **LECTURA)
    inverso = {i: c for c, i in plan.items()}
    df.columns = [inverso[i] for i in indices]
    return df


# =============================================================================
# 3 - NORMALIZACIÓN
# =============================================================================

def fecha(serie: pd.Series) -> pd.Series:
    """DDMMYYYY -> YYYY-MM-DD. Los nulos vienen como '00000000'."""
    s = serie.astype(str).str.strip()
    s = s.where(s.str.fullmatch(r"\d{8}") & (s != "00000000"))
    return pd.to_datetime(s, format="%d%m%Y", errors="coerce").dt.strftime("%Y-%m-%d")


def numero(serie: pd.Series) -> pd.Series:
    """Decimal con coma -> decimal con punto."""
    return pd.to_numeric(
        serie.astype(str).str.strip().str.replace(",", ".", regex=False),
        errors="coerce")


def derivar_hs(df: pd.DataFrame, columna: str = "arancel") -> pd.DataFrame:
    """Agrega hs2, hs4 y hs6 desde el código arancelario de 8 dígitos.

    El HS6 es el nivel pivote: es lo único comparable con la NCM brasileña,
    porque más allá del sexto dígito las aperturas nacionales difieren.
    """
    if columna not in df.columns:
        return df
    hs = df[columna].fillna("").astype(str).str.replace(r"\D", "", regex=True).str.zfill(8)
    df["hs2"], df["hs4"], df["hs6"] = hs.str[:2], hs.str[:4], hs.str[:6]
    return df


def consolidar_descripcion(df: pd.DataFrame, base: str,
                           atributos: list[str]) -> pd.DataFrame:
    """Une la descripción de la mercancía, que Aduanas reparte en varios campos.

    El campo base viene empaquetado como "<codigo interno>~<texto>~<texto>",
    con el "~" repetido, y el texto CONTINÚA en los atributos siguientes: sin
    ellos "MALLAS DE ACERO 2.45X2.40 PARA USO INDUSTRIAL" se guardaba como
    solo "MALLAS". Se separa el código interno del exportador y se reconstruye
    la descripción completa en una sola columna.
    """
    partes = df[base].fillna("").astype(str).str.split("~")
    df["codigo_producto"] = partes.str[0].str.strip()
    texto = partes.apply(lambda x: " ".join(t.strip() for t in x[1:] if t.strip())
                         if len(x) > 1 else (x[0].strip() if x else ""))

    for a in atributos:
        if a in df.columns:
            extra = df[a].fillna("").astype(str).str.replace("~", " ", regex=False).str.strip()
            texto = (texto + " " + extra).str.strip()

    df["descripcion"] = texto.str.replace(r"\s+", " ", regex=True).str.strip()
    return df.drop(columns=[c for c in [base] + atributos if c in df.columns])


def aplicar_tipos(df: pd.DataFrame, fechas: list[str],
                  numeros: list[str]) -> pd.DataFrame:
    """Convierte fechas y numéricos, y limpia espacios de los textos."""
    for c in fechas:
        if c in df.columns:
            df[c] = fecha(df[c])
    for c in numeros:
        if c in df.columns:
            df[c] = numero(df[c])
    for c in df.select_dtypes(include="object").columns:
        df[c] = df[c].str.strip()
    return df


# =============================================================================
# 4 - ESCRITURA
# =============================================================================

def escribir(df: pd.DataFrame, salida: Path) -> None:
    """Escritura atómica: primero .parcial y renombrado al terminar, para que
    una interrupción no deje un CSV truncado que la corrida siguiente daría
    por bueno y saltaría."""
    salida.parent.mkdir(parents=True, exist_ok=True)
    parcial = salida.with_suffix(".csv.parcial")
    df.to_csv(parcial, index=False, encoding="utf-8")
    os.replace(parcial, salida)


def ruta_salida(carpeta: str, info: dict, sufijo: str) -> Path:
    """<DESTINO>/<carpeta>/<año>/<proceso>_<año>_<NN>_<mes><sufijo>.csv

    Una carpeta por tipo y año. Un archivo por mes, sin concatenar: si un mes
    viene con problemas se regenera y recarga solo ese.
    """
    nombre = (f"{info['proceso']}_{info['anio']}_{info['mes']:02d}_"
              f"{MES_NOMBRE[info['mes']]}{sufijo}.csv")
    return DESTINO / carpeta / str(info["anio"]) / nombre


# =============================================================================
# 5 - ORQUESTADOR GENÉRICO
# =============================================================================

def ejecutar(cfg: dict) -> None:
    """Corre el pipeline completo para un tipo de layout.

    cfg debe traer:
        tipo        nombre corto del tipo, para mensajes y registro
        carpeta     subcarpeta de salida (Export, Import, Bultos, Docs)
        sufijo      sufijo del nombre de archivo ("" para los principales)
        proceso     "exportacion" | "importacion" | None (ambos)
        acepta      función ancho -> bool, decide si el archivo es de este tipo
        campos      {campo_canonico: indice_0based}
        esquema     lista de columnas de salida, en orden
        fechas      columnas a convertir a fecha
        numeros     columnas a convertir a número
        post        (opcional) función (df, info, ancho) -> df
        sobrescribe (opcional) True para rehacer siempre
    """
    ap = argparse.ArgumentParser(description=f"Normaliza archivos tipo {cfg['tipo']}")
    ap.add_argument("--anio", type=int, help="procesar solo ese año")
    ap.add_argument("--rehacer", action="store_true",
                    help="reprocesar aunque el CSV ya exista")
    args = ap.parse_args()

    rehacer = args.rehacer or cfg.get("sobrescribe", False)

    print(f"Tipo   : {cfg['tipo']}")
    print(f"Origen : {ORIGEN}")
    print(f"Destino: {DESTINO / cfg['carpeta']}\n")

    # Registro previo: permite conservar el conteo de filas de los archivos
    # que se salten por existir ya, en vez de registrarlos como 0.
    ruta_reg = DESTINO / cfg["carpeta"] / f"_registro_{cfg['tipo']}.csv"
    filas_previas = {}
    if ruta_reg.exists():
        prev = pd.read_csv(ruta_reg)
        filas_previas = dict(zip(prev["archivo_origen"], prev["filas"]))

    resultados = []
    for ruta in sorted(ORIGEN.rglob("*.txt")):
        if not ruta.is_file():
            continue
        info = identificar(ruta)
        if info is None:
            continue
        if cfg["proceso"] and info["proceso"] != cfg["proceso"]:
            continue
        if args.anio and info["anio"] != args.anio:
            continue

        ancho = contar_columnas(ruta)
        if not cfg["acepta"](ancho):
            continue          # no es de este tipo: lo procesa otro script

        fila = {"tipo": cfg["tipo"], "anio": info["anio"], "mes": info["mes"],
                "archivo_origen": ruta.name, "columnas_origen": ancho,
                "filas": 0, "estado": ""}

        salida = ruta_salida(cfg["carpeta"], info, cfg["sufijo"])
        if salida.exists() and not rehacer:
            fila["estado"] = "ya existe"
            # Conserva el conteo: del registro previo si está, y si no se
            # cuentan las líneas del CSV ya escrito. Sin esto el resumen por
            # año subcontaría cada vez que se reanuda el proceso.
            previo = int(filas_previas.get(ruta.name, 0) or 0)
            if previo > 0:
                fila["filas"] = previo
            else:
                with open(salida, encoding="utf-8") as f:
                    fila["filas"] = max(sum(1 for _ in f) - 1, 0)
            resultados.append(fila)
            continue

        try:
            df = extraer(ruta, cfg["campos"], ancho)
            df = aplicar_tipos(df, cfg.get("fechas", []), cfg.get("numeros", []))
            if cfg.get("post"):
                df = cfg["post"](df, info, ancho)

            # Trazabilidad: de qué archivo y con qué layout salió cada fila.
            df.insert(0, "proceso", info["proceso"])
            df.insert(1, "anio", info["anio"])
            df.insert(2, "mes", info["mes"])
            df.insert(3, "periodo", f"{info['anio']}-{info['mes']:02d}")
            df["layout_columnas"] = ancho
            df["archivo_origen"] = ruta.name

            # Esquema fijo: todos los CSV del tipo son cargables a una misma
            # tabla, aunque el origen no tuviera alguna columna.
            df = df.reindex(columns=cfg["esquema"])

            escribir(df, salida)
            fila["filas"], fila["estado"] = len(df), "ok"
            print(f"  {info['anio']}-{info['mes']:02d}  {len(df):>9,} filas  "
                  f"({ancho} col)  {salida.name}")
        except Exception as e:
            fila["estado"] = f"ERROR: {e}"
            print(f"  {info['anio']}-{info['mes']:02d}  FALLO: {e}")

        resultados.append(fila)

    guardar_registro(cfg, resultados)


def guardar_registro(cfg: dict, resultados: list[dict]) -> None:
    """Escribe el registro del proceso por tipo y año, y resume en pantalla."""
    if not resultados:
        print("Sin archivos de este tipo para procesar.")
        return

    reg = pd.DataFrame(resultados).sort_values(["anio", "mes"])
    destino_reg = DESTINO / cfg["carpeta"] / f"_registro_{cfg['tipo']}.csv"
    destino_reg.parent.mkdir(parents=True, exist_ok=True)

    # Se acumula con lo ya registrado, quedándose con la corrida más reciente
    # de cada archivo, para no perder el historial al procesar por año.
    if destino_reg.exists():
        previo = pd.read_csv(destino_reg)
        reg = (pd.concat([previo, reg])
                 .drop_duplicates(subset=["tipo", "archivo_origen"], keep="last")
                 .sort_values(["anio", "mes"]))
    reg.to_csv(destino_reg, index=False, encoding="utf-8")

    ok = (reg["estado"] == "ok").sum()
    existentes = (reg["estado"] == "ya existe").sum()
    errores = reg[~reg["estado"].isin(["ok", "ya existe"])]

    print(f"\n{'='*62}")
    print(f"{cfg['tipo']}: {ok} procesados | {existentes} ya existían | "
          f"{len(errores)} con error")
    print(f"Filas en destino: {reg['filas'].sum():,}")

    # Resumen por año, que es el nivel al que interesa auditar el proceso.
    por_anio = reg.groupby("anio").agg(archivos=("archivo_origen", "count"),
                                       filas=("filas", "sum"))
    print(f"\nPor año:")
    for anio, r in por_anio.iterrows():
        print(f"   {anio}  {r['archivos']:>3} archivos  {r['filas']:>12,} filas")

    if len(errores):
        print("\nCon error:")
        for _, e in errores.head(10).iterrows():
            print(f"   {e['archivo_origen']}: {e['estado']}")
    print(f"\nRegistro: {destino_reg.relative_to(RAIZ)}")
