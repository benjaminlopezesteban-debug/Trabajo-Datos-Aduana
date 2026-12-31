#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TRANSFORM - Decodifica códigos del microdato con los catálogos del Anexo 51.

Reemplaza en un CSV ya normalizado los códigos de Aduanas por sus glosas,
usando los catálogos de `02_Datos/external/aduanas/catalogos/` a través de
`diccionario_anexos_dus.py`. Informa cobertura, vacíos, valores no parseables
y códigos huérfanos por columna.

Uso:
    python3 03_Scripts/Transform/100_normalizar_anexos.py --entrada <csv>
    python3 03_Scripts/Transform/100_normalizar_anexos.py --entrada <csv> --salida <csv>

Si no se indica --salida, escribe junto al archivo de entrada con el sufijo
`_anexos.csv` (no sobrescribe el archivo procesado original).
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from diccionario_anexos_dus import (
    ADUANA,
    COMUNA_OPERADOR,
    REGION_ORIGEN,
    TIPO_CARGA,
    TIPO_OPERACION,
    VIA_TRANSPORTE,
)

# --- Separación por responsabilidad ---
DICCIONARIOS_NUMERICOS = {
    "aduana":          ADUANA,
    "region_origen":   REGION_ORIGEN,
    "tipo_operacion":  TIPO_OPERACION,
    "comuna_operador": COMUNA_OPERADOR,
    "via_transporte":  VIA_TRANSPORTE,
}

DICCIONARIOS_CARACTER = {
    "tipo_carga": TIPO_CARGA,
}


def _norm_num(valor):
    """'04201'->'4201' ; '01'->'1' ; '0'->'0' ; '1.0'->'1' ; ''/NaN->None"""
    if pd.isna(valor):
        return None
    s = str(valor).strip()
    if not s:
        return None
    try:
        return str(int(s))
    except ValueError:
        # por si viene de Excel como "1.0"
        try:
            return str(int(float(s)))
        except ValueError:
            return None


def _mapa_num(d):
    out = {}
    for k, v in d.items():
        nk = _norm_num(k)
        if nk is not None:
            out[nk] = v
    return out


def aplicar_mapeo_numerico(df, col, dic):
    mapa = _mapa_num(dic)

    crudo  = df[col].astype("string").str.strip()          # tal cual viene
    codigo = crudo.map(_norm_num).astype("string")         # normalizado
    glosa  = codigo.map(mapa)

    vacio_mask    = crudo.isna() | (crudo == "")
    noparse_mask  = ~vacio_mask & codigo.isna()            # había algo pero no es nº
    huerfano_mask = ~vacio_mask & ~noparse_mask & glosa.isna()  # nº válido, no está en dict

    n_vac  = int(vacio_mask.sum())
    n_np   = int(noparse_mask.sum())
    n_hu   = int(huerfano_mask.sum())
    cob    = 100 * glosa.notna().sum() / len(df) if len(df) else 0.0

    print(f"[{col}] cobertura: {cob:.2f}% | vacíos: {n_vac} | no parseables: {n_np} | huérfanos: {n_hu}")
    if n_np:
        print(f"   no parseables (crudo): {crudo[noparse_mask].unique()[:10].tolist()}")
    if n_hu:
        print(f"   huérfanos (normalizado): {codigo[huerfano_mask].unique()[:20].tolist()}")

    df[col] = glosa


def _norm_char(valor):
    """'f'->'F' ; ' F '->'F' ; ''/NaN->None"""
    if pd.isna(valor):
        return None
    s = str(valor).strip()
    return s.upper() if s else None


def _mapa_char(d):
    return {_norm_char(k): v for k, v in d.items() if _norm_char(k) is not None}


def aplicar_mapeo_caracter(df, col, dic):
    mapa = _mapa_char(dic)

    crudo  = df[col].astype("string").str.strip()
    codigo = crudo.map(_norm_char).astype("string")
    glosa  = codigo.map(mapa)

    vacio_mask    = crudo.isna() | (crudo == "")
    huerfano_mask = ~vacio_mask & glosa.isna()

    n_vac = int(vacio_mask.sum())
    n_hu  = int(huerfano_mask.sum())
    cob   = 100 * glosa.notna().sum() / len(df) if len(df) else 0.0

    print(f"[{col}] cobertura: {cob:.2f}% | vacíos: {n_vac} | huérfanos: {n_hu}")
    if n_hu:
        print(f"   huérfanos (normalizado): {codigo[huerfano_mask].unique()[:20].tolist()}")

    df[col] = glosa


def transformar(entrada: Path, salida: Path) -> None:
    columnas = list(DICCIONARIOS_NUMERICOS) + list(DICCIONARIOS_CARACTER)
    df = pd.read_csv(entrada, dtype={c: str for c in columnas})

    for col, dic in DICCIONARIOS_NUMERICOS.items():
        if col in df.columns:
            aplicar_mapeo_numerico(df, col, dic)
        else:
            print(f"[{col}] no está en el CSV; se omite")

    for col, dic in DICCIONARIOS_CARACTER.items():
        if col in df.columns:
            aplicar_mapeo_caracter(df, col, dic)
        else:
            print(f"[{col}] no está en el CSV; se omite")

    salida.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(salida, index=False, encoding="utf-8-sig")
    print(f"\nSalida: {salida}")


def main() -> None:
    ap = argparse.ArgumentParser(
        description="Decodifica códigos de Aduanas a glosas con los catálogos del Anexo 51")
    ap.add_argument("--entrada", required=True, type=Path,
                    help="CSV normalizado de entrada")
    ap.add_argument("--salida", type=Path, default=None,
                    help="CSV de salida (por defecto <entrada>_anexos.csv)")
    args = ap.parse_args()

    entrada = args.entrada
    salida = args.salida or entrada.with_name(f"{entrada.stem}_anexos.csv")
    transformar(entrada, salida)


if __name__ == "__main__":
    main()
