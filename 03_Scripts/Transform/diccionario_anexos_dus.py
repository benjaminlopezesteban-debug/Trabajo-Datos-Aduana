#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Diccionarios de códigos del Anexo 51, cargados desde los catálogos de Aduanas.

Fuente única de verdad:
    02_Datos/external/aduanas/catalogos/cat_<nombre>.csv

Cada catálogo tiene al menos las columnas `codigo` y `glosa`. Los códigos se
conservan tal como vienen en el CSV (p. ej. con ceros a la izquierda); la
normalización de códigos la hace quien consume estos diccionarios
(`100_normalizar_anexos.py`). Para `tipo_operacion`, la glosa del PDF trae la
descripción larga y la abreviatura separadas por espacios múltiples: aquí se
conserva solo la descripción larga.
"""

from __future__ import annotations

import csv
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
CATALOGOS = RAIZ / "02_Datos" / "external" / "aduanas" / "catalogos"

# La glosa de tipo_operacion viene como "DESCRIPCIÓN LARGA    ABREVIATURA".
_RE_GLOSA_COMPUESTA = re.compile(r"\s{2,}")


def _limpiar_glosa(valor: str, compuesta: bool = False) -> str:
    valor = (valor or "").strip()
    if compuesta:
        valor = _RE_GLOSA_COMPUESTA.split(valor, maxsplit=1)[0].strip()
    return valor


def cargar_catalogo(nombre: str, columna_glosa: str = "glosa",
                    glosa_compuesta: bool = False) -> dict[str, str]:
    """Lee `cat_<nombre>.csv` y devuelve {codigo: glosa}."""
    ruta = CATALOGOS / f"cat_{nombre}.csv"
    if not ruta.exists():
        raise FileNotFoundError(
            f"No existe el catálogo {ruta}. "
            "Genéralo con 03_Scripts/Load/40_extraer_catalogos_anexo51.py "
            "o verifica 02_Datos/external/aduanas/catalogos/."
        )
    with open(ruta, encoding="utf-8-sig", newline="") as fh:
        lector = csv.DictReader(fh)
        if not lector.fieldnames or "codigo" not in lector.fieldnames:
            raise ValueError(f"{ruta} no tiene la columna 'codigo'")
        if columna_glosa not in lector.fieldnames:
            raise ValueError(f"{ruta} no tiene la columna '{columna_glosa}'")
        mapa: dict[str, str] = {}
        for fila in lector:
            codigo = (fila.get("codigo") or "").strip()
            glosa = _limpiar_glosa(fila.get(columna_glosa, ""),
                                   compuesta=glosa_compuesta)
            if codigo and codigo not in mapa:
                mapa[codigo] = glosa
    if not mapa:
        raise ValueError(
            f"El catálogo {ruta} está vacío; no se puede usar como diccionario. "
            "Revisa el parseo del Anexo 51."
        )
    return mapa


REGION_ORIGEN = cargar_catalogo("region_origen")
ADUANA = cargar_catalogo("aduana")
TIPO_OPERACION = cargar_catalogo("tipo_operacion", glosa_compuesta=True)
COMUNA_OPERADOR = cargar_catalogo("comuna_operador")
VIA_TRANSPORTE = cargar_catalogo("via_transporte")
TIPO_CARGA = cargar_catalogo("tipo_carga")

__all__ = [
    "CATALOGOS",
    "cargar_catalogo",
    "REGION_ORIGEN",
    "ADUANA",
    "TIPO_OPERACION",
    "COMUNA_OPERADOR",
    "VIA_TRANSPORTE",
    "TIPO_CARGA",
]
