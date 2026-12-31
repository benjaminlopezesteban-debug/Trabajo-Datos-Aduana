#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
===============================================================================
LIMPIEZA - DOCUMENTOS DE TRANSPORTE de exportación (7 columnas)
===============================================================================
Tabla hija del DUS y pieza central de la capa logística: el archivo principal
de exportaciones no trae nave ni número de viaje, solo este. Se enlaza por
id_declaracion + fecha_aceptacion. Cobertura verificada: 99,9% de los DUS.

CUIDADO CON 'nave'
    El campo solo es una nave real en la vía marítima (via_transporte = 1).
    En vía aérea trae la aerolínea o el número de vuelo, y en terrestre se
    reutiliza con patentes, empresas o fechas (informado en solo 3% de los
    casos). Filtrar por vía antes de analizar naves.

Salida: 02_Datos/processed/ServNacAduan/Docs/<año>/
Uso:    python3 03_Scripts/Clean/70_normalizar_doctransp.py [--anio 2026] [--rehacer]
===============================================================================
"""
import re

import comun

CAMPOS = {
    "id_declaracion":   0,
    "fecha_aceptacion": 1,
    "secuencia":        2,
    "doc_transporte":   3,   # conocimiento de embarque o guía aérea
    "fecha_doc_transp": 4,   # P3: aproxima el movimiento físico de la carga
    "nave":             5,   # P2
    "viaje":            6,
}

ESQUEMA = [
    "proceso", "anio", "mes", "periodo",
    "id_declaracion", "fecha_aceptacion", "secuencia",
    "doc_transporte", "fecha_doc_transp", "scac", "formato_documento",
    "nave", "viaje",
    "layout_columnas", "archivo_origen",
]

# Las 4 primeras letras del conocimiento de embarque son el código SCAC del
# transportista, pero el resto no empieza necesariamente con dígito:
# MAEU262556292 (Maersk), MEDUFP588496 (MSC), HLCUSCL251226665 (Hapag-Lloyd).
RE_SCAC = re.compile(r"^([A-Z]{4})[A-Z0-9]{5,}$")
RE_GUIA_AEREA = re.compile(r"^\d{3}-?\d{8}$")


def post(df, info, ancho):
    """Deriva el transportista y el formato del documento."""
    doc = df["doc_transporte"].fillna("").astype(str).str.upper().str.strip()
    df["scac"] = doc.str.extract(RE_SCAC, expand=False)
    df["formato_documento"] = "otro"
    df.loc[doc.str.match(RE_GUIA_AEREA), "formato_documento"] = "guia_aerea_iata"
    df.loc[df["scac"].notna(), "formato_documento"] = "conocimiento_embarque_scac"
    df.loc[doc == "", "formato_documento"] = "sin_numero"
    return df


if __name__ == "__main__":
    comun.ejecutar({
        "tipo": "doctransp", "carpeta": "Docs", "sufijo": "_doctransp",
        "proceso": "exportacion",
        "acepta": lambda ancho: ancho == 7,
        "campos": CAMPOS, "esquema": ESQUEMA, "post": post,
        "fechas": ["fecha_aceptacion", "fecha_doc_transp"],
        "numeros": ["secuencia"],
    })
