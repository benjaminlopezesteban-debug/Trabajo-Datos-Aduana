#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
===============================================================================
LIMPIEZA - DIN: archivo principal de IMPORTACIONES, layout normalizado
===============================================================================
Cubre los periodos con el layout oficial de 178 columnas, estable desde 2006.
Los periodos 2003-2005 traen un layout más corto e irregular y los procesa
normalizar_din_antiguo.py, que reutiliza este mismo mapa de campos.

SELECCIÓN DE CAMPOS
    Se leen 36 de las 178 columnas del origen. Mismo criterio que el DUS:
    entran los campos "Alta" del catálogo y los "Media" estructuralmente
    necesarios. Las 142 restantes son en su mayoría trámite tributario -siete
    cuotas de pago diferido, siete cuentas de otros impuestos, cuatro bloques
    de impuesto por ítem- sin relación con comercio ni logística. Quedan
    intactas en 02_Datos/raw.

Salida: 02_Datos/processed/ServNacAduan/Import/<año>/
Uso:    python3 03_Scripts/Clean/80_normalizar_din.py [--anio 2026] [--rehacer]
===============================================================================
"""
import comun

# Índices 0-based del layout DIN de 178 columnas, validados contra datos reales.
#                        idx   relevancia   pregunta
CAMPOS = {
    "id_declaracion":       0,   # Alta      clave del registro
    "tipo_operacion":       1,   # Media     P1
    "aduana":               2,   # Media     P3
    "comuna_operador":      5,   # Media     P6
    "operador_id":          6,   # Alta      P1, P6  correlativo anonimizado
    "pais_contraparte":    21,   # Alta      P1  país de ORIGEN de la mercancía
    "pais_adquisicion":    22,   # Media     P1  difiere en triangulaciones
    "via_transporte":      23,   # Alta      P2
    "transbordo":          24,   # Media     P2  reconstruir la ruta efectiva
    "puerto_embarque":     25,   # Alta      P2, P5
    "puerto_desembarque":  26,   # Alta      P2, P5
    "tipo_carga":          27,   # Alta      P2
    "fecha_aceptacion":    39,   # Alta      P1, P8
    "cia_transporte":      40,   # Alta      P2
    "doc_transporte":      48,   # Alta      P3
    "fecha_doc_transp":    49,   # Alta      P3  aproxima el movimiento físico
    "total_items":         63,   # Alta      control de grano
    "valor_fob_total":     64,   # Alta      P1
    "valor_flete":         67,   # Alta      P3
    "total_bultos":        68,   # Alta      P2
    "valor_seguro":        70,   # Media     P3
    "peso_bruto_total":    71,   # Alta      P1
    "valor_cif_total":     72,   # Alta      P1  base de valoración en importaciones
    "numero_item":        132,   # Alta      clave de ítem
    # Descripción repartida entre DNOMBRE y seis atributos, igual que el DUS.
    "nombre":             133,   # Alta      P6
    "atributo1":          134,   # Alta      P6  marca
    "atributo2":          135,   # Alta      P6  variedad
    "atributo3":          136,   # Media     P6
    "atributo4":          137,   # Media     P6
    "atributo5":          138,   # Baja      P6
    "atributo6":          139,   # Baja      P6
    "cantidad":           142,   # Alta      P1
    "unidad_medida":      144,   # Media     necesario para interpretar cantidad
    "acuerdo_codigo":     148,   # Alta      P4  campo propio, no observación
    "arancel":            157,   # Alta      P1, P6  fuera del layout antiguo
    "valor_item":         158,   # Alta      P1     fuera del layout antiguo
}

ATRIBUTOS = ["atributo1", "atributo2", "atributo3",
             "atributo4", "atributo5", "atributo6"]

ESQUEMA = [
    "proceso", "anio", "mes", "periodo",
    "fecha_aceptacion", "id_declaracion", "numero_item",
    "aduana", "tipo_operacion", "operador_id", "comuna_operador",
    "pais_contraparte", "pais_adquisicion",
    "via_transporte", "tipo_carga", "transbordo",
    "puerto_embarque", "puerto_desembarque", "cia_transporte",
    "doc_transporte", "fecha_doc_transp",
    "total_items", "total_bultos", "peso_bruto_total",
    "valor_fob_total", "valor_flete", "valor_seguro", "valor_cif_total",
    "codigo_producto", "descripcion",
    "arancel", "hs2", "hs4", "hs6",
    "unidad_medida", "cantidad", "valor_item",
    "acuerdo_comercial", "base_valoracion",
    "layout_columnas", "archivo_origen",
]


def post(df, info, ancho):
    """Derivaciones propias del DIN."""
    # En importaciones el acuerdo es un campo propio, no una observación.
    if "acuerdo_codigo" in df.columns:
        df["acuerdo_comercial"] = df["acuerdo_codigo"]
        df = df.drop(columns=["acuerdo_codigo"])

    df = comun.consolidar_descripcion(df, "nombre", ATRIBUTOS)

    # Las importaciones se declaran CIF (incluye flete y seguro).
    df["base_valoracion"] = "CIF"
    return comun.derivar_hs(df)


if __name__ == "__main__":
    comun.ejecutar({
        "tipo": "din", "carpeta": "Import", "sufijo": "",
        "proceso": "importacion",
        "acepta": lambda ancho: ancho == 178,
        "campos": CAMPOS, "esquema": ESQUEMA, "post": post,
        "fechas": ["fecha_aceptacion", "fecha_doc_transp"],
        "numeros": ["total_items", "total_bultos", "peso_bruto_total",
                    "valor_fob_total", "valor_flete", "valor_seguro",
                    "valor_cif_total", "cantidad", "valor_item"],
    })
