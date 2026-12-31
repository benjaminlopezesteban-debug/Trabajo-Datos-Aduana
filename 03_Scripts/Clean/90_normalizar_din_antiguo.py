#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
===============================================================================
LIMPIEZA - DIN ANTIGUO: importaciones con layout desnormalizado (2003-2005)
===============================================================================
POR QUÉ EXISTE UN SCRIPT APARTE
    Entre 2003 y 2005 los archivos de importación traen entre 155 y 161
    columnas, y la cantidad varía incluso dentro del mismo año. Desde 2006 se
    estabiliza en 178. Separar los dos periodos evita que una regla pensada
    para el layout irregular contamine la serie moderna, y al revés.

QUÉ SE VERIFICÓ
    El layout antiguo es un PREFIJO del moderno: se comparó campo a campo y
    las posiciones coinciden (FECACEP en 40, FOB en 65, CIF en 73, NUMITEM en
    133, MEDIDA en 145). Lo que falta son las posiciones 158 en adelante.

CONSECUENCIA
    'arancel' y 'valor_item' caen fuera del archivo y quedan NULOS. Todo lo
    demás se recupera. La columna 'layout_columnas' registra el ancho real
    para poder filtrar estos periodos en SQL.

SOBRESCRITURA
    Este script sobrescribe siempre. Es una pasada correctiva sobre periodos
    que otros procesos pudieron haber dejado incompletos o sin procesar.

Salida: 02_Datos/processed/ServNacAduan/Import/<año>/  (mismo destino que el
        layout moderno: la serie queda unificada, distinguible por layout_columnas)
Uso:    python3 03_Scripts/Clean/90_normalizar_din_antiguo.py [--anio 2003]
===============================================================================
"""
from importlib import import_module

import comun

# El normalizador moderno lleva prefijo numérico (80_normalizar_din.py), por
# lo que se carga dinámicamente para reutilizar su mapa de campos y esquema.
_normalizar_din = import_module("80_normalizar_din")
CAMPOS = _normalizar_din.CAMPOS
ESQUEMA = _normalizar_din.ESQUEMA
post = _normalizar_din.post

if __name__ == "__main__":
    comun.ejecutar({
        "tipo": "din_antiguo", "carpeta": "Import", "sufijo": "",
        "proceso": "importacion",
        # Todo lo que sea importación y no llegue a 178 columnas.
        "acepta": lambda ancho: 150 <= ancho < 178,
        "campos": CAMPOS, "esquema": ESQUEMA, "post": post,
        "fechas": ["fecha_aceptacion", "fecha_doc_transp"],
        "numeros": ["total_items", "total_bultos", "peso_bruto_total",
                    "valor_fob_total", "valor_flete", "valor_seguro",
                    "valor_cif_total", "cantidad", "valor_item"],
        "sobrescribe": True,
    })
