import pandas as pd
from diccionario_anexos_dus import (
    REGION_ORIGEN, ADUANA, TIPO_OPERACION,
    COMUNA_OPERADOR, VIA_TRANSPORTE, TIPO_CARGA,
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

df = pd.read_csv(
    '/home/benja/Archivo.Personal/03_Proyectos/Actividades_Proyectos/Chile-Brasil_LogisticaYComercio/02_Datos/processed/ServNacAduan/Export/2026/exportacion_2026_01_enero.csv',
    dtype={c: str for c in {**DICCIONARIOS_NUMERICOS, **DICCIONARIOS_CARACTER}},
)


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
    cob    = 100 * glosa.notna().sum() / len(df)

    print(f"[{col}] cobertura: {cob:.2f}% | vacíos: {n_vac} | no parseables: {n_np} | huérfanos: {n_hu}")
    if n_np:
        print(f"   no parseables (crudo): {crudo[noparse_mask].unique()[:10].tolist()}")
    if n_hu:
        print(f"   huérfanos (normalizado): {codigo[huerfano_mask].unique()[:20].tolist()}")

    df[col] = glosa


for col, dic in DICCIONARIOS_NUMERICOS.items():
    aplicar_mapeo_numerico(df, col, dic)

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
    cob   = 100 * glosa.notna().sum() / len(df)

    print(f"[{col}] cobertura: {cob:.2f}% | vacíos: {n_vac} | huérfanos: {n_hu}")
    if n_hu:
        print(f"   huérfanos (normalizado): {codigo[huerfano_mask].unique()[:20].tolist()}")

    df[col] = glosa


for col, dic in DICCIONARIOS_CARACTER.items():
    aplicar_mapeo_caracter(df, col, dic)    

df.to_csv(
    '/home/benja/Archivo.Personal/03_Proyectos/Actividades_Proyectos/Chile-Brasil_LogisticaYComercio/02_Datos/processed/ServNacAduan/Export/2026/dataset_transformado.csv',
    index=False,
    encoding="utf-8-sig",
)