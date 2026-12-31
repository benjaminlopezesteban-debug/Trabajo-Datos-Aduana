#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
===============================================================================
LIMPIEZA - BULTOS de exportación (6 columnas)
===============================================================================
Tabla hija del DUS. Grano: un registro por bulto declarado. Se enlaza con el
archivo principal por id_declaracion + fecha_aceptacion.

LIMITACIÓN CONOCIDA
    'identificacion_bulto' es texto libre de marcas, no un registro de
    contenedores: buscando el patrón ISO 6346 aparecen 6 aciertos en 16.842
    filas. NO sirve para estimar TEU. Medir contenerización requeriría la
    tabla de tipo de bulto del Anexo 51-23, que Aduanas no publica.

Salida: 02_Datos/processed/ServNacAduan/Bultos/<año>/
Uso:    python3 03_Scripts/Clean/60_normalizar_bultos.py [--anio 2026] [--rehacer]
===============================================================================
"""
import comun

CAMPOS = {
    "id_declaracion":       0,
    "fecha_aceptacion":     1,
    "numero_bulto":         2,
    "tipo_bulto":           3,   # código sin catálogo publicado (Anexo 51-23)
    "cantidad_bulto":       4,
    "identificacion_bulto": 5,
}

ESQUEMA = [
    "proceso", "anio", "mes", "periodo",
    "id_declaracion", "fecha_aceptacion", "numero_bulto",
    "tipo_bulto", "cantidad_bulto", "identificacion_bulto",
    "layout_columnas", "archivo_origen",
]

if __name__ == "__main__":
    comun.ejecutar({
        "tipo": "bultos", "carpeta": "Bultos", "sufijo": "_bultos",
        "proceso": "exportacion",
        "acepta": lambda ancho: ancho == 6,
        "campos": CAMPOS, "esquema": ESQUEMA,
        "fechas": ["fecha_aceptacion"],
        "numeros": ["cantidad_bulto"],
    })
