#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LOAD - Consulta el catálogo de Aduanas en datos.gob.cl (API CKAN).

Genera un inventario auditable de los recursos .rar publicados por el Servicio
Nacional de Aduanas. Uso: python3 03_Scripts/Load/10_consulta_aduanas.py
"""
import json
from collections import Counter
from pathlib import Path
from urllib.parse import urlparse

import requests

# ----------------------------------------------------------------------
# Configuración
# ----------------------------------------------------------------------
RAIZ = Path(__file__).resolve().parents[2]
API_URL = "https://datos.gob.cl/api/3/action/package_search"

TERMINO_BUSQUEDA = "Aduanas"
FILTRO_ORGANIZACION = "aduana"   # None para no filtrar por organización, dado que contiene multiples instituciones aqui filtro por aduanas
EXTENSION_OBJETIVO = "rar"
FILAS_POR_PAGINA = 100
CONSULTAR_TAMANO_REMOTO = True   # si CKAN no informa el tamaño, intenta un HEAD
ARCHIVO_SALIDA = RAIZ / "02_Datos" / "raw" / "SerNacAduanas" / "_aduanas_rar_reducido.json"
HEADERS = {"User-Agent": "Mozilla/5.0 (analisis-datos)"}


# ----------------------------------------------------------------------
# Funciones de Utilidades
# ----------------------------------------------------------------------
def es_rar(recurso):
    """True si el recurso es un .rar según formato, URL o nombre."""
    formato = (recurso.get("format") or "").strip().lower().lstrip(".") 
    ruta_url = urlparse(recurso.get("url") or "").path.lower()
    nombre = (recurso.get("name") or "").strip().lower()
    sufijo = f".{EXTENSION_OBJETIVO}"
    return (
        formato == EXTENSION_OBJETIVO
        or ruta_url.endswith(sufijo)
        or nombre.endswith(sufijo)
    )


def a_entero(valor):
    try:
        return int(float(valor))
    except (TypeError, ValueError):
        return None


def obtener_tamano(recurso, sesion):
    """Tamaño en bytes: primero el que informa CKAN; si no, un HEAD al archivo."""
    tamano = a_entero(recurso.get("size"))
    if tamano is not None or not CONSULTAR_TAMANO_REMOTO:
        return tamano
    try:
        r = sesion.head(recurso.get("url"), allow_redirects=True, timeout=10)
        return a_entero(r.headers.get("Content-Length"))
    except requests.exceptions.RequestException:
        return None


def formatear_tamano(bytes_):
    if bytes_ is None:
        return "desconocido"
    valor = float(bytes_)
    for unidad in ("B", "KB", "MB", "GB", "TB"):
        if valor < 1024 or unidad == "TB":
            return f"{valor:.1f} {unidad}"
        valor /= 1024


def descargar_conjuntos(sesion):
    """Pagina package_search hasta traer todos los resultados."""
    conjuntos, inicio = [], 0 # definimos la lista de conjuntos y el índice de inicio
    while True:

        respuesta = sesion.get(
            API_URL,
            params={"q": TERMINO_BUSQUEDA, "rows": FILAS_POR_PAGINA, "start": inicio},
            timeout=30,
        )   # realizamos la solicitud GET a la API con los parámetros de búsqueda y paginación

        respuesta.raise_for_status() # verificamos que la respuesta sea exitosa (código 200)
        datos = respuesta.json()
        if not datos.get("success"):    # verificamos si la respuesta indica éxito; si no, lanzamos un error
            raise RuntimeError(f"La API devolvió un error: {datos}") # error de la API, lanzamos una excepción con el mensaje de error

        resultado = datos["result"] # obtenemos el resultado de la respuesta JSON
        conjuntos.extend(resultado["results"]) # agregamos los conjuntos obtenidos a la lista de conjuntos
        inicio += FILAS_POR_PAGINA  
        if inicio >= resultado["count"] or not resultado["results"]:
            return conjuntos


def pertenece_a_organizacion(conjunto):
    if not FILTRO_ORGANIZACION:
        return True
    org = conjunto.get("organization") or {}
    texto = f"{org.get('title', '')} {org.get('name', '')}".lower()
    return FILTRO_ORGANIZACION.lower() in texto


# ----------------------------------------------------------------------
# Proceso principal
# ----------------------------------------------------------------------
def consultar_aduanas():
    try:
        with requests.Session() as sesion: # creamos una sesión de requests para mantener la conexión y las cookies
            sesion.headers.update(HEADERS) # actualizamos los encabezados de la sesión con el User-Agent definido en configuración
            conjuntos = [c for c in descargar_conjuntos(sesion) if pertenece_a_organizacion(c)] # descargamos los conjuntos y filtramos por organización si se especifica

            reducido = []
            formatos_no_rar = Counter()
            recursos_total = recursos_rar = 0
            datasets_con_rar = 0
            tamano_total = 0
            rar_sin_tamano = 0

            for conjunto in conjuntos:
                recursos = conjunto.get("resources", [])
                recursos_total += len(recursos)
                archivos_rar = []

                for recurso in recursos:
                    if es_rar(recurso):
                        recursos_rar += 1
                        tamano = obtener_tamano(recurso, sesion)
                        if tamano is None:
                            rar_sin_tamano += 1
                        else:
                            tamano_total += tamano
                        archivos_rar.append(
                            {
                                "nombre": recurso.get("name"),
                                "formato": recurso.get("format"),
                                "tamano_bytes": tamano,
                                "tamano": formatear_tamano(tamano),
                                "url": recurso.get("url"),
                            }
                        )
                    else:
                        formato = (recurso.get("format") or "").strip().upper() or "SIN FORMATO"
                        formatos_no_rar[formato] += 1

                if archivos_rar:
                    datasets_con_rar += 1
                    reducido.append(
                        {
                            "id": conjunto.get("id"),
                            "titulo": conjunto.get("title"),
                            "organizacion": (conjunto.get("organization") or {}).get(
                                "title", "No indicada"
                            ),
                            "archivos_rar": archivos_rar,
                        }
                    )

            resumen = {
                "datasets_revisados": len(conjuntos),
                "datasets_con_rar": datasets_con_rar,
                "datasets_sin_rar": len(conjuntos) - datasets_con_rar,
                "recursos_totales": recursos_total,
                "recursos_rar": recursos_rar,
                "recursos_no_rar": recursos_total - recursos_rar,
                "recursos_no_rar_por_formato": dict(formatos_no_rar.most_common()),
                "tamano_total_rar_bytes": tamano_total,
                "tamano_total_rar": formatear_tamano(tamano_total),
                "rar_sin_tamano_conocido": rar_sin_tamano,
            }

        ARCHIVO_SALIDA.parent.mkdir(parents=True, exist_ok=True)
        with open(ARCHIVO_SALIDA, "w", encoding="utf-8") as archivo:
            json.dump(
                {"resumen": resumen, "conjuntos": reducido},
                archivo,
                ensure_ascii=False,
                indent=2,
            )

        # --------------------------- Salida por consola ---------------------------
        print("Consulta realizada correctamente")
        print(f"Archivo generado: {ARCHIVO_SALIDA}")
        print("-" * 60)

        for c in reducido:
            print(f"Título: {c['titulo']}")
            print(f"ID: {c['id']}")
            print(f"Organización: {c['organizacion']}")
            for a in c["archivos_rar"]:
                print(f"  - {a['nombre']} ({a['tamano']})")
                print(f"    URL: {a['url']}")
            print("-" * 60)

        print("RECUENTO FINAL")
        print(f"  Datasets revisados:        {resumen['datasets_revisados']}")
        print(f"    con archivos .rar:       {resumen['datasets_con_rar']}")
        print(f"    sin archivos .rar:       {resumen['datasets_sin_rar']}")
        print(f"  Archivos (recursos) total: {resumen['recursos_totales']}")
        print(f"    .rar (cumplen):          {resumen['recursos_rar']}")
        print(f"    no .rar (no cumplen):    {resumen['recursos_no_rar']}")
        for formato, cantidad in resumen["recursos_no_rar_por_formato"].items():
            print(f"        {formato}: {cantidad}")
        print(f"  Tamaño total de los .rar:  {resumen['tamano_total_rar']}")
        if rar_sin_tamano:
            print(f"    ({rar_sin_tamano} archivos .rar sin tamaño disponible, no sumados)")

    except requests.exceptions.RequestException as error:
        print(f"Error de conexión con la API: {error}")
    except (ValueError, KeyError, RuntimeError) as error:
        print(f"Error al procesar la respuesta: {error}")


if __name__ == "__main__":
    print("Iniciando consulta de datasets de Aduanas con archivos .rar...")
    consultar_aduanas()
