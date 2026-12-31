#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Estructura los registros DUS (exportaciones) del Servicio Nacional de Aduanas.

Aduanas publica TRES archivos por mes, que este script concilia:

    exportaciones-<mes>-<año>                        cabecera + ítem   (84 campos)
    exportaciones-<mes>-<año>-bultos                 bultos            ( 6 campos)
    exportaciones-<mes>-<año>-documentos-de-transporte  transporte     ( 7 campos)

Los tres se enlazan por NUMEROIDENT + FECHAACEPT. Pese a la extensión (.xls o .txt)
son TEXTO PLANO delimitado por ";", sin encabezado, en ISO-8859-1 y con CRLF.

El layout NO está codificado aquí: se lee de la hoja "titulos" del diccionario
oficial de Aduanas, de modo que cualquier cambio de estructura se detecta solo.

Uso:
    python3 03_Scripts/_legado/estructurar_dus.py
    python3 03_Scripts/_legado/estructurar_dus.py --pais 220   # limita las salidas a Brasil
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import unicodedata
import zipfile
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
RAW = RAIZ / "02_Datos" / "raw"
INTERIM = RAIZ / "02_Datos" / "interim"
PROCESSED = RAIZ / "02_Datos" / "processed"
EXTERNAL = RAIZ / "02_Datos" / "external" / "aduanas"

DICCIONARIO = EXTERNAL / "aduanas_campos_DUS_DIN_v2.0.xlsx"
LAYOUT_JSON = EXTERNAL / "layout_dus.json"

# Bloques del diccionario oficial (hoja "titulos") y su nº de campos esperado
BLOQUES = {"DUS": 84, "DUS BULTOS": 6, "DUS DOC TRANSP": 7}
CORTE_ITEM = 61          # en el DUS, los primeros 61 campos son de cabecera

COD_BRASIL = "220"
COD_ARGENTINA = "224"    # país de tránsito de la ruta terrestre

# Vía de transporte: Compendio de Normas de Aduanas, Anexo 51-13.
VIA_TRANSPORTE = {
    "1": "Marítima, fluvial y lacustre",
    "4": "Aéreo",
    "5": "Postal",
    "6": "Ferroviario",
    "7": "Carretero / terrestre",
    "8": "Oleoductos, gasoductos",
    "9": "Tendido eléctrico",
    "10": "Otra",
    "11": "Courier / aéreo",
    "0": "Sin información",
}

# Tipo de carga: Compendio de Normas, Anexo 51-12, confirmado contra el esquema
# VocabularioAduanas-v1-0.xsd publicado por Aduanas.
TIPO_CARGA = {
    "F": "Frigorizada",
    "G": "Granel sólido",
    "L": "Granel líquido o gaseoso",
    "O": "Electricidad",
    "R": "General",
    "S": "Servicios",
}

# Prefijo del N° de documento de transporte = código SCAC del transportista.
# Tabla parcial: solo los prefijos identificados con certeza. Los no mapeados
# conservan el SCAC en bruto en la columna _scac.
SCAC = {
    "MAEU": "Maersk",
    "MEDU": "MSC",
    "HLCU": "Hapag-Lloyd",
    "COSU": "COSCO Shipping",
    "ONEY": "Ocean Network Express (ONE)",
    "ZIMU": "ZIM",
    "EGLV": "Evergreen",
    "CMDU": "CMA CGM",
    "HDMU": "HMM",
    "OOLU": "OOCL",
    "SUDU": "Hamburg Süd",
    "YMLU": "Yang Ming",
    "APLU": "APL",
    "SAFM": "Safmarine",
}

RE_CONTENEDOR = re.compile(r"\b([A-Z]{3}[UJZ]\d{7})\b")   # ISO 6346
RE_GUIA_AEREA = re.compile(r"^\d{3}-?\d{8}$")
# El SCAC son las 4 primeras letras del conocimiento de embarque, pero el resto
# del número no empieza necesariamente con un dígito: MAEU262556292 (Maersk),
# MEDUFP588496 (MSC), HLCUSCL251226665 (Hapag-Lloyd), ONEYSCLF34446700 (ONE).
RE_SCAC = re.compile(r"^([A-Z]{4})[A-Z0-9]{5,}$")

# Códigos de observación de ítem con significado estable, pivoteados a columna
# propia. El resto se conserva agrupado en "_obs_otras".
OBS_A_COLUMNA = {
    "68": "_acuerdo_comercial",
    "99": "_unidad_declarada",
    "64": "_variacion_precio_unitario",
    "65": "_aumento_precio_unitario",
    "61": "_referencia_operacion",
    "58": "_agente_almacenista",
    "72": "_tipo_precio",
}

# Campos de cabecera que se arrastran al ítem en la tabla analítica de Brasil,
# para que quede lista para análisis sin necesidad de un join.
CABECERA_AL_ITEM = [
    "aduana", "tipooperacion", "nro_exportador", "comunaexportadorppal",
    "regionorigen", "puertoemb", "glosapuertoemb", "tipocarga", "viatransporte",
    "puertodesemb", "glosapuertodesemb", "paisdestino", "glosapaisdestino",
    "nombreciatransp", "modalidadventa", "clausulaventa", "formapago",
    "totalitem", "totalbultos", "pesobrutototal", "totalvalorfob",
    "valorflete", "valorseguro", "valorcif",
]

NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


# ---------------------------------------------------------------- layout ----
def _filas_hoja(hoja_xml, shared):
    root = ET.fromstring(hoja_xml)
    for row in root.iter(f"{NS}row"):
        valores = []
        for c in row.findall(f"{NS}c"):
            v = c.find(f"{NS}v")
            if c.get("t") == "s" and v is not None:
                valores.append(shared[int(v.text)])
            else:
                valores.append((v.text if v is not None else "") or "")
        yield [x.strip() for x in valores]


def layouts_oficiales() -> dict[str, list[str]]:
    """Lee los layouts de DUS, bultos y documentos de transporte del diccionario."""
    if LAYOUT_JSON.exists():
        guardado = json.loads(LAYOUT_JSON.read_text(encoding="utf-8")).get("layouts", {})
        if all(len(guardado.get(b, [])) == n for b, n in BLOQUES.items()):
            return guardado

    if not DICCIONARIO.exists():
        sys.exit(
            f"Falta el diccionario oficial en {DICCIONARIO}.\n"
            "Descargar de: https://datos.gob.cl/dataset/"
            "diccionario-de-datos-para-datos-abiertos-aduana"
        )

    z = zipfile.ZipFile(DICCIONARIO)
    shared = []
    if "xl/sharedStrings.xml" in z.namelist():
        raiz = ET.fromstring(z.read("xl/sharedStrings.xml"))
        for si in raiz.findall(f"{NS}si"):
            shared.append("".join(t.text or "" for t in si.iter(f"{NS}t")))

    wb = ET.fromstring(z.read("xl/workbook.xml"))
    rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
    destino = {r.get("Id"): r.get("Target") for r in rels}
    nsr = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
    objetivo = None
    for sh in wb.find(f"{NS}sheets"):
        if sh.get("name") == "titulos":
            t = destino[sh.get(nsr)].lstrip("/")
            objetivo = t if t.startswith("xl/") else "xl/" + t
    if objetivo is None:
        sys.exit("El diccionario no trae la hoja 'titulos'.")

    filas = list(_filas_hoja(z.read(objetivo), shared))
    layouts: dict[str, list[str]] = {}
    for i, fila in enumerate(filas):
        etiqueta = (fila[0].strip().upper() if fila else "")
        if etiqueta in BLOQUES and i + 1 < len(filas):
            layouts[etiqueta] = [c for c in filas[i + 1] if c]

    for bloque, esperado in BLOQUES.items():
        obtenido = len(layouts.get(bloque, []))
        if obtenido != esperado:
            sys.exit(f"Layout '{bloque}': {obtenido} campos leídos, se esperaban {esperado}.")

    LAYOUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    LAYOUT_JSON.write_text(
        json.dumps(
            {
                "fuente": "Servicio Nacional de Aduanas - Diccionario de Datos "
                          "para Datos Abiertos v2.0 (datos.gob.cl)",
                "archivo": DICCIONARIO.name,
                "hoja": "titulos",
                "corte_item_dus": CORTE_ITEM,
                "layouts": layouts,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    return layouts


# ------------------------------------------------------------ normalizar ----
def col(nombre: str) -> str:
    s = unicodedata.normalize("NFKD", nombre).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9_]", "_", s.strip().lower()).strip("_")


def fecha(valor: str) -> str:
    """DDMMYYYY -> YYYY-MM-DD. '' si es nula o inválida."""
    v = valor.strip()
    if len(v) != 8 or not v.isdigit() or v == "00000000":
        return ""
    d, m, a = v[:2], v[2:4], v[4:]
    if not ("01" <= m <= "12" and "01" <= d <= "31" and a >= "1990"):
        return ""
    return f"{a}-{m}-{d}"


def numero(valor: str) -> str:
    v = valor.strip().replace(".", "").replace(",", ".") if "," in valor else valor.strip()
    if v in ("", "-"):
        return ""
    try:
        float(v)
    except ValueError:
        return ""
    return v


def entero(valor: str) -> int:
    v = re.sub(r"\D", "", valor or "")
    return int(v) if v else 0


# --------------------------------------------------------- descubrimiento ---
RE_MES = re.compile(r"exportaciones[-_ ]+([a-záéíóú]+)[-_ ]+(\d{4})", re.IGNORECASE)


def clasificar(p: Path) -> str:
    n = p.name.lower()
    if "bulto" in n:
        return "bultos"
    if "transporte" in n:
        return "doctransp"
    return "principal"


def descubrir_grupos() -> dict[str, dict[str, Path]]:
    """Agrupa los tres archivos de cada mes bajo una clave 'mes-año'."""
    grupos: dict[str, dict[str, Path]] = defaultdict(dict)
    for p in sorted(RAW.rglob("*")):
        if not p.is_file() or p.suffix.lower() not in (".xls", ".txt", ".csv"):
            continue
        if "export" not in p.name.lower():
            continue
        m = RE_MES.search(p.parent.name) or RE_MES.search(p.name)
        if not m:
            continue
        clave = f"{m.group(1).lower()}-{m.group(2)}"
        grupos[clave][clasificar(p)] = p
    return dict(grupos)


# ------------------------------------------------------ proceso principal ---
def procesar_principal(ruta: Path, etiqueta: str, campos: list[str],
                       filtro_pais: str | None, dim_pais: dict, dim_puerto: dict,
                       cabeceras_brasil: dict, w_brasil: csv.DictWriter) -> dict:
    nom = [col(c) for c in campos]
    idx = {c: k for k, c in enumerate(nom)}
    i_cab = list(range(CORTE_ITEM))
    i_item = list(range(CORTE_ITEM, len(campos)))

    cols_cab = (["_periodo", "_fecha_aceptacion", "_via_transporte_glosa",
                 "_tipo_carga_glosa", "_destino_brasil"]
                + [nom[i] for i in i_cab])
    cols_item = (["_periodo", "fechaacept", "numeroident",
                  "_hs2", "_hs4", "_hs6",
                  "_codigo_producto_exportador", "_descripcion_mercancia",
                  "_descripcion_completa"]
                 + [OBS_A_COLUMNA[k] for k in sorted(OBS_A_COLUMNA)]
                 + ["_obs_otras"]
                 + [nom[i] for i in i_item])

    f_cab = INTERIM / f"dus_cabecera__{etiqueta}.csv"
    f_item = INTERIM / f"dus_item__{etiqueta}.csv"
    f_mal = INTERIM / "_cuarentena" / f"malformadas_principal__{etiqueta}.txt"

    vistos: set[tuple[str, str]] = set()
    n_lineas = n_ok = n_mal = n_brasil = 0

    with open(ruta, encoding="latin-1", newline="") as fe, \
         open(f_cab, "w", encoding="utf-8", newline="") as sc, \
         open(f_item, "w", encoding="utf-8", newline="") as si, \
         open(f_mal, "w", encoding="utf-8", newline="") as sm:

        wc = csv.DictWriter(sc, fieldnames=cols_cab, extrasaction="ignore")
        wi = csv.DictWriter(si, fieldnames=cols_item, extrasaction="ignore")
        wc.writeheader()
        wi.writeheader()

        for n, linea in enumerate(fe, 1):
            linea = linea.rstrip("\r\n")
            if not linea.strip():
                continue
            n_lineas += 1
            r = [x.strip() for x in linea.split(";")]

            if len(r) != len(campos):
                n_mal += 1
                sm.write(f"linea={n}\tcampos={len(r)}\t{linea}\n")
                continue
            n_ok += 1

            fa = fecha(r[idx["fechaacept"]])
            per = fa[:7]
            pais = r[idx["paisdestino"]]
            if filtro_pais and pais != filtro_pais:
                continue

            dim_pais.setdefault(pais, r[idx["glosapaisdestino"]])
            dim_puerto.setdefault(r[idx["puertoemb"]], r[idx["glosapuertoemb"]])
            dim_puerto.setdefault(r[idx["puertodesemb"]], r[idx["glosapuertodesemb"]])

            clave = (r[idx["numeroident"]], r[idx["fechaacept"]])
            via_glosa = VIA_TRANSPORTE.get(r[idx["viatransporte"]], "Sin catalogar")
            carga_glosa = TIPO_CARGA.get(r[idx["tipocarga"]].upper(), "Sin catalogar")

            # ---------- cabecera (una vez por DUS) ----------
            if clave not in vistos:
                vistos.add(clave)
                fila = {nom[i]: r[i] for i in i_cab}
                for c in ("fechaacept", "fechainformeexp", "fechadoctocancela"):
                    if c in fila:
                        fila[c] = fecha(fila[c])
                for c in ("valorclausulaventa", "comisionesexterior", "otrosgastos",
                          "valorliquidoretorno", "pesobrutototal", "totalvalorfob",
                          "valorflete", "valorseguro", "valorcif", "pesobrutocancela"):
                    if c in fila:
                        fila[c] = numero(fila[c])
                fila["_periodo"] = per
                fila["_fecha_aceptacion"] = fa
                fila["_via_transporte_glosa"] = via_glosa
                fila["_tipo_carga_glosa"] = carga_glosa
                fila["_destino_brasil"] = "1" if pais == COD_BRASIL else "0"
                wc.writerow(fila)

                if pais == COD_BRASIL:
                    base = {c: (numero(r[idx[c]]) if c in (
                        "pesobrutototal", "totalvalorfob", "valorflete",
                        "valorseguro", "valorcif") else r[idx[c]])
                        for c in CABECERA_AL_ITEM}
                    base.update({"_periodo": per, "_fecha_aceptacion": fa,
                                 "numeroident": clave[0],
                                 "_via_transporte_glosa": via_glosa,
                                 "_tipo_carga_glosa": carga_glosa})
                    cabeceras_brasil[clave] = base

            # ---------- ítem ----------
            it = {nom[i]: r[i] for i in i_item}
            for c in ("cantidadmercancia", "fobunitario", "fobus", "pesobrutoitem"):
                it[c] = numero(it[c])

            arancel = re.sub(r"\D", "", it["codigoarancel"]).zfill(8)[:8]
            it["_hs2"], it["_hs4"], it["_hs6"] = arancel[:2], arancel[:4], arancel[:6]

            # NOMBRE viene como "<cod. interno del exportador>~<desc>~<desc>...".
            # El "~" es separador de segmentos y puede repetirse.
            partes = [p.strip() for p in it["nombre"].split("~")]
            if len(partes) > 1:
                it["_codigo_producto_exportador"] = partes[0]
                segmentos = [p for p in partes[1:] if p]
            else:
                it["_codigo_producto_exportador"] = ""
                segmentos = [p for p in partes if p]
            it["_descripcion_mercancia"] = " ".join(segmentos)
            it["_descripcion_completa"] = " | ".join(
                x for x in [it["_descripcion_mercancia"]]
                + [it[f"atributo{k}"].replace("~", " ").strip() for k in range(1, 7)] if x
            )

            otras = {}
            for c, v, g in (("codigoobservacion1", "valorobservacion1", "glosaobservacion1"),
                            ("codigoobservacion2", "valorobservacion2", "glosaobservacion2"),
                            ("codigoobservacion3", "valorobservacion3", "glosaobservacion3")):
                codigo = it[c].lstrip("0") or it[c]
                if not codigo or codigo == "0":
                    continue
                texto = it[g] or it[v]
                destino_col = OBS_A_COLUMNA.get(codigo)
                if destino_col:
                    it[destino_col] = texto
                else:
                    otras[codigo] = texto
            it["_obs_otras"] = json.dumps(otras, ensure_ascii=False) if otras else ""

            it["_periodo"] = per
            it["fechaacept"] = fa
            it["numeroident"] = clave[0]
            wi.writerow(it)

            if pais == COD_BRASIL:
                fb = dict(it)
                fb["_fecha_aceptacion"] = fa
                fb["_via_transporte_glosa"] = via_glosa
                fb["_tipo_carga_glosa"] = carga_glosa
                fb.update({c: cabeceras_brasil[clave][c] for c in CABECERA_AL_ITEM})
                w_brasil.writerow(fb)
                n_brasil += 1

    return {"lineas": n_lineas, "ok": n_ok, "malas": n_mal,
            "dus": len(vistos), "brasil_items": n_brasil}


# ---------------------------------------------- bultos y doc. transporte ----
def procesar_anexo(ruta: Path, etiqueta: str, tipo: str, campos: list[str],
                   claves_brasil: set, acumulador: dict) -> dict:
    """Normaliza un archivo de bultos o de documentos de transporte."""
    nom = [col(c) for c in campos]
    n_campos = len(campos)

    if tipo == "bultos":
        extras = ["_periodo", "_fecha_aceptacion", "_es_contenedor", "_numero_contenedor"]
        salida = INTERIM / f"dus_bulto__{etiqueta}.csv"
    else:
        extras = ["_periodo", "_fecha_aceptacion", "_fecha_doc_transporte",
                  "_scac", "_transportista", "_formato_documento"]
        salida = INTERIM / f"dus_doctransp__{etiqueta}.csv"

    f_mal = INTERIM / "_cuarentena" / f"malformadas_{tipo}__{etiqueta}.txt"
    n_lineas = n_ok = n_mal = 0
    claves: set[tuple[str, str]] = set()

    with open(ruta, encoding="latin-1", newline="") as fe, \
         open(salida, "w", encoding="utf-8", newline="") as sa, \
         open(f_mal, "w", encoding="utf-8", newline="") as sm:

        w = csv.DictWriter(sa, fieldnames=extras + nom, extrasaction="ignore")
        w.writeheader()

        for n, linea in enumerate(fe, 1):
            linea = linea.rstrip("\r\n")
            if not linea.strip():
                continue
            n_lineas += 1
            r = [x.strip() for x in linea.split(";")]
            if len(r) != n_campos:
                n_mal += 1
                sm.write(f"linea={n}\tcampos={len(r)}\t{linea}\n")
                continue
            n_ok += 1

            fila = dict(zip(nom, r))
            fa = fecha(fila["fechaacept"])
            clave = (fila["numeroident"], r[1])
            claves.add(clave)
            fila["_periodo"] = fa[:7]
            fila["_fecha_aceptacion"] = fa
            fila["fechaacept"] = fa

            if tipo == "bultos":
                m = RE_CONTENEDOR.search(fila.get("identificacionbulto", "").upper())
                fila["_numero_contenedor"] = m.group(1) if m else ""
                fila["_es_contenedor"] = "1" if m else "0"
                if clave in claves_brasil:
                    a = acumulador[clave]
                    a["_n_filas_bulto"] += 1
                    a["_cant_bultos"] += entero(fila.get("cantidadbulto"))
                    if fila.get("tipobulto"):
                        a["_tipos_bulto"].add(fila["tipobulto"])
                    if m:
                        a["_contenedores"].add(m.group(1))
            else:
                fila["_fecha_doc_transporte"] = fecha(fila.get("fechadoctransp", ""))
                doc = fila.get("numerodoctransp", "").upper()
                ms = RE_SCAC.match(doc)
                fila["_scac"] = ms.group(1) if ms else ""
                fila["_transportista"] = SCAC.get(fila["_scac"], "")
                if ms:
                    fila["_formato_documento"] = "conocimiento_embarque_scac"
                elif RE_GUIA_AEREA.match(doc.replace(" ", "")):
                    fila["_formato_documento"] = "guia_aerea_iata"
                elif doc:
                    fila["_formato_documento"] = "otro"
                else:
                    fila["_formato_documento"] = "sin_numero"
                if clave in claves_brasil:
                    a = acumulador[clave]
                    a["_n_docs_transporte"] += 1
                    for campo, valor in (("_naves", fila.get("nombrenave")),
                                         ("_numeros_viaje", fila.get("numeroviaje")),
                                         ("_docs_transporte", doc),
                                         ("_scacs", fila["_scac"]),
                                         ("_transportistas", fila["_transportista"])):
                        if valor:
                            a[campo].add(valor)
                    fd = fila["_fecha_doc_transporte"]
                    if fd and (not a["_fecha_doc_transporte_min"]
                               or fd < a["_fecha_doc_transporte_min"]):
                        a["_fecha_doc_transporte_min"] = fd
            w.writerow(fila)

    return {"lineas": n_lineas, "ok": n_ok, "malas": n_mal, "claves": claves}


# ------------------------------------------------------------------ main ----
COLS_RESUMEN = (
    ["_periodo", "_fecha_aceptacion", "numeroident"]
    + CABECERA_AL_ITEM
    + ["_via_transporte_glosa", "_tipo_carga_glosa",
       "_n_docs_transporte", "_naves", "_numeros_viaje", "_docs_transporte",
       "_scacs", "_transportistas", "_fecha_doc_transporte_min", "_dias_hasta_doc",
       "_n_filas_bulto", "_cant_bultos", "_tipos_bulto",
       "_n_contenedores", "_contenedores",
       "_tiene_doc_transporte", "_tiene_bultos"]
)


def nuevo_acumulador() -> dict:
    return {"_n_docs_transporte": 0, "_naves": set(), "_numeros_viaje": set(),
            "_docs_transporte": set(), "_scacs": set(), "_transportistas": set(),
            "_fecha_doc_transporte_min": "",
            "_n_filas_bulto": 0, "_cant_bultos": 0, "_tipos_bulto": set(),
            "_contenedores": set()}


def dias(desde: str, hasta: str) -> str:
    if not desde or not hasta:
        return ""
    from datetime import date
    try:
        a = date.fromisoformat(desde)
        b = date.fromisoformat(hasta)
    except ValueError:
        return ""
    return str((b - a).days)


def main():
    ap = argparse.ArgumentParser(description="Estructura los registros DUS de Aduanas.")
    ap.add_argument("--pais", default=None,
                    help=f"Filtrar por código de país de destino (Brasil={COD_BRASIL}).")
    args = ap.parse_args()

    layouts = layouts_oficiales()
    grupos = descubrir_grupos()
    if not grupos:
        sys.exit(f"No se encontraron archivos de exportaciones en {RAW}")

    for d in (INTERIM, PROCESSED, INTERIM / "_cuarentena"):
        d.mkdir(parents=True, exist_ok=True)

    print("Layouts oficiales: " + " | ".join(f"{b}={len(layouts[b])}" for b in BLOQUES))
    print(f"Meses detectados: {len(grupos)}"
          + (f"  | filtro país = {args.pais}" if args.pais else ""))

    dim_pais, dim_puerto = {}, {}
    cabeceras_brasil: dict = {}
    acumulador: dict = defaultdict(nuevo_acumulador)
    calidad, total = [], Counter()

    cols_brasil = (
        ["_periodo", "_fecha_aceptacion", "numeroident", "numeroitem",
         "_via_transporte_glosa", "_tipo_carga_glosa"]
        + CABECERA_AL_ITEM
        + ["codigoarancel", "_hs2", "_hs4", "_hs6",
           "_codigo_producto_exportador", "_descripcion_mercancia",
           "_descripcion_completa", "unidadmedida", "cantidadmercancia",
           "fobunitario", "fobus", "pesobrutoitem",
           "_acuerdo_comercial", "_unidad_declarada", "_obs_otras"]
    )
    f_brasil = open(PROCESSED / "dus_chile_brasil_items.csv", "w",
                    encoding="utf-8", newline="")
    w_brasil = csv.DictWriter(f_brasil, fieldnames=cols_brasil, extrasaction="ignore")
    w_brasil.writeheader()

    meses = ["enero", "febrero", "marzo", "abril", "mayo", "junio",
             "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]

    def cronologico(clave: str):
        mes, _, anio = clave.rpartition("-")
        return (anio, meses.index(mes) if mes in meses else 99)

    orden = sorted(grupos, key=cronologico)
    for clave_mes in orden:
        g = grupos[clave_mes]
        etiqueta = re.sub(r"[^a-z0-9]+", "_", clave_mes.lower()).strip("_")
        if "principal" not in g:
            print(f"  {clave_mes:<16} SIN archivo principal, se omite el mes")
            continue

        r = procesar_principal(g["principal"], etiqueta, layouts["DUS"], args.pais,
                               dim_pais, dim_puerto, cabeceras_brasil, w_brasil)
        fila_cal = {"mes": clave_mes, "archivo_principal": g["principal"].name,
                    "lineas": r["lineas"], "items_validos": r["ok"],
                    "malformadas": r["malas"], "dus_unicos": r["dus"],
                    "items_brasil": r["brasil_items"]}

        claves_brasil = {k for k in cabeceras_brasil}
        for tipo, etiq_larga in (("bultos", "bultos"), ("doctransp", "doc. transporte")):
            if tipo not in g:
                fila_cal[f"{tipo}_lineas"] = 0
                fila_cal[f"{tipo}_malformadas"] = 0
                print(f"  {clave_mes:<16} falta el archivo de {etiq_larga}")
                continue
            ra = procesar_anexo(g[tipo], etiqueta, tipo, layouts[
                "DUS BULTOS" if tipo == "bultos" else "DUS DOC TRANSP"],
                claves_brasil, acumulador)
            fila_cal[f"{tipo}_lineas"] = ra["ok"]
            fila_cal[f"{tipo}_malformadas"] = ra["malas"]
            total[f"{tipo}_ok"] += ra["ok"]
            total[f"{tipo}_malas"] += ra["malas"]

        calidad.append(fila_cal)
        for k in ("lineas", "ok", "malas"):
            total[k] += r[k]
        total["dus"] += r["dus"]
        total["brasil_items"] += r["brasil_items"]
        print(f"  {clave_mes:<16} {r['ok']:>7,} ítems  {r['dus']:>6,} DUS  "
              f"{r['brasil_items']:>5,} ítems Brasil  {r['malas']:>3} malformadas")

    f_brasil.close()

    # ---------- resumen logístico por DUS con destino Brasil ----------
    with open(PROCESSED / "dus_chile_brasil_resumen.csv", "w",
              encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS_RESUMEN, extrasaction="ignore")
        w.writeheader()
        con_doc = con_bul = 0
        for clave, base in sorted(cabeceras_brasil.items(),
                                  key=lambda x: (x[1]["_fecha_aceptacion"], x[0][0])):
            a = acumulador.get(clave, nuevo_acumulador())
            fila = dict(base)
            fila["_n_docs_transporte"] = a["_n_docs_transporte"]
            fila["_naves"] = " ; ".join(sorted(a["_naves"]))
            fila["_numeros_viaje"] = " ; ".join(sorted(a["_numeros_viaje"]))
            fila["_docs_transporte"] = " ; ".join(sorted(a["_docs_transporte"]))
            fila["_scacs"] = " ; ".join(sorted(a["_scacs"]))
            fila["_transportistas"] = " ; ".join(sorted(a["_transportistas"]))
            fila["_fecha_doc_transporte_min"] = a["_fecha_doc_transporte_min"]
            fila["_dias_hasta_doc"] = dias(a["_fecha_doc_transporte_min"],
                                           base["_fecha_aceptacion"])
            fila["_n_filas_bulto"] = a["_n_filas_bulto"]
            fila["_cant_bultos"] = a["_cant_bultos"]
            fila["_tipos_bulto"] = " ; ".join(sorted(a["_tipos_bulto"]))
            fila["_n_contenedores"] = len(a["_contenedores"])
            fila["_contenedores"] = " ; ".join(sorted(a["_contenedores"]))
            fila["_tiene_doc_transporte"] = "1" if a["_n_docs_transporte"] else "0"
            fila["_tiene_bultos"] = "1" if a["_n_filas_bulto"] else "0"
            con_doc += 1 if a["_n_docs_transporte"] else 0
            con_bul += 1 if a["_n_filas_bulto"] else 0
            w.writerow(fila)

    # ---------- dimensiones y calidad ----------
    with open(INTERIM / "dim_pais_destino.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f); w.writerow(["codigo", "glosa"])
        w.writerows(sorted((k, v) for k, v in dim_pais.items() if k))
    with open(INTERIM / "dim_puerto.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f); w.writerow(["codigo", "glosa"])
        w.writerows(sorted((k, v) for k, v in dim_puerto.items() if k))
    if calidad:
        campos_cal = sorted({k for fila in calidad for k in fila})
        orden_cal = ["mes", "archivo_principal"] + [c for c in campos_cal
                                                    if c not in ("mes", "archivo_principal")]
        with open(INTERIM / "_calidad_dus.csv", "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=orden_cal, restval=0)
            w.writeheader(); w.writerows(calidad)

    n_dus_br = len(cabeceras_brasil)
    print(f"\nTotal: {total['lineas']:,} líneas | {total['ok']:,} ítems válidos | "
          f"{total['malas']:,} en cuarentena | {total['dus']:,} DUS")
    print(f"Anexos: bultos {total['bultos_ok']:,} filas ({total['bultos_malas']} malas) | "
          f"doc. transporte {total['doctransp_ok']:,} filas "
          f"({total['doctransp_malas']} malas)")
    if n_dus_br:
        print(f"Brasil: {n_dus_br:,} DUS | {total['brasil_items']:,} ítems | "
              f"con doc. transporte {100 * con_doc / n_dus_br:.1f}% | "
              f"con bultos {100 * con_bul / n_dus_br:.1f}%")
    print(f"Salidas: {INTERIM.relative_to(RAIZ)}/ y {PROCESSED.relative_to(RAIZ)}/")


if __name__ == "__main__":
    main()
